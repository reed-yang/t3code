import { CommandId, MessageId, ThreadId } from "@t3tools/contracts";
import { expect } from "e2e";
import * as Cause from "effect/Cause";
import * as Console from "effect/Console";
import * as Effect from "effect/Effect";
import * as Exit from "effect/Exit";
import * as Schema from "effect/Schema";
import * as Stream from "effect/Stream";

import { T3_HOME } from "../e2e.config.ts";
import { SECOND_HOME, startSecondServer } from "./second-server.ts";
import { run } from "./shell.ts";
import { environmentId, makeState, rpcClient, runPromise, test, WEB } from "./t3.ts";

const decodePairing = Schema.decodeEffect(
  Schema.fromJsonString(Schema.Struct({ credential: Schema.String })),
);

const repository = {
  ".git/config": '[remote "origin"]\nurl = https://example.com/team/repo.git\n',
};

const pause = (ms: number) => runPromise(Effect.sleep(ms));
// Facts for the run transcript; the assertion below repeats the ones the bug breaks.
const note = (line: string) => runPromise(Console.log(line));

test(
  "A fork of a moved thread stays a thread of this machine",
  WEB,
  async ({ t3, app, screen, browser }) => {
    const source = await t3.project("Source checkout", repository);
    const origin = app.baseUrl ?? "";
    const server = startSecondServer(origin);
    try {
      const { host } = await server.ready;
      const remote = makeState(SECOND_HOME);
      const destination = await remote.state.project("Destination checkout", repository);
      await runPromise(
        Effect.gen(function* () {
          yield* run("git", ["fetch", "-u", source, "+main:main"], { cwd: destination });
          const primary = yield* rpcClient(T3_HOME, origin);
          const second = yield* rpcClient(SECOND_HOME, host);
          for (const client of [primary, second]) {
            yield* client["server.updateSettings"]({ patch: { linkedEnvironmentsEnabled: true } });
          }
          const pairing = yield* remote.cli(["auth", "pairing", "create", "--json"]);
          const { credential } = yield* decodePairing(pairing.stdout);
          yield* primary["peerLinks.link"]({
            url: host,
            pairingCode: credential,
            access: "full-access",
          });
        }).pipe(Effect.scoped),
      );
      const here = await runPromise(environmentId(origin));
      const there = await runPromise(environmentId(host));

      // Forks the way the MCP tool t3_thread_transfer (action "fork") does, at a fixed id.
      const fork = (sourceThreadId: string, targetThreadId: string, title: string) =>
        runPromise(
          Effect.gen(function* () {
            const primary = yield* rpcClient(T3_HOME, origin);
            yield* primary["orchestration.dispatchCommand"]({
              type: "thread.fork",
              commandId: CommandId.make(`command-${targetThreadId}`),
              sourceThreadId: ThreadId.make(sourceThreadId),
              targetThreadId: ThreadId.make(targetThreadId),
              sourcePoint: { type: "latest_stable" },
              title,
              createdBy: "agent",
              creationSource: "mcp",
            });
          }).pipe(Effect.scoped),
        );
      // Sends a message the way the web composer does and says whether this server took it.
      const send = (threadId: string, text: string) =>
        runPromise(
          Effect.gen(function* () {
            const primary = yield* rpcClient(T3_HOME, origin);
            const id = `message-${threadId}`;
            const exit = yield* primary["orchestration.dispatchCommand"]({
              type: "message.dispatch",
              commandId: CommandId.make(id),
              threadId: ThreadId.make(threadId),
              messageId: MessageId.make(id),
              text,
              attachments: [],
              dispatchMode: { type: "start_immediately" },
              createdBy: "user",
              creationSource: "web",
            }).pipe(Effect.exit);
            if (Exit.isSuccess(exit)) return "accepted";
            const error = Cause.squash(exit.cause);
            return `refused: ${error instanceof Error ? error.message : String(error)}`;
          }).pipe(Effect.scoped),
        );
      // The move state this server records for a thread.
      const moveState = (threadId: string) =>
        runPromise(
          Effect.gen(function* () {
            const primary = yield* rpcClient(T3_HOME, origin);
            const item = yield* primary["orchestration.subscribeShell"]({}).pipe(Stream.runHead);
            if (item._tag !== "Some" || item.value.kind !== "snapshot") throw Error("No snapshot");
            const thread = item.value.snapshot.threads.find(({ id }) => id === threadId);
            if (thread === undefined) throw Error(`No thread ${threadId}`);
            const handoff = thread.handoff;
            if (handoff === undefined) return "none";
            return handoff.state === "departed"
              ? `departed to ${handoff.label} as ${handoff.threadId}`
              : handoff.state;
          }).pipe(Effect.scoped),
        );
      // The app replaces a moved thread's page with its copy elsewhere: wait for the path to hold.
      const settledPage = async () => {
        await screen.getByRole("textbox").waitFor();
        let path = new URL(await browser.url()).pathname;
        for (let unchanged = 0; unchanged < 12;) {
          await pause(250);
          const next = new URL(await browser.url()).pathname;
          unchanged = next === path ? unchanged + 1 : 0;
          path = next;
        }
        const title = await browser.evaluate(() => document.title);
        return { path: decodeURIComponent(path), title };
      };
      const replied = async (count: number) => {
        const replies = screen.getByText(/^(first|second) fixture turn complete$/);
        for (let waited = 0; (await replies.count()) < count; waited += 250) {
          if (waited > 30_000) throw Error(`No reply after 30 s: ${await replies.count()} shown`);
          await pause(250);
        }
        await browser
          .locator('[data-chat-composer-form="true"]')
          .getByRole("button", "Stop generation")
          .waitFor({ state: "hidden" });
      };

      const control = await t3.thread({
        project: source,
        title: "Stays here",
        messages: ["Start"],
      });
      const moved = await t3.thread({
        project: source,
        title: "Ready to move",
        messages: ["Start"],
      });
      await t3.open(moved);
      await screen.getByRole("button", "Thread actions for Ready to move").tap();
      await screen.getByRole("menuitem", "Continue on another machine…").tap();
      await screen.getByRole("button", /^Move to /).tap();
      // The app follows a moved thread to its copy on the other machine.
      await browser.waitForURL(new RegExp(`/${there}/`));
      await note(`moved source here: ${await moveState(moved.threadId)}`);
      await app.screenshot("source-moved");

      await fork(control.threadId, "fork-of-control", "Fork of the thread that stayed");
      await fork(moved.threadId, "fork-of-moved", "Fork of the moved thread");

      // Control: a fork of a thread that never moved.
      await t3.open({ threadId: "fork-of-control" });
      const controlObserved = {
        move: await moveState("fork-of-control"),
        page: await settledPage(),
        send: await send("fork-of-control", "Continue in the control fork"),
      };
      await note(`control fork: ${JSON.stringify(controlObserved)}`);
      await replied(2);
      await app.screenshot("control-fork-replies");
      if (
        controlObserved.move !== "none" ||
        controlObserved.page.path !== `/${here}/fork-of-control` ||
        controlObserved.send !== "accepted"
      ) {
        throw Error(`The control fork did not stay here: ${JSON.stringify(controlObserved)}`);
      }

      await t3.open({ threadId: "fork-of-moved" });
      const move = await moveState("fork-of-moved");
      const page = await settledPage();
      await app.screenshot("moved-fork-opened");
      const sent = await send("fork-of-moved", "Continue in the fork of the moved thread");
      await note(`moved fork: ${JSON.stringify({ move, page, send: sent })}`);
      expect({ move, page: page.path, send: sent }).toEqual({
        move: "none",
        page: `/${here}/fork-of-moved`,
        send: "accepted",
      });
      await replied(2);
      await app.screenshot("moved-fork-replies");
    } finally {
      await server.stop();
    }
  },
);
