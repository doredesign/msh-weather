// What the Worker's Cron Triggers do (plan 11, decision 8). The first starts
// each refresh (refreshDispatch.ts). The second is the watch, which checks on
// it half an hour and an hour later: it reads each part's time from the
// bucket, and if the refresh held any back, asks GitHub how its run went. If
// the snow data is what is missing, either check starts the refresh again, on
// a new machine (ADR-0036); the last check also emails Peter. The
// bucket, the network, the email binding and the clock come in from
// src/worker.ts.

import { PART, PART_FILE, type PartId } from "./dataParts";
import type { DataBucket } from "./dataRoute";
import { type Fetcher, type RefreshEnv, startRefresh } from "./refreshDispatch";
import { runJobsRequest, toWorkflowJobs, toWorkflowRuns, workflowRunsRequest } from "./refreshRuns";
import {
  REFRESH_CRON,
  TOKEN_SECRET_NAME,
  WATCH_CRON,
  WATCH_EMAIL,
  WATCH_EMAIL_TO_SECRET_NAME,
} from "./refreshSettings";
import {
  GITHUB_FINDING,
  type GithubFinding,
  isLastCheck,
  isRetryPartStale,
  latestRunSince,
  needsEmail,
  needsRetry,
  partRefreshedUtc,
  type PartTimes,
  refreshStartBefore,
  RETRY,
  type RetryResult,
  type StalePart,
  staleParts,
  type WatchEmail,
  watchEmail,
} from "./refreshWatch";

// The part of Cloudflare's send_email binding the watch uses: its structured
// form, with to, from as { name, email }, subject and text.
export interface EmailBinding {
  send(message: {
    to: string;
    from: { name: string; email: string };
    subject: string;
    text: string;
  }): Promise<{ messageId: string }>;
}
// The binding and the second secret are missing until Peter's one-time setup
// (docs/One-time-setup.md, section 8) and the deploy that follows it.
export interface WatchEnv extends RefreshEnv {
  readonly DATA: DataBucket;
  readonly WATCH_EMAIL: EmailBinding;
  readonly WATCH_EMAIL_TO?: string;
}

// The parts of Cloudflare's ScheduledController the handler reads.
// `cron` is the exact expression from wrangler.jsonc; `scheduledTime` is when
// the trigger was due, in milliseconds, so a late firing asks about the
// right refresh.
export interface CronEvent {
  readonly cron: string;
  readonly scheduledTime: number;
}

const STATUS_OK = 200;

export function secret(value: string | undefined, name: string): string {
  if (value === undefined || value === "") {
    throw new Error(`Running the refresh watch: the secret ${name} is not set`);
  }
  return value;
}

async function readPartTime(bucket: DataBucket, part: PartId): Promise<string | null> {
  const stored = await bucket.get(PART_FILE[part]);
  if (stored === null) return null;
  return partRefreshedUtc(part, await new Response(stored.body).json());
}

async function readPartTimes(bucket: DataBucket): Promise<PartTimes> {
  const [estimate, forecast, notes, bivouac, satellite, stations] = await Promise.all([
    readPartTime(bucket, PART.ESTIMATE),
    readPartTime(bucket, PART.FORECAST),
    readPartTime(bucket, PART.NOTES),
    readPartTime(bucket, PART.BIVOUAC),
    readPartTime(bucket, PART.SATELLITE),
    readPartTime(bucket, PART.STATIONS),
  ]);
  return {
    [PART.ESTIMATE]: estimate,
    [PART.FORECAST]: forecast,
    [PART.NOTES]: notes,
    [PART.BIVOUAC]: bivouac,
    [PART.SATELLITE]: satellite,
    [PART.STATIONS]: stations,
  };
}

async function readGithub(send: Fetcher, request: Request, what: string): Promise<unknown> {
  const response = await send(request);
  if (response.status !== STATUS_OK) {
    throw new Error(
      `Reading ${what} at ${request.url}: GitHub answered ${String(response.status)}: ${await response.text()}`,
    );
  }
  return await response.json();
}

// Asks GitHub about the refresh. A failure becomes the email's news, not a
// silent cron error: an expired token stops the refresh and this question
// alike (R-0002).
export async function askGithub(
  token: string,
  send: Fetcher,
  refreshStart: Date,
): Promise<GithubFinding> {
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

// What the bucket says about the refresh due at or before watchTime: each
// part's time, and the parts that refresh did not publish.
export interface BucketFinding {
  readonly refreshStart: Date;
  readonly times: PartTimes;
  readonly stale: readonly StalePart[];
}

export async function readBucketFinding(
  bucket: DataBucket,
  watchTime: Date,
): Promise<BucketFinding> {
  const refreshStart = refreshStartBefore(watchTime);
  const times = await readPartTimes(bucket);
  return { refreshStart, times, stale: staleParts(times, refreshStart) };
}

// Sends an email to the address in WATCH_EMAIL_TO, from the site's sender.
// A send that throws (Cloudflare's E_* codes) passes the throw on.
export async function sendWatchEmail(env: WatchEnv, email: WatchEmail): Promise<string> {
  const { messageId } = await env.WATCH_EMAIL.send({
    to: secret(env.WATCH_EMAIL_TO, WATCH_EMAIL_TO_SECRET_NAME),
    from: { name: WATCH_EMAIL.FROM_NAME, email: WATCH_EMAIL.FROM_ADDRESS },
    subject: email.subject,
    text: email.text,
  });
  return messageId;
}

// Starts the refresh again when that could help. A failure is logged, and is
// the email's news at the last check.
async function retryRefresh(
  token: string,
  send: Fetcher,
  stale: readonly StalePart[],
  github: GithubFinding,
): Promise<RetryResult> {
  if (!needsRetry(stale, github)) return { kind: RETRY.NONE };
  try {
    await startRefresh(token, send);
    return { kind: RETRY.STARTED };
  } catch (error) {
    console.error(error);
    return { kind: RETRY.FAILED, problem: String(error) };
  }
}

// The watch. Returns the subject it sent, or null when it sent nothing: every
// part was fresh enough, or this was the first check, which leaves the email
// to the last. A send that throws fails the cron run, and Workers Logs record it.
export async function watchRefresh(
  env: WatchEnv,
  send: Fetcher,
  watchTime: Date,
): Promise<string | null> {
  const { refreshStart, stale } = await readBucketFinding(env.DATA, watchTime);
  const isLast = isLastCheck(watchTime, refreshStart);
  const hasWork = isLast ? needsEmail(stale, refreshStart) : isRetryPartStale(stale);
  if (!hasWork) return null;
  const token = secret(env.GITHUB_DISPATCH_TOKEN, TOKEN_SECRET_NAME);
  const github = await askGithub(token, send, refreshStart);
  const retry = await retryRefresh(token, send, stale, github);
  if (!isLast) return null;
  const email = watchEmail({ refreshStart, stale, github, retry });
  await sendWatchEmail(env, email);
  return email.subject;
}

// The Worker's scheduled handler: each cron in wrangler.jsonc to its job,
// told apart by the exact expression. A throw fails the cron run.
export async function runCronTrigger(
  event: CronEvent,
  env: WatchEnv,
  send: Fetcher,
): Promise<void> {
  if (event.cron === REFRESH_CRON) {
    await startRefresh(env.GITHUB_DISPATCH_TOKEN, send);
    return;
  }
  if (event.cron === WATCH_CRON) {
    await watchRefresh(env, send, new Date(event.scheduledTime));
    return;
  }
  throw new Error(`Running the Cron Trigger: no job for the cron "${event.cron}"`);
}
