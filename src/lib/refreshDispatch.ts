// What the Worker's Cron Trigger does (plan 06, ADR-0016): ask GitHub to start
// the refresh workflow. The times live in wrangler.jsonc ("triggers"), in UTC.
// The network comes in from src/worker.ts, so this file is pure and tested.
//
// GitHub's "Create a workflow dispatch event" endpoint. From API version
// 2026-03-10 it answers 200 with the run it started (it answered 204 before);
// the version is pinned so that answer can't change under us. The token is a
// fine-grained one for this repository only, with Actions: write.

import { SITE_URL } from "./settings";

const GITHUB_API_URL = "https://api.github.com";
const GITHUB_REPOSITORY = "doredesign/msh-weather";
const REFRESH_WORKFLOW_FILE = "refresh.yml";
export const REFRESH_REF = "main";
export const GITHUB_API_VERSION = "2026-03-10";
export const DISPATCH_URL = `${GITHUB_API_URL}/repos/${GITHUB_REPOSITORY}/actions/workflows/${REFRESH_WORKFLOW_FILE}/dispatches`;
// GitHub refuses requests without a User-Agent. The site's own, never a person.
const USER_AGENT = `msh-weather (+${SITE_URL})`;
const GITHUB_JSON = "application/vnd.github+json";
const TOKEN_SECRET_NAME = "GITHUB_DISPATCH_TOKEN";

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

export function refreshDispatchRequest(token: string): Request {
  return new Request(DISPATCH_URL, {
    method: METHOD_POST,
    headers: {
      [HEADER.ACCEPT]: GITHUB_JSON,
      [HEADER.API_VERSION]: GITHUB_API_VERSION,
      [HEADER.AUTHORIZATION]: `Bearer ${token}`,
      [HEADER.USER_AGENT]: USER_AGENT,
    },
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
