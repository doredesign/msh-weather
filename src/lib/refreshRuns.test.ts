import { describe, expect, it } from "vitest";

import { runJobsRequest, toWorkflowJobs, toWorkflowRuns, workflowRunsRequest } from "./refreshRuns";
import { GITHUB_API_VERSION } from "./refreshSettings";
import { SITE_URL } from "./settings";

const TOKEN = "github_pat_test";
const RUN_URL = "https://github.com/doredesign/msh-weather/actions/runs/42";

// Trimmed from the shapes in GitHub's REST reference for API version
// 2026-03-10, with a few of the many fields the watch does not read.
const RUNS_ANSWER = {
  total_count: 2,
  workflow_runs: [
    {
      id: 42,
      name: "refresh",
      event: "workflow_dispatch",
      head_branch: "main",
      status: "completed",
      conclusion: "failure",
      created_at: "2026-12-17T12:52:04Z",
      run_started_at: "2026-12-17T12:52:04Z",
      html_url: RUN_URL,
    },
    {
      id: 41,
      status: "queued",
      conclusion: null,
      created_at: "2026-12-16T22:52:03Z",
      html_url: "https://github.com/doredesign/msh-weather/actions/runs/41",
    },
  ],
};

const JOBS_ANSWER = {
  total_count: 2,
  jobs: [
    {
      id: 7,
      run_id: 42,
      name: "data",
      status: "completed",
      conclusion: "failure",
      html_url: `${RUN_URL}/job/7`,
      started_at: "2026-12-17T12:53:00Z",
      completed_at: "2026-12-17T13:09:00Z",
      steps: [
        { name: "Set up job", status: "completed", conclusion: "success", number: 1 },
        { name: "Sanity checks", status: "completed", conclusion: "failure", number: 9 },
        { name: "Post Run actions/checkout", status: "queued", conclusion: null, number: 10 },
      ],
    },
    {
      id: 8,
      run_id: 42,
      name: "publish",
      status: "queued",
      conclusion: null,
      started_at: "2026-12-17T13:09:00Z",
    },
  ],
};

describe("the requests", () => {
  it("lists the refresh workflow's newest ten runs, with the dispatch request's headers", () => {
    const request = workflowRunsRequest(TOKEN);
    expect(request.method).toBe("GET");
    expect(request.url).toBe(
      "https://api.github.com/repos/doredesign/msh-weather/actions/workflows/refresh.yml/runs?per_page=10",
    );
    expect(request.headers.get("Authorization")).toBe(`Bearer ${TOKEN}`);
    expect(request.headers.get("X-GitHub-Api-Version")).toBe(GITHUB_API_VERSION);
    expect(request.headers.get("User-Agent")).toBe(`msh-weather (+${SITE_URL})`);
  });

  it("lists one run's jobs", () => {
    expect(runJobsRequest(TOKEN, 42).url).toBe(
      "https://api.github.com/repos/doredesign/msh-weather/actions/runs/42/jobs",
    );
  });
});

describe("reading GitHub's list of runs", () => {
  it("keeps each run's id, status, conclusion, start and link", () => {
    expect(toWorkflowRuns(RUNS_ANSWER)).toEqual([
      {
        id: 42,
        status: "completed",
        conclusion: "failure",
        createdUtc: "2026-12-17T12:52:04Z",
        htmlUrl: RUN_URL,
      },
      {
        id: 41,
        status: "queued",
        conclusion: null,
        createdUtc: "2026-12-16T22:52:03Z",
        htmlUrl: "https://github.com/doredesign/msh-weather/actions/runs/41",
      },
    ]);
  });

  it.each([
    [{ message: "Bad credentials" }, "expected workflow_runs to be a list"],
    [{ workflow_runs: [{ id: "42" }] }, "expected id to be a whole number"],
    [
      { workflow_runs: [{ ...RUNS_ANSWER.workflow_runs[0], created_at: "soon" }] },
      "expected created_at to be a time",
    ],
  ])("throws on %j, naming the source and the field", (raw, problem) => {
    expect(() => toWorkflowRuns(raw)).toThrow(`Reading GitHub's list of refresh runs: ${problem}`);
  });
});

describe("reading GitHub's list of a run's jobs", () => {
  it("keeps each job's name and conclusion, and each step's", () => {
    const [data, publish] = toWorkflowJobs(JOBS_ANSWER);
    expect(data).toEqual({
      name: "data",
      conclusion: "failure",
      steps: [
        { name: "Set up job", conclusion: "success" },
        { name: "Sanity checks", conclusion: "failure" },
        { name: "Post Run actions/checkout", conclusion: null },
      ],
    });
    expect(publish).toEqual({ name: "publish", conclusion: null, steps: [] });
  });

  it("throws on a step with no name, naming the source", () => {
    const raw = { jobs: [{ name: "data", conclusion: null, steps: [{ conclusion: "failure" }] }] };
    expect(() => toWorkflowJobs(raw)).toThrow(
      "Reading GitHub's list of a refresh run's jobs: expected name to be text, got undefined",
    );
  });
});
