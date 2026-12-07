// The settings of the Worker's Cron Trigger (plan 06, ADR-0016): which
// workflow it asks GitHub to start, on which branch, and how it names itself.
// Apart from settings.ts, which is at its length limit. The times live in
// wrangler.jsonc ("triggers"), in UTC.

import { SITE_URL } from "./settings";

export const GITHUB_API_URL = "https://api.github.com";
export const GITHUB_REPOSITORY = "doredesign/msh-weather";
export const REFRESH_WORKFLOW_FILE = "refresh.yml";
export const REFRESH_REF = "main";
// From API version 2026-03-10 the dispatch endpoint answers 200 with the run it
// started (it answered 204 before); pinned so that answer can't change under us.
export const GITHUB_API_VERSION = "2026-03-10";
export const DISPATCH_URL = `${GITHUB_API_URL}/repos/${GITHUB_REPOSITORY}/actions/workflows/${REFRESH_WORKFLOW_FILE}/dispatches`;
// GitHub refuses requests without a User-Agent. The site's own, never a person.
export const DISPATCH_USER_AGENT = `msh-weather (+${SITE_URL})`;
// The Worker secret holding the fine-grained token (Actions: write, this
// repository only); Peter sets it with `wrangler secret put`.
export const TOKEN_SECRET_NAME = "GITHUB_DISPATCH_TOKEN";
