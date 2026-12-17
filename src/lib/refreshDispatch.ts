// What the Worker's Cron Trigger does (plan 06, ADR-0016): ask GitHub to start
// the refresh workflow. The times live in wrangler.jsonc ("triggers"), in UTC.
// The network comes in from src/worker.ts, so this file is pure and tested.
//
// GitHub's "Create a workflow dispatch event" endpoint; its settings live in
// refreshSettings.ts.

import {
  DISPATCH_URL,
  DISPATCH_USER_AGENT,
  GITHUB_API_VERSION,
  REFRESH_REF,
  TOKEN_SECRET_NAME,
} from "./refreshSettings";

const GITHUB_JSON = "application/vnd.github+json";

const HEADER = {
  ACCEPT: "Accept",
  API_VERSION: "X-GitHub-Api-Version",
  AUTHORIZATION: "Authorization",
  USER_AGENT: "User-Agent",
} as const;
const METHOD_POST = "POST";
const STATUS_STARTED = 200;

// The secret is missing until Peter runs `wrangler secret put` (docs/One-time-setup.md).
export interface RefreshEnv {
  readonly GITHUB_DISPATCH_TOKEN?: string;
}
export type Fetcher = (request: Request) => Promise<Response>;

// What every call to GitHub's API carries: its JSON type, the pinned API
// version, the token and the site's User-Agent. The watch's reads use it too.
export function githubHeaders(token: string): Record<string, string> {
  return {
    [HEADER.ACCEPT]: GITHUB_JSON,
    [HEADER.API_VERSION]: GITHUB_API_VERSION,
    [HEADER.AUTHORIZATION]: `Bearer ${token}`,
    [HEADER.USER_AGENT]: DISPATCH_USER_AGENT,
  };
}

export function refreshDispatchRequest(token: string): Request {
  return new Request(DISPATCH_URL, {
    method: METHOD_POST,
    headers: githubHeaders(token),
    body: JSON.stringify({ ref: REFRESH_REF }),
  });
}

// Starts one refresh. Throws on any other answer, so the cron run fails and
// Workers Logs record GitHub's own words.
export async function startRefresh(token: string | undefined, send: Fetcher): Promise<void> {
  const where = `Starting the refresh at ${DISPATCH_URL}`;
  if (token === undefined || token === "") {
    throw new Error(`${where}: the secret ${TOKEN_SECRET_NAME} is not set`);
  }
  const response = await send(refreshDispatchRequest(token));
  if (response.status !== STATUS_STARTED) {
    const answer = await response.text();
    throw new Error(`${where}: GitHub answered ${String(response.status)}: ${answer}`);
  }
}
