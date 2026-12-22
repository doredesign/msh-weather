// The Worker's entry (wrangler.jsonc "main"). Only the default export may live
// here: the Workers runtime reads every named export as an entry point of its
// own. What it does is src/lib/dataRoute.ts (requests), src/lib/refreshWatchTest.ts
// (the watch's test, a POST only the holder of a one-time key gets an answer
// to) and src/lib/refreshWatchRun.ts (the Cron Triggers: one starts each
// refresh, the other checks on it twice, starts it again when the snow data is
// missing, and emails Peter when it held anything back).

import { handleRequest, type WorkerEnv } from "./lib/dataRoute";
import { type CronEvent, runCronTrigger } from "./lib/refreshWatchRun";
import { answerWatchTest, type WatchTestEnv } from "./lib/refreshWatchTest";

type Env = WorkerEnv & WatchTestEnv;

export default {
  fetch: async (request: Request, env: Env): Promise<Response> =>
    (await answerWatchTest(request, env, (sent) => fetch(sent), new Date())) ??
    (await handleRequest(request, env)),
  // A throw fails the cron run, and Workers Logs record its message.
  scheduled: (event: CronEvent, env: Env): Promise<void> =>
    runCronTrigger(event, env, (request) => fetch(request)),
};
