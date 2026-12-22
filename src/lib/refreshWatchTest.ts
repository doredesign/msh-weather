// The refresh watch's test, run on the deployed Worker (plan 11, stage G):
// a POST to WATCH_TEST.PATH carrying the key in the Worker secret
// WATCH_TEST_TOKEN runs the watch now and always emails what it found, so
// Peter can see the email setup work without waiting for a refresh to fail.
// scripts/test-watch-email.sh stores a one-time key, asks, and deletes the
// secret again. Any request without that key, or while the secret is unset,
// gets the site's ordinary 404, so the address gives nothing away.
//
// The test reads the real bucket and asks GitHub with the real token, so the
// email also shows whether the dispatch token still works. It never starts a
// refresh, as the watch itself may (ADR-0036).

import { PART_IDS, PART_NAME } from "./dataParts";
import type { Fetcher } from "./refreshDispatch";
import {
  TOKEN_SECRET_NAME,
  WATCH_EMAIL,
  WATCH_TEST,
  type WATCH_TEST_KEY_SECRET_NAME,
} from "./refreshSettings";
import {
  capitalized,
  GITHUB_FINDING,
  type GithubFinding,
  needsEmail,
  RETRY,
  type WatchEmail,
  watchEmail,
  watchMoment,
} from "./refreshWatch";
import {
  askGithub,
  type BucketFinding,
  readBucketFinding,
  secret,
  sendWatchEmail,
  type WatchEnv,
} from "./refreshWatchRun";

// The test's key is missing between tests, which closes the address.
export type WatchTestEnv = WatchEnv &
  Readonly<Partial<Record<typeof WATCH_TEST_KEY_SECRET_NAME, string>>>;

export interface WatchTestReport extends BucketFinding {
  readonly github: GithubFinding;
}

// What the test answers: the email it sent.
export interface WatchTestSent {
  readonly subject: string;
  readonly messageId: string;
}

const METHOD_POST = "POST";
const AUTHORIZATION = "Authorization";
const BEARER = "Bearer ";
const STATUS_FAILED = 500;
const SHA_256 = "SHA-256";

function partLine(report: WatchTestReport, part: (typeof PART_IDS)[number]): string {
  const time = report.times[part];
  const when = time === null ? "not in the bucket" : `refreshed ${watchMoment(time)}`;
  return `- ${capitalized(PART_NAME[part])}: ${when}.`;
}

function githubLine(github: GithubFinding, started: string): string {
  if (github.kind === GITHUB_FINDING.UNREADABLE) {
    return `GitHub would not answer the watch: ${github.problem}\nThe dispatch token is the likely cause; section 6 of docs/One-time-setup.md makes a new one.`;
  }
  if (github.kind === GITHUB_FINDING.NO_RUN) {
    return `GitHub answered: it has no refresh run since ${started}.`;
  }
  const { run } = github;
  const state = [run.status, run.conclusion].filter((word) => word !== null).join(", ");
  return `GitHub answered: the newest refresh run since then is ${state}.\n${run.htmlUrl}`;
}

function verdictLine(report: WatchTestReport): string {
  if (!needsEmail(report.stale, report.refreshStart)) {
    return "For this refresh, the watch's own run sends nothing: every part is fresh enough.";
  }
  return `For this refresh, the watch's own run sends: "${watchEmail({ ...report, retry: { kind: RETRY.NONE } }).subject}"`;
}

// The test's email: every part's time, what GitHub said, and what the watch
// itself would send for this refresh, if anything.
export function watchTestEmail(report: WatchTestReport): WatchEmail {
  const started = watchMoment(report.refreshStart.getTime());
  const lines = PART_IDS.map((part) => partLine(report, part));
  return {
    subject: `${WATCH_TEST.SUBJECT_LEAD}: ${WATCH_EMAIL.SUBJECT_LEAD}: the watch checked the ${started} refresh`,
    text: [
      `You asked the Worker for a test of the refresh watch. This is what it finds for the refresh due at ${started}. The parts in the bucket:`,
      lines.join("\n"),
      githubLine(report.github, started),
      verdictLine(report),
    ].join("\n\n"),
  };
}

// Runs the watch at `now` and emails what it found, whatever that is.
export async function testWatch(
  env: WatchTestEnv,
  send: Fetcher,
  now: Date,
): Promise<WatchTestSent> {
  const finding = await readBucketFinding(env.DATA, now);
  const github = await askGithub(
    secret(env.GITHUB_DISPATCH_TOKEN, TOKEN_SECRET_NAME),
    send,
    finding.refreshStart,
  );
  const email = watchTestEmail({ ...finding, github });
  return { subject: email.subject, messageId: await sendWatchEmail(env, email) };
}

async function digest(text: string): Promise<string> {
  const bytes = await crypto.subtle.digest(SHA_256, new TextEncoder().encode(text));
  return [...new Uint8Array(bytes)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

// Compares digests rather than the keys, so the time the comparison takes
// says nothing about how much of a guessed key was right.
async function isTestKey(request: Request, key: string | undefined): Promise<boolean> {
  const offered = request.headers.get(AUTHORIZATION);
  if (key === undefined || key === "" || offered?.startsWith(BEARER) !== true) return false;
  const [offeredDigest, keyDigest] = await Promise.all([
    digest(offered.slice(BEARER.length)),
    digest(key),
  ]);
  return offeredDigest === keyDigest;
}

// The Worker's answer to a test request, or null for any request that is not
// one, which the Worker then answers as usual (a 404 at this path). A test
// that fails answers 500 with the error, which only the key's holder sees.
export async function answerWatchTest(
  request: Request,
  env: WatchTestEnv,
  send: Fetcher,
  now: Date,
): Promise<Response | null> {
  const isTestRequest =
    new URL(request.url).pathname === WATCH_TEST.PATH && request.method === METHOD_POST;
  if (!isTestRequest || !(await isTestKey(request, env.WATCH_TEST_TOKEN))) return null;
  try {
    return Response.json(await testWatch(env, send, now));
  } catch (error) {
    console.error(error);
    return new Response(`${String(error)}\n`, { status: STATUS_FAILED });
  }
}
