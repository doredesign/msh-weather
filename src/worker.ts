// The Worker's entry (wrangler.jsonc "main"). Only the default export may live
// here: the Workers runtime reads every named export as an entry point of its
// own. What it does is src/lib/dataRoute.ts (requests) and
// src/lib/refreshWatchRun.ts (the Cron Triggers: one starts each refresh, the
// one an hour later checks it and emails Peter when it held anything back).

import { handleRequest } from "./lib/dataRoute";
import { type CronEvent, runCronTrigger, type WatchEnv } from "./lib/refreshWatchRun";

export default {
  fetch: handleRequest,
  // A throw fails the cron run, and Workers Logs record its message.
  scheduled: (event: CronEvent, env: WatchEnv): Promise<void> =>
    runCronTrigger(event, env, (request) => fetch(request)),
};
