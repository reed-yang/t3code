# PR #48498 real-app evidence

PR: "fix(server): a fork of a moved thread no longer inherits the move".
Head `1d55ac14a0` (re-read with `gh pr view 48498 --json headRefOid` on 2026-12-03, unchanged).
Base `32b4ca1e3f`, the main commit merged into the head (second parent of `1d55ac14a0`).

## Result

`scripts/prove-scenario.ts` ran twice; both runs exited 0 with
"Proven: the scenario fails on base `32b4ca1e3f` and passes on head `1d55ac14a0`."
The screenshots come from run 1.

| | Base `32b4ca1e3f` | Head `1d55ac14a0` |
| --- | --- | --- |
| Fork's move state on server A | `departed to Scenario as thread:import:…` (the source's copy on B) | none |
| Page after opening the fork's link on A | replaced by `/<B>/thread:import:…`, titled "Destination checkout / Ready to move" | stays on `/<A>/fork-of-moved`, "Source checkout / Fork of the moved thread" |
| A's sidebar | the fork is not listed | the fork is listed |
| `message.dispatch` to the fork on A | refused: "This thread moved to Scenario. Continue it there." | accepted; Replay replies |
| Control: fork of a thread that never moved | stays on A, message accepted, Replay replies | same |

## Files

- `fork-of-moved-thread-stays-here.e2e.ts`: the scenario, written as an uncommitted file in a
  detached worktree at the head. It follows `handoff-picks-project-on-linked-machine.e2e.ts` and
  uses `second-server.ts` unchanged.
- `run-prove.sh`: the driver that ran the proof (paths redacted).
- `proof-run1.md`: the Markdown that `prove-scenario.ts` wrote for run 1. Image links were
  rewritten to the file names below, and the automatic base failure capture was left out because
  it shows the same page as `before-003-moved-fork-opened.png`.
- `prove-run1.txt`, `prove-run2.txt`: transcripts of both prove runs, including base `vp i`, both
  e2e runs, the scenario's fact lines and the proof JSON. ANSI codes and download progress bars
  were removed. The operator's home is shown as `~` and the scratch HOME as `$RT`.
- `before-001-source-moved.png`, `after-001-source-moved.png`: after the UI move, the app shows
  the source's copy on B. The two commits look the same here.
- `before-002-control-fork-replies.png`, `after-002-control-fork-replies.png`: the control fork
  on A after its message got a reply. The two commits look the same here.
- `before-003-moved-fork-opened.png`, `after-003-moved-fork-opened.png`: the fork of the moved
  thread, opened by its link on A.
- `after-004-moved-fork-replies.png`: head only. The fork of the moved thread after its message
  got a reply. Base stops at the assertion before this step.

## Method

- Environment: macOS 26.7 (Darwin 25.6.0, arm64), Node 26.0.0, e2e 0.24.0 with Chrome Headless
  Shell 156.0.8078.4, viewport 1280 × 800, default theme. The `Replay (dev)` provider
  (`multi-turn` recording) was the only agent, and real providers were turned off.
- Two servers ran from the checkout under test. Server A is the scenario app on
  `<worktree>/.t3/scenarios`. Server B is the second server on `<worktree>/.t3/scenarios-second-environment`.
  Both homes are recreated on each run. HOME was a scratch directory (`$RT`), and the `T3CODE_*`
  variables of the calling T3 thread were unset.
- Setup used the app's own interfaces, not database edits. Projects were created through A's and
  B's HTTP API. B's project fetched `main` from A's project, as in the model scenario. The two
  threads were started with the app CLI (`thread start --provider devReplay`).
  `linkedEnvironmentsEnabled` was set through `server.updateSettings` on both servers. A was
  linked to B through `peerLinks.link` with a pairing code from B's CLI (`full-access`).
- Steps, the same on both commits:
  1. Move "Ready to move" from A to B in the web UI: Thread actions, then "Continue on another
     machine…", then "Move to Scenario". Wait until the app shows B's copy.
  2. Dispatch `thread.fork` on A through `orchestration.dispatchCommand`, with the fields that
     MCP `t3_thread_transfer` sends: `sourcePoint: latest_stable`, `createdBy: "agent"` and
     `creationSource: "mcp"`. Fixed target ids are `fork-of-control` and `fork-of-moved`.
  3. Open each fork with `t3.open` and wait for the page path to stay unchanged for 3 s. Read
     the fork's `handoff` from A's `orchestration.subscribeShell` snapshot. Dispatch
     `message.dispatch` to the fork the way the web composer does.
  4. The control (`fork-of-control`) is checked with a plain error, not an `expect`, so a
     broken control makes the run count as "could not run" and never as proof. The one `expect`
     compares `{move, page, send}` for `fork-of-moved`.
- Run as `node scripts/prove-scenario.ts <scenario> --base 32b4ca1e3f…` without
  `--upload-command`. This is the command that `vp run scenarios:prove` runs. Calling it through
  `vp run` failed before any test ran, because the repo-local `vp` shim could not find pnpm
  under the scratch HOME.

## Disclosures and differences from the expected picture

- No fixture edits, row inserts or simulated state. The move was real, between two running
  servers over loopback.
- Both servers are labelled "Scenario" because `second-server.ts` uses `SCENARIO_MACHINE_ENV`.
  So the refusal reads "moved to Scenario", and the UI shows "Scenario → Scenario".
- The fork was dispatched over the client WebSocket RPC, not through the MCP tool. The server
  stamps `createdBy: "user"` on commands from the WebSocket and keeps `creationSource: "mcp"`.
  The fork planner that the PR changes does not read either field.
- The "This thread continues on …" banner was not captured on either commit. Once a thread is
  `departed`, the app follows it at once: first to `/linked/<A>/<B>/…?connect=true`, then to
  `/<B>/…` after it pairs with B automatically. On an exploratory head run, waiting for the
  banner text, as `handoff-picks-project-on-linked-machine.e2e.ts` does, timed out after 30 s.
  The scenario now waits for the URL to reach B instead.
- On base the composer is open after the fork's link is opened. It belongs to the source's live
  copy on B, not to the fork, so a message typed there would go to B's thread.
- Exploratory runs before the proof: head failed once on the banner wait (scenario issue, fixed),
  then passed; base failed once on the same assertion as the proof.

## Not shown

- The MCP tool `t3_thread_transfer` itself, or an agent calling it; the same `thread.fork`
  command was sent over the client RPC.
- Sending through the composer: on head the message went through `orchestration.dispatchCommand`
  with the composer's fields, and the screenshot shows its reply in the fork.
- A fork of a thread whose move is still pending or in progress, and whether such a fork moves
  with its source.
- Mobile and desktop clients; a web client that is not connected to B (the linked view only,
  without auto-pairing).
- Screen recordings were made by e2e but not kept.
