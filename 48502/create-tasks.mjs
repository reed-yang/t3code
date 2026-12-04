// Copy to <worktree>/scripts before running so imports resolve against the tested commit.
import * as Effect from 'effect/Effect';
import { rpcClient, runPromise } from './scenarios/t3.ts';
const [baseDir, origin, projectId, timeOfDay] = process.argv.slice(2);
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)) throw Error('Expected a scratch loopback server');
await runPromise(Effect.gen(function* () {
  const client = yield* rpcClient(baseDir, origin);
  for (const title of ['Daily check', 'Interrupted check']) {
    const { task } = yield* client['scheduledTasks.upsert']({
      title, prompt: `Record the scheduled ${title.toLowerCase()}.`, enabled: true,
      schedule: { type: 'fixed_time', timeOfDay }, projectId,
      workspaceStrategy: { type: 'root' }, threadMode: 'new_thread',
      modelSelection: { instanceId: 'devReplay', model: 'command-output' },
      runtimeMode: 'full-access', interactionMode: 'default',
    });
    console.log(title, task.id);
  }
}).pipe(Effect.scoped, Effect.timeout('35 seconds')));
