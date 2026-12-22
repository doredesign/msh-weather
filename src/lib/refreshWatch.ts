// The watch an hour after each refresh starts (plan 11, decision 8): which
// parts that refresh did not publish, whether that is worth an email to
// Peter, and the email's words. Pure: the parts' times come from the bucket,
// the runs and jobs from GitHub, and the clock from the Cron Trigger, all
// handed in by the Worker.
//
// One watch covers a part the refresh refused, any other failure, a refresh
// still running, and a refresh that never started (R-0002), which no step in
// the workflow could report.

import { PART_IDS, PART_NAME, PART_TIME_FIELD, type PartId } from "./dataParts";
import { formatMoment, listJoin, MOMENT_STYLE } from "./format";
import {
  CONCLUSION,
  RUN_STATUS,
  type WorkflowJob,
  type WorkflowRun,
  type WorkflowStep,
} from "./refreshRuns";
import {
  GITHUB_REPOSITORY,
  PART_JOBS,
  PART_STEPS,
  REFRESH_HOURS_UTC,
  REFRESH_MINUTE_UTC,
  WATCH_EMAIL,
  WATCH_GRACE_MS,
} from "./refreshSettings";

// Each part's refreshed_utc as the bucket holds it, or null when the bucket
// has no copy of that part at all.
export type PartTimes = Readonly<Record<PartId, string | null>>;

export interface StalePart {
  readonly part: PartId;
  readonly refreshedUtc: string | null;
}

// What GitHub said about the refresh: the newest run since its start and that
// run's jobs; no run since then; or no answer the watch could read (the
// dispatch token expired, say), with what went wrong.
export const GITHUB_FINDING = { RUN: "run", NO_RUN: "no run", UNREADABLE: "unreadable" } as const;
export type GithubFinding =
  | {
      readonly kind: typeof GITHUB_FINDING.RUN;
      readonly run: WorkflowRun;
      readonly jobs: readonly WorkflowJob[];
    }
  | { readonly kind: typeof GITHUB_FINDING.NO_RUN }
  | { readonly kind: typeof GITHUB_FINDING.UNREADABLE; readonly problem: string };

export interface WatchReport {
  readonly refreshStart: Date;
  readonly stale: readonly StalePart[];
  readonly github: GithubFinding;
}

export interface WatchEmail {
  readonly subject: string;
  readonly text: string;
}

const MS_PER_DAY = 86_400_000;

// When the refresh the watch is asking about was due to start: the latest
// refresh time at or before the watch's own time.
export function refreshStartBefore(watchTime: Date): Date {
  const today = Date.UTC(
    watchTime.getUTCFullYear(),
    watchTime.getUTCMonth(),
    watchTime.getUTCDate(),
  );
  const starts = [today - MS_PER_DAY, today].flatMap((day) =>
    REFRESH_HOURS_UTC.map((hour) => day + Date.UTC(1970, 0, 1, hour, REFRESH_MINUTE_UTC)),
  );
  const before = starts.filter((start) => start <= watchTime.getTime());
  return new Date(Math.max(...before));
}

// A part's file, as fetched from the bucket, narrowed to its time field.
export function partRefreshedUtc(part: PartId, raw: unknown): string {
  const field = PART_TIME_FIELD[part];
  const where = `Reading ${field} from the ${part} part`;
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    throw new Error(`${where}: expected an object, got ${JSON.stringify(raw)}`);
  }
  const value = (raw as Record<string, unknown>)[field];
  if (typeof value !== "string" || Number.isNaN(Date.parse(value))) {
    throw new Error(`${where}: expected an ISO 8601 time, got ${JSON.stringify(value)}`);
  }
  return value;
}

// The parts the refresh that started at refreshStart did not publish.
export function staleParts(times: PartTimes, refreshStart: Date): StalePart[] {
  return PART_IDS.map((part) => ({ part, refreshedUtc: times[part] })).filter(
    ({ refreshedUtc }) =>
      refreshedUtc === null || Date.parse(refreshedUtc) < refreshStart.getTime(),
  );
}

// Whether any stale part is old enough to email about (WATCH_GRACE_MS). A
// part missing from the bucket always is.
export function needsEmail(stale: readonly StalePart[], refreshStart: Date): boolean {
  return stale.some(
    ({ part, refreshedUtc }) =>
      refreshedUtc === null ||
      refreshStart.getTime() - Date.parse(refreshedUtc) > WATCH_GRACE_MS[part],
  );
}

// The newest run created at or after the refresh's start, or null when GitHub
// has none: the refresh never started.
export function latestRunSince(
  runs: readonly WorkflowRun[],
  refreshStart: Date,
): WorkflowRun | null {
  const since = runs.filter((run) => Date.parse(run.createdUtc) >= refreshStart.getTime());
  return since.toSorted((one, other) => other.createdUtc.localeCompare(one.createdUtc))[0] ?? null;
}

export const WATCH_OUTCOME = {
  UNCHECKED: "unchecked",
  NEVER_STARTED: "never started",
  STILL_RUNNING: "still running",
  NOTHING_PUBLISHED: "nothing published",
  PARTS_HELD: "parts held",
} as const;
export type WatchOutcome = (typeof WATCH_OUTCOME)[keyof typeof WATCH_OUTCOME];

export function watchOutcome({ github, stale }: WatchReport): WatchOutcome {
  if (github.kind === GITHUB_FINDING.UNREADABLE) return WATCH_OUTCOME.UNCHECKED;
  if (github.kind === GITHUB_FINDING.NO_RUN) return WATCH_OUTCOME.NEVER_STARTED;
  if (github.run.status !== RUN_STATUS.COMPLETED) return WATCH_OUTCOME.STILL_RUNNING;
  if (stale.length === PART_IDS.length) return WATCH_OUTCOME.NOTHING_PUBLISHED;
  return WATCH_OUTCOME.PARTS_HELD;
}

// The conclusions that stop a step or a job, and how the email says each.
const STOPPED: Readonly<Record<string, string>> = {
  [CONCLUSION.FAILURE]: "failed",
  [CONCLUSION.CANCELLED]: "was canceled",
  [CONCLUSION.TIMED_OUT]: "timed out",
};

function stoppedWord(conclusion: string | null): string | undefined {
  return conclusion === null ? undefined : STOPPED[conclusion];
}

function stepLine(job: WorkflowJob, step: WorkflowStep): string | null {
  const word = stoppedWord(step.conclusion);
  return word === undefined ? null : `the ${job.name} job's step "${step.name}" ${word}`;
}

// Why a part was held back, from the jobs it passes through: each step that
// stopped, or else each job that did, or else the steps to look at: GitHub
// reports a step that may fail without stopping the run as passed.
function stoppedBy(part: PartId, jobs: readonly WorkflowJob[]): string {
  const partJobs = jobs.filter((job) => PART_JOBS[part].some((name) => name === job.name));
  const steps = partJobs.flatMap((job) => job.steps.map((step) => stepLine(job, step)));
  const stoppedSteps = steps.filter((line) => line !== null);
  if (stoppedSteps.length > 0) return `Stopped where ${listJoin(stoppedSteps)}.`;
  const stoppedJobs = partJobs.flatMap((job) => {
    const word = stoppedWord(job.conclusion);
    return word === undefined ? [] : [`the ${job.name} job ${word}`];
  });
  if (stoppedJobs.length > 0) return `Stopped where ${listJoin(stoppedJobs)}.`;
  const making = PART_STEPS[part];
  const named = listJoin(making.steps.map((step) => `"${step}"`));
  return `The run went on without it. To see why, look in the ${making.job} job's log at ${named}.`;
}

export const watchMoment = (time: string | number): string =>
  formatMoment(time, MOMENT_STYLE.REFRESHED);
export const capitalized = (words: string): string =>
  words.charAt(0).toUpperCase() + words.slice(1);

function partLine({ part, refreshedUtc }: StalePart, github: GithubFinding): string {
  const when =
    refreshedUtc === null ? "never published" : `last refreshed ${watchMoment(refreshedUtc)}`;
  const why = github.kind === GITHUB_FINDING.RUN ? ` ${stoppedBy(part, github.jobs)}` : "";
  return `- ${capitalized(PART_NAME[part])}: ${when}.${why}`;
}

function subjectEnd(outcome: WatchOutcome, stale: readonly StalePart[]): string {
  if (outcome === WATCH_OUTCOME.UNCHECKED) return "could not be checked";
  if (outcome === WATCH_OUTCOME.NEVER_STARTED) return "never started";
  if (outcome === WATCH_OUTCOME.STILL_RUNNING) return "is still running";
  if (outcome === WATCH_OUTCOME.NOTHING_PUBLISHED) return "published nothing";
  return `held back ${listJoin(stale.map(({ part }) => PART_NAME[part]))}`;
}

function opening(report: WatchReport, outcome: WatchOutcome, started: string): string {
  const { github, stale } = report;
  if (github.kind === GITHUB_FINDING.UNREADABLE) {
    return `GitHub would not say how the refresh that started at ${started} went. ${github.problem}\n\nThese parts are not from that refresh:`;
  }
  if (outcome === WATCH_OUTCOME.NEVER_STARTED) {
    return `The refresh due at ${started} never started: GitHub has no refresh run since then. These parts are from an earlier refresh:`;
  }
  if (outcome === WATCH_OUTCOME.STILL_RUNNING) {
    return `The refresh that started at ${started} is still running an hour later, and has not yet published these parts:`;
  }
  if (outcome === WATCH_OUTCOME.NOTHING_PUBLISHED) {
    return `The refresh that started at ${started} published nothing. These parts are from an earlier refresh:`;
  }
  const parts = stale.length === 1 ? "one part" : `${String(stale.length)} parts`;
  return `The refresh that started at ${started} held back ${parts}:`;
}

const RUN_BY_HAND = `A run by hand fills the gap meanwhile:\n\ngh workflow run refresh --repo ${GITHUB_REPOSITORY}`;

function closing(github: GithubFinding): string {
  if (github.kind === GITHUB_FINDING.UNREADABLE) {
    return `The dispatch token is the likely cause: once it expires, GitHub turns away this question and the request that starts each refresh alike. Section 6 of docs/One-time-setup.md makes a new one. ${RUN_BY_HAND}`;
  }
  if (github.kind === GITHUB_FINDING.NO_RUN) {
    return `Either GitHub turned the Worker's request away or it was never sent. The Worker's logs say what GitHub answered: Cloudflare dashboard, Workers & Pages, msh-weather, Logs. If the dispatch token has expired, section 6 of docs/One-time-setup.md makes a new one. ${RUN_BY_HAND}`;
  }
  const after =
    github.run.status === RUN_STATUS.COMPLETED
      ? "Its log says what held each part back."
      : "No second email comes for this refresh, so look at the run once it ends.";
  return `The run: ${github.run.htmlUrl}\n${after}`;
}

// The email for a watch that found parts worth emailing about (needsEmail).
export function watchEmail(report: WatchReport): WatchEmail {
  const outcome = watchOutcome(report);
  const started = watchMoment(report.refreshStart.getTime());
  const lines = report.stale.map((stale) => partLine(stale, report.github));
  return {
    subject: `${WATCH_EMAIL.SUBJECT_LEAD}: the ${started} refresh ${subjectEnd(outcome, report.stale)}`,
    text: [opening(report, outcome, started), lines.join("\n"), closing(report.github)].join(
      "\n\n",
    ),
  };
}
