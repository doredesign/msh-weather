// The Worker's entry (wrangler.jsonc "main"). Only the default export may live
// here: the Workers runtime reads every named export as an entry point of its
// own. What it does is src/lib/dataRoute.ts (requests) and
// src/lib/refreshDispatch.ts (the Cron Trigger that starts each refresh).

import { handleRequest } from "./lib/dataRoute";
import { type RefreshEnv, startRefresh } from "./lib/refreshDispatch";

export default {
  fetch: handleRequest,
  // A throw fails the cron run, and Workers Logs record its message.
  scheduled: (_controller: unknown, env: RefreshEnv): Promise<void> =>
    startRefresh(env.GITHUB_DISPATCH_TOKEN, (request) => fetch(request)),
};
