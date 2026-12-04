// The Worker's entry (wrangler.jsonc "main"). Only the default export may live
// here: the Workers runtime reads every named export as an entry point of its
// own. What it does is src/lib/dataRoute.ts.

import { handleRequest } from "./lib/dataRoute";

export default { fetch: handleRequest };
