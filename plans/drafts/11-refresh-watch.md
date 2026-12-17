# Draft: the refresh watch in the Worker (plan 11, stage G)

For Peter to read before the Worker entry and `wrangler.jsonc` change (CLAUDE.md, Scope). Written 2026-12-17. **Peter approved it as drafted on 2026-12-17, and it is built** (session 2026-12-17-03), with one change: the cron routing lives in `runCronTrigger` in `src/lib/refreshWatchRun.ts`, so it is tested, and `src/worker.ts` only hands it the network. The local run in section 4 passed with `wrangler dev --var` for the made-up secrets, so no `.dev.vars` was needed. Later the same day Peter asked for the test email to come from the deployed Worker instead; that is `src/lib/refreshWatchTest.ts` and `scripts/test-watch-email.sh` (ADR-0028, item 14).

## What is already built (pure, tested, not yet called by anything)

- `src/lib/dataParts.ts`: the part ids (`estimate`, `forecast`, `notes`, `bivouac`, `satellite`), their bucket keys (`parts/<id>.json`, and `satellite.json` as today), each part's time field, their names in words, and `PART_STALE_AFTER_MS` (2 hours).
- `src/lib/refreshRuns.ts`: the two GitHub requests (list the refresh workflow's runs; list one run's jobs) and the checks that narrow GitHub's answers to the fields the watch reads.
- `src/lib/refreshWatch.ts`: which refresh the watch asks about, which parts it did not publish, whether that is worth an email, and the email's subject and text, for five cases: parts held back, nothing published, still running, never started, and GitHub would not answer.
- `src/lib/refreshSettings.ts`: the cron strings (built from 12:52 and 22:52 UTC and a one hour delay), the GitHub URLs, the refresh's job ids, which jobs each part passes through, the satellite view's week of grace, the email's sender, and the destination secret's name.

## 1. `wrangler.jsonc`

```diff
   // When the refresh starts (plan 06, ADR-0016): the Worker's scheduled
   // handler asks GitHub to run .github/workflows/refresh.yml. UTC, so 4:52 AM
   // and 2:52 PM Pacific standard time, an hour later in summer. Every deploy
   // replaces the crons with exactly this list. The GitHub token is the secret
   // GITHUB_DISPATCH_TOKEN (docs/One-time-setup.md), never in this file.
-  "triggers": { "crons": ["52 12,22 * * *"] },
+  // The second is the watch, an hour after each start (plan 11, decision 8):
+  // it emails Peter when that refresh held a part back or never ran. The
+  // handler tells them apart by these exact strings, which are
+  // REFRESH_CRON and WATCH_CRON in src/lib/refreshSettings.ts (a test holds
+  // them equal).
+  "triggers": { "crons": ["52 12,22 * * *", "52 13,23 * * *"] },
+
+  // The watch's email, through Cloudflare Email Sending (beta). It may send
+  // only from the site's own address on the onboarded sending domain; the
+  // Free plan delivers only to verified destination addresses. Peter's
+  // address is the secret WATCH_EMAIL_TO, never in this file. No "remote":
+  // `wrangler dev` then logs each email instead of sending it.
+  "send_email": [
+    {
+      "name": "WATCH_EMAIL",
+      "allowed_sender_addresses": ["refresh@msh-weather.nodecreek.com"],
+    },
+  ],
```

Why no `destination_address` or `allowed_destination_addresses`: either would put Peter's address in the public repo. The Free plan already limits sends to verified addresses in the account, so a leaked Worker could not mail strangers.

## 2. `src/worker.ts`

```ts
// The Worker's entry (wrangler.jsonc "main"). Only the default export may live
// here: the Workers runtime reads every named export as an entry point of its
// own. What it does is src/lib/dataRoute.ts (requests), src/lib/refreshDispatch.ts
// (the Cron Trigger that starts each refresh) and src/lib/refreshWatchRun.ts
// (the one an hour later that checks it).

import { handleRequest } from "./lib/dataRoute";
import { type RefreshEnv, startRefresh } from "./lib/refreshDispatch";
import { REFRESH_CRON, WATCH_CRON } from "./lib/refreshSettings";
import { type WatchEnv, watchRefresh } from "./lib/refreshWatchRun";

// The parts of Cloudflare's ScheduledController the handler reads.
interface CronEvent {
  readonly cron: string;
  readonly scheduledTime: number;
}

export default {
  fetch: handleRequest,
  // A throw fails the cron run, and Workers Logs record its message.
  scheduled: async (event: CronEvent, env: RefreshEnv & WatchEnv): Promise<void> => {
    const send = (request: Request): Promise<Response> => fetch(request);
    if (event.cron === REFRESH_CRON) return startRefresh(env.GITHUB_DISPATCH_TOKEN, send);
    if (event.cron === WATCH_CRON) {
      await watchRefresh(env, send, new Date(event.scheduledTime));
      return;
    }
    throw new Error(`Running the Cron Trigger: no job for the cron "${event.cron}"`);
  },
};
```

Cloudflare's docs: "The value of `controller.cron` is the exact cron expression string from your configuration", and every trigger calls the same `scheduled()` handler. `scheduledTime` is the time it was due, in milliseconds, so the watch at 13:52 asks about the refresh due at 12:52 even if the trigger fires a little late.

## 3. New: `src/lib/refreshWatchRun.ts` (the Worker's glue, tested with fakes)

```ts
// What the watch's Cron Trigger does (plan 11, decision 8): read each part's
// time from the bucket; if the refresh due an hour ago held any back, ask
// GitHub how its run went, and email Peter. The bucket, the network, the email
// binding and the clock come in from src/worker.ts.

import { PART_FILE, PART_IDS } from "./dataParts";
import type { DataBucket } from "./dataRoute";
import type { Fetcher } from "./refreshDispatch";
import { runJobsRequest, toWorkflowJobs, toWorkflowRuns, workflowRunsRequest } from "./refreshRuns";
import { TOKEN_SECRET_NAME, WATCH_EMAIL, WATCH_EMAIL_TO_SECRET_NAME } from "./refreshSettings";
import {
  GITHUB_FINDING,
  type GithubFinding,
  latestRunSince,
  needsEmail,
  partRefreshedUtc,
  type PartTimes,
  refreshStartBefore,
  staleParts,
  watchEmail,
} from "./refreshWatch";

// The part of Cloudflare's send_email binding the watch uses (its structured
// form: to, from as { name, email }, subject, text).
export interface EmailBinding {
  send(message: {
    to: string;
    from: { name: string; email: string };
    subject: string;
    text: string;
  }): Promise<{ messageId: string }>;
}
export interface WatchEnv {
  readonly DATA: DataBucket;
  readonly WATCH_EMAIL: EmailBinding;
  readonly GITHUB_DISPATCH_TOKEN?: string;
  readonly WATCH_EMAIL_TO?: string;
}

const STATUS_OK = 200;

function secret(value: string | undefined, name: string): string {
  if (value === undefined || value === "") {
    throw new Error(`Running the refresh watch: the secret ${name} is not set`);
  }
  return value;
}

async function readPartTimes(bucket: DataBucket): Promise<PartTimes> {
  const entries = await Promise.all(
    PART_IDS.map(async (part) => {
      const stored = await bucket.get(PART_FILE[part]);
      const time =
        stored === null ? null : partRefreshedUtc(part, await new Response(stored.body).json());
      return [part, time] as const;
    }),
  );
  return Object.fromEntries(entries) as PartTimes; // every PART_ID, by construction
}

async function readGithub(send: Fetcher, request: Request, what: string): Promise<unknown> {
  const response = await send(request);
  if (response.status !== STATUS_OK) {
    throw new Error(
      `Reading ${what} at ${request.url}: GitHub answered ${String(response.status)}: ${await response.text()}`,
    );
  }
  return response.json();
}

// Asks GitHub about the refresh. A failure becomes the email's news, not a
// silent cron error: an expired token stops the refresh and this question alike.
async function askGithub(token: string, send: Fetcher, refreshStart: Date): Promise<GithubFinding> {
  try {
    const runs = toWorkflowRuns(
      await readGithub(send, workflowRunsRequest(token), "the list of refresh runs"),
    );
    const run = latestRunSince(runs, refreshStart);
    if (run === null) return { kind: GITHUB_FINDING.NO_RUN };
    const jobs = toWorkflowJobs(
      await readGithub(send, runJobsRequest(token, run.id), "the run's jobs"),
    );
    return { kind: GITHUB_FINDING.RUN, run, jobs };
  } catch (error) {
    console.error(error);
    return { kind: GITHUB_FINDING.UNREADABLE, problem: String(error) };
  }
}

// Returns the subject it sent, or null when every part was fresh enough.
export async function watchRefresh(
  env: WatchEnv,
  send: Fetcher,
  watchTime: Date,
): Promise<string | null> {
  const refreshStart = refreshStartBefore(watchTime);
  const stale = staleParts(await readPartTimes(env.DATA), refreshStart);
  if (!needsEmail(stale, refreshStart)) return null;
  const to = secret(env.WATCH_EMAIL_TO, WATCH_EMAIL_TO_SECRET_NAME);
  const github = await askGithub(
    secret(env.GITHUB_DISPATCH_TOKEN, TOKEN_SECRET_NAME),
    send,
    refreshStart,
  );
  const email = watchEmail({ refreshStart, stale, github });
  await env.WATCH_EMAIL.send({
    to,
    from: { name: WATCH_EMAIL.FROM_NAME, email: WATCH_EMAIL.FROM_ADDRESS },
    subject: email.subject,
    text: email.text,
  });
  return email.subject;
}
```

The `as PartTimes` after `Object.fromEntries` is one assertion at a boundary the code builds itself; the build may instead write the five reads out by name to avoid it. Tests, with a fake bucket, fetcher and binding: every part fresh sends nothing and never calls GitHub; a stale part with a failed run sends one email naming the step; no run sends "never started"; GitHub answering 401 sends "could not be checked"; a missing secret throws before sending; a part file without its time field throws, naming the part.

A send that throws (Cloudflare's `E_*` codes, for example `E_SENDER_DOMAIN_NOT_CONFIGURED`) fails the cron run, and Workers Logs record it.

## 4. Testing it locally, without sending

`wrangler dev` runs Email Sending in a local simulator when the binding has no `"remote": true`: the installed miniflare (wrangler 4.171.0) logs "send_email binding called with MessageBuilder:" and writes the text to a temporary file, and delivers nothing. Cloudflare's local route is now `/cdn-cgi/local/scheduled` (the docs and the installed miniflare both use it; `/cdn-cgi/handler/scheduled` is not in the installed version).

1. `.dev.vars` (gitignored) with a made-up address and a made-up token:
   `WATCH_EMAIL_TO=someone@example.com` and `GITHUB_DISPATCH_TOKEN=not-a-real-token`.
2. Fill the local bucket (`node scripts/fill-local-bucket.mjs`), then put fresh parts in it, and one stale:
   `npx wrangler r2 object put msh-weather-data/parts/forecast.json --file <a part with refreshed_utc "2026-12-16T22:58:00Z"> --local`.
3. `npm run build && npx wrangler dev --test-scheduled`, then, with the watch's cron and a time just after the 12:52 refresh (2026-12-17T13:52Z):
   `curl "http://localhost:8787/cdn-cgi/local/scheduled?cron=52+13,23+*+*+*&time=1797515520000"`
4. The log shows the email. With the made-up token GitHub answers 401, so the email is the "could not be checked" one, which proves the bucket read, the decision and the send. With every part fresh, nothing is logged and GitHub is never called.

The `time` parameter overrides `scheduledTime` in epoch milliseconds (1797515520000 is 2026-12-17T13:52:00Z).

## 5. Things the docs settled, and things to know

- **Cron Triggers per account: 5 on Workers Free** (developers.cloudflare.com/workers/platform/limits/). The watch adds one; the Worker then uses two. If the account's other Workers already use four, the deploy fails. The other way, which uses no new trigger: one expression `"52 12,13,22,23 * * *"`, with the handler telling start from watch by the hour of `scheduledTime`.
- **CPU time on Free: 10 ms per Cron Trigger.** Waiting on R2, GitHub and the email binding does not count; parsing does. The parts are a few tens of KB each and GitHub's jobs answer about the same, so this should fit, but `wrangler dev` cannot measure it. If Workers Logs show the watch exceeding its CPU limit, the fix is to have the refresh upload each part with its `refreshed_utc` as R2 custom metadata and read that with `head()`, so no part is parsed.
- **A step with `continue-on-error`** (the satellite render, the notes summary) may report `success` to GitHub's API even when it failed; GitHub's docs say so for the `steps` context but not for the jobs API. Then the email says "No step failed; the run's log says why", which is true of what the API showed and still links the run.
