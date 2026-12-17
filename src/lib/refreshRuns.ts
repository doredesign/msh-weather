// The refresh's runs as GitHub's API describes them, for the watch that emails
// Peter when a refresh holds a part back (plan 11, decision 8): the requests,
// and the checks that narrow each answer to the fields the watch reads.
//
// "List workflow runs for a workflow" and "List jobs for a workflow run", REST
// API version GITHUB_API_VERSION (docs.github.com/en/rest/actions). Runs come
// newest first. A run's status and conclusion are text or null; a job's
// conclusion is null until it completes, and its steps may be left out.

import { githubHeaders } from "./refreshDispatch";
import { runJobsUrl, WORKFLOW_RUNS_PAGE_SIZE, WORKFLOW_RUNS_URL } from "./refreshSettings";

// GitHub's field names, exactly as its API writes them.
const RUNS_FIELD = { WORKFLOW_RUNS: "workflow_runs" } as const;
const RUN_FIELD = {
  ID: "id",
  STATUS: "status",
  CONCLUSION: "conclusion",
  CREATED_AT: "created_at",
  HTML_URL: "html_url",
} as const;
const JOBS_FIELD = { JOBS: "jobs" } as const;
const JOB_FIELD = { NAME: "name", CONCLUSION: "conclusion", STEPS: "steps" } as const;
const STEP_FIELD = { NAME: "name", CONCLUSION: "conclusion" } as const;
const QUERY = { PER_PAGE: "per_page" } as const;

// The values of GitHub's status and conclusion fields the watch compares against.
export const RUN_STATUS = { COMPLETED: "completed" } as const;
export const CONCLUSION = {
  SUCCESS: "success",
  FAILURE: "failure",
  CANCELLED: "cancelled",
  TIMED_OUT: "timed_out",
  SKIPPED: "skipped",
} as const;

export interface WorkflowRun {
  readonly id: number;
  readonly status: string | null;
  readonly conclusion: string | null;
  readonly createdUtc: string;
  readonly htmlUrl: string;
}
export interface WorkflowStep {
  readonly name: string;
  readonly conclusion: string | null;
}
export interface WorkflowJob {
  readonly name: string;
  readonly conclusion: string | null;
  readonly steps: readonly WorkflowStep[];
}

export function workflowRunsRequest(token: string): Request {
  const url = new URL(WORKFLOW_RUNS_URL);
  url.searchParams.set(QUERY.PER_PAGE, String(WORKFLOW_RUNS_PAGE_SIZE));
  return new Request(url, { headers: githubHeaders(token) });
}

export function runJobsRequest(token: string, runId: number): Request {
  return new Request(runJobsUrl(runId), { headers: githubHeaders(token) });
}

type JsonObject = Record<string, unknown>;

function fail(source: string, problem: string): never {
  throw new Error(`Reading GitHub's ${source}: ${problem}`);
}

function objectOf(raw: unknown, source: string, what: string): JsonObject {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    fail(source, `expected ${what} to be an object, got ${JSON.stringify(raw)}`);
  }
  return raw as JsonObject;
}

function listOf(record: JsonObject, field: string, source: string): unknown[] {
  const value = record[field];
  if (!Array.isArray(value))
    fail(source, `expected ${field} to be a list, got ${JSON.stringify(value)}`);
  return value;
}

function textOf(record: JsonObject, field: string, source: string): string {
  const value = record[field];
  if (typeof value !== "string")
    fail(source, `expected ${field} to be text, got ${JSON.stringify(value)}`);
  return value;
}

function textOrNullOf(record: JsonObject, field: string, source: string): string | null {
  const value = record[field];
  if (value === null) return null;
  return textOf(record, field, source);
}

function idOf(record: JsonObject, field: string, source: string): number {
  const value = record[field];
  if (typeof value !== "number" || !Number.isInteger(value)) {
    fail(source, `expected ${field} to be a whole number, got ${JSON.stringify(value)}`);
  }
  return value;
}

function momentOf(record: JsonObject, field: string, source: string): string {
  const value = textOf(record, field, source);
  if (Number.isNaN(Date.parse(value))) fail(source, `expected ${field} to be a time, got ${value}`);
  return value;
}

const RUNS_SOURCE = "list of refresh runs";
const JOBS_SOURCE = "list of a refresh run's jobs";

function toRun(raw: unknown): WorkflowRun {
  const run = objectOf(raw, RUNS_SOURCE, "a run");
  return {
    id: idOf(run, RUN_FIELD.ID, RUNS_SOURCE),
    status: textOrNullOf(run, RUN_FIELD.STATUS, RUNS_SOURCE),
    conclusion: textOrNullOf(run, RUN_FIELD.CONCLUSION, RUNS_SOURCE),
    createdUtc: momentOf(run, RUN_FIELD.CREATED_AT, RUNS_SOURCE),
    htmlUrl: textOf(run, RUN_FIELD.HTML_URL, RUNS_SOURCE),
  };
}

// GitHub's answer to workflowRunsRequest, narrowed to what the watch reads.
export function toWorkflowRuns(raw: unknown): WorkflowRun[] {
  const answer = objectOf(raw, RUNS_SOURCE, "the answer");
  return listOf(answer, RUNS_FIELD.WORKFLOW_RUNS, RUNS_SOURCE).map(toRun);
}

function toStep(raw: unknown): WorkflowStep {
  const step = objectOf(raw, JOBS_SOURCE, "a step");
  return {
    name: textOf(step, STEP_FIELD.NAME, JOBS_SOURCE),
    conclusion: textOrNullOf(step, STEP_FIELD.CONCLUSION, JOBS_SOURCE),
  };
}

function toJob(raw: unknown): WorkflowJob {
  const job = objectOf(raw, JOBS_SOURCE, "a job");
  // GitHub's schema does not require steps: a job that never got a runner has none.
  const steps = job[JOB_FIELD.STEPS] === undefined ? [] : listOf(job, JOB_FIELD.STEPS, JOBS_SOURCE);
  return {
    name: textOf(job, JOB_FIELD.NAME, JOBS_SOURCE),
    conclusion: textOrNullOf(job, JOB_FIELD.CONCLUSION, JOBS_SOURCE),
    steps: steps.map(toStep),
  };
}

// GitHub's answer to runJobsRequest, narrowed to what the watch reads.
export function toWorkflowJobs(raw: unknown): WorkflowJob[] {
  const answer = objectOf(raw, JOBS_SOURCE, "the answer");
  return listOf(answer, JOBS_FIELD.JOBS, JOBS_SOURCE).map(toJob);
}
