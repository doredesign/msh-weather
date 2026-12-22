import { describe, expect, it } from "vitest";

import { PART, PART_IDS, type PartId } from "./dataParts";
import { CONCLUSION, RUN_STATUS, type WorkflowJob, type WorkflowRun } from "./refreshRuns";
import { REFRESH_JOB, WATCH_EMAIL } from "./refreshSettings";
import {
  GITHUB_FINDING,
  type GithubFinding,
  latestRunSince,
  needsEmail,
  partRefreshedUtc,
  type PartTimes,
  refreshStartBefore,
  RETRY,
  staleParts,
  WATCH_OUTCOME,
  watchEmail,
  watchOutcome,
  type WatchReport,
} from "./refreshWatch";

// The morning refresh of 2026-12-17: due at 12:52 UTC (4:52 AM Pacific),
// watched at 13:52 UTC.
const REFRESH_START = new Date("2026-12-17T12:52:00Z");
const THIS_RUN = "2026-12-17T13:09:00Z";
const LAST_RUN = "2026-12-16T22:58:00Z";
const RUN_URL = "https://github.com/doredesign/msh-weather/actions/runs/42";

function times(overrides: Partial<Record<PartId, string | null>> = {}): PartTimes {
  const fresh: PartTimes = {
    [PART.ESTIMATE]: THIS_RUN,
    [PART.FORECAST]: THIS_RUN,
    [PART.NOTES]: THIS_RUN,
    [PART.BIVOUAC]: THIS_RUN,
    [PART.SATELLITE]: THIS_RUN,
    [PART.STATIONS]: THIS_RUN,
  };
  return { ...fresh, ...overrides };
}

function run(status: string, conclusion: string | null): WorkflowRun {
  return { id: 42, status, conclusion, createdUtc: "2026-12-17T12:52:04Z", htmlUrl: RUN_URL };
}

function job(
  name: string,
  conclusion: string | null,
  steps: WorkflowJob["steps"] = [],
): WorkflowJob {
  return { name, conclusion, steps };
}

const PASSED = [
  job(REFRESH_JOB.STATE, CONCLUSION.SUCCESS),
  job(REFRESH_JOB.NOTES, CONCLUSION.SUCCESS),
  job(REFRESH_JOB.SATELLITE, CONCLUSION.SUCCESS),
  job(REFRESH_JOB.PUBLISH, CONCLUSION.SUCCESS),
];
const FORECAST_STEP = "Forecast (one retry, then keep the live forecast)";
const DATA_FAILED = job(REFRESH_JOB.DATA, CONCLUSION.FAILURE, [
  { name: "Set up job", conclusion: CONCLUSION.SUCCESS },
  { name: FORECAST_STEP, conclusion: CONCLUSION.FAILURE },
  { name: "Sanity checks", conclusion: CONCLUSION.SKIPPED },
]);

const NO_RUN: GithubFinding = { kind: GITHUB_FINDING.NO_RUN };

function found(foundRun: WorkflowRun, jobs: readonly WorkflowJob[] = []): GithubFinding {
  return { kind: GITHUB_FINDING.RUN, run: foundRun, jobs };
}

function report(stale: WatchReport["stale"], github: GithubFinding = NO_RUN): WatchReport {
  return { refreshStart: REFRESH_START, stale, github, retry: { kind: RETRY.NONE } };
}

describe("when the watched refresh was due", () => {
  it.each([
    ["2026-12-17T13:52:00Z", "2026-12-17T12:52:00.000Z"],
    ["2026-12-17T23:52:00Z", "2026-12-17T22:52:00.000Z"],
    ["2026-12-17T12:52:00Z", "2026-12-17T12:52:00.000Z"],
    ["2026-12-17T05:00:00Z", "2026-12-16T22:52:00.000Z"],
  ])("a watch at %s asks about the refresh due at %s", (watch, start) => {
    expect(refreshStartBefore(new Date(watch)).toISOString()).toBe(start);
  });
});

describe("reading a part's time from its file", () => {
  it("reads refreshed_utc from a part the refresh splits out", () => {
    expect(partRefreshedUtc(PART.FORECAST, { refreshed_utc: THIS_RUN, models: [] })).toBe(THIS_RUN);
  });

  it("reads made_utc from the satellite view, which has carried that moment since plan 02", () => {
    expect(partRefreshedUtc(PART.SATELLITE, { made_utc: "2026-12-17T13:01+00:00" })).toBe(
      "2026-12-17T13:01+00:00",
    );
  });

  it.each([{ models: [] }, { refreshed_utc: "yesterday" }, null, []])(
    "throws on %j, naming the part and the field",
    (raw) => {
      expect(() => partRefreshedUtc(PART.NOTES, raw)).toThrow(
        "Reading refreshed_utc from the notes part",
      );
    },
  );
});

describe("which parts the refresh did not publish", () => {
  it("finds none when every part is from this refresh", () => {
    expect(staleParts(times(), REFRESH_START)).toEqual([]);
  });

  it("finds a part last refreshed before this refresh started, and one the bucket lacks", () => {
    const stale = staleParts(times({ forecast: LAST_RUN, bivouac: null }), REFRESH_START);
    expect(stale).toEqual([
      { part: PART.FORECAST, refreshedUtc: LAST_RUN },
      { part: PART.BIVOUAC, refreshedUtc: null },
    ]);
  });
});

describe("whether to email", () => {
  it("does not when every part is fresh", () => {
    expect(needsEmail(staleParts(times(), REFRESH_START), REFRESH_START)).toBe(false);
  });

  it("does when a part is even a minute older than the refresh's start", () => {
    const stale = staleParts(times({ notes: "2026-12-17T12:51:00Z" }), REFRESH_START);
    expect(needsEmail(stale, REFRESH_START)).toBe(true);
  });

  it("does when a part is missing from the bucket", () => {
    expect(needsEmail(staleParts(times({ estimate: null }), REFRESH_START), REFRESH_START)).toBe(
      true,
    );
  });

  it("does not for a satellite view a few cloudy days old", () => {
    const stale = staleParts(times({ satellite: "2026-12-14T13:01+00:00" }), REFRESH_START);
    expect(stale).toHaveLength(1);
    expect(needsEmail(stale, REFRESH_START)).toBe(false);
  });

  it("does for a satellite view more than a week old", () => {
    const stale = staleParts(times({ satellite: "2026-12-09T13:01+00:00" }), REFRESH_START);
    expect(needsEmail(stale, REFRESH_START)).toBe(true);
  });
});

describe("the run the watch reports on", () => {
  const earlier = {
    ...run(RUN_STATUS.COMPLETED, CONCLUSION.SUCCESS),
    id: 41,
    createdUtc: LAST_RUN,
  };
  const byHand = { ...run(RUN_STATUS.COMPLETED, CONCLUSION.SUCCESS), id: 43, createdUtc: THIS_RUN };

  it("is the newest run since the refresh's start", () => {
    const cron = run(RUN_STATUS.COMPLETED, CONCLUSION.FAILURE);
    expect(latestRunSince([byHand, cron, earlier], REFRESH_START)).toBe(byHand);
  });

  it("is none when the only runs are older (the refresh never started)", () => {
    expect(latestRunSince([earlier], REFRESH_START)).toBeNull();
  });
});

describe("the email", () => {
  const forecastHeld = [{ part: PART.FORECAST, refreshedUtc: LAST_RUN }];

  it("says a refresh never started, with what to check and how to fill the gap", () => {
    const stale = staleParts(
      times(Object.fromEntries(PART_IDS.map((part) => [part, LAST_RUN]))),
      REFRESH_START,
    );
    const email = watchEmail(report(stale));
    expect(watchOutcome(report(stale))).toBe(WATCH_OUTCOME.NEVER_STARTED);
    expect(email.subject).toBe(
      `${WATCH_EMAIL.SUBJECT_LEAD}: the Dec 17, 4:52 AM refresh never started`,
    );
    expect(email.text).toContain(
      "The refresh due at Dec 17, 4:52 AM never started: GitHub has no refresh run since then.",
    );
    expect(email.text).toContain("- The forecast: last refreshed Dec 16, 2:58 PM.\n");
    expect(email.text).toContain("Workers & Pages, msh-weather, Logs");
    expect(email.text).toContain("gh workflow run refresh --repo doredesign/msh-weather");
    expect(email.text).not.toContain("Stopped");
  });

  it("says GitHub would not answer, with its words, when the token may have expired", () => {
    const problem =
      'Reading the list of refresh runs at https://api.github.com/x: GitHub answered 401: {"message":"Bad credentials"}';
    const unchecked = report(forecastHeld, { kind: GITHUB_FINDING.UNREADABLE, problem });
    const email = watchEmail(unchecked);
    expect(watchOutcome(unchecked)).toBe(WATCH_OUTCOME.UNCHECKED);
    expect(email.subject).toBe("Snow page: the Dec 17, 4:52 AM refresh could not be checked");
    expect(email.text).toContain(`went. ${problem}`);
    expect(email.text).toContain("- The forecast: last refreshed Dec 16, 2:58 PM.\n");
    expect(email.text).toContain("The dispatch token is the likely cause");
    expect(email.text).toContain("gh workflow run refresh --repo doredesign/msh-weather");
  });

  it("does not ask for a run by hand when the watch has just started one", () => {
    const email = watchEmail({ ...report(forecastHeld), retry: { kind: RETRY.STARTED } });
    expect(email.text).toContain("has just started one more refresh");
    expect(email.text).not.toContain("gh workflow run");
  });

  it("says a refresh is still running, with the run's link", () => {
    const stillRunning = report(forecastHeld, found(run("in_progress", null)));
    const email = watchEmail(stillRunning);
    expect(watchOutcome(stillRunning)).toBe(WATCH_OUTCOME.STILL_RUNNING);
    expect(email.subject).toBe("Snow page: the Dec 17, 4:52 AM refresh is still running");
    expect(email.text).toContain("a refresh is still running");
    expect(email.text).toContain(`The run: ${RUN_URL}`);
  });

  it("says a refresh published nothing when every part is old", () => {
    const stale = PART_IDS.map((part) => ({ part, refreshedUtc: LAST_RUN }));
    const nothing = report(
      stale,
      found(run(RUN_STATUS.COMPLETED, CONCLUSION.FAILURE), [...PASSED, DATA_FAILED]),
    );
    expect(watchOutcome(nothing)).toBe(WATCH_OUTCOME.NOTHING_PUBLISHED);
    expect(watchEmail(nothing).subject).toBe(
      "Snow page: the Dec 17, 4:52 AM refresh published nothing",
    );
    expect(
      watchEmail(nothing)
        .text.split("\n")
        .filter((line) => line.startsWith("- ")),
    ).toHaveLength(PART_IDS.length);
  });

  it("names each part held back, since when, and the step that stopped it", () => {
    const held = report(
      [...forecastHeld, { part: PART.BIVOUAC, refreshedUtc: null }],
      found(run(RUN_STATUS.COMPLETED, CONCLUSION.FAILURE), [...PASSED, DATA_FAILED]),
    );
    const email = watchEmail(held);
    expect(watchOutcome(held)).toBe(WATCH_OUTCOME.PARTS_HELD);
    expect(email.subject).toBe(
      "Snow page: the Dec 17, 4:52 AM refresh held back the forecast and the Bivouac status",
    );
    expect(email.text).toBe(
      [
        "The refresh that started at Dec 17, 4:52 AM held back 2 parts:",
        `- The forecast: last refreshed Dec 16, 2:58 PM. Stopped where the data job's step "${FORECAST_STEP}" failed.\n` +
          `- The Bivouac status: never published. Stopped where the data job's step "${FORECAST_STEP}" failed.`,
        `The run: ${RUN_URL}\nIts log says what held each part back.`,
      ].join("\n\n"),
    );
  });

  // Plan 14: msh-stations runs in the data job and may fail alone.
  it("names the station readings when NRCS could not be read", () => {
    const stationsStep = job(REFRESH_JOB.DATA, CONCLUSION.SUCCESS, [
      { name: "Station readings", conclusion: CONCLUSION.FAILURE },
    ]);
    const held = report(
      staleParts(times({ [PART.STATIONS]: LAST_RUN }), REFRESH_START),
      found(run(RUN_STATUS.COMPLETED, CONCLUSION.SUCCESS), [...PASSED, stationsStep]),
    );
    const email = watchEmail(held);
    expect(needsEmail(held.stale, REFRESH_START)).toBe(true);
    expect(email.subject).toBe(
      "Snow page: the Dec 17, 4:52 AM refresh held back the station readings",
    );
    expect(email.text).toContain(
      `- The station readings: last refreshed Dec 16, 2:58 PM. Stopped where the data job's step "Station readings" failed.`,
    );
  });

  it("blames only the jobs a part passes through", () => {
    const satelliteHeld = report(
      [{ part: PART.SATELLITE, refreshedUtc: "2026-12-09T13:01+00:00" }],
      found(run(RUN_STATUS.COMPLETED, CONCLUSION.FAILURE), [...PASSED, DATA_FAILED]),
    );
    const text = watchEmail(satelliteHeld).text;
    expect(text).toContain("held back one part");
    expect(text).toContain("- The satellite view: last refreshed Dec 9, 5:01 AM. The run went on");
  });

  it("names a job that was canceled or timed out when no step says so", () => {
    const held = report(
      forecastHeld,
      found(run(RUN_STATUS.COMPLETED, CONCLUSION.CANCELLED), [
        job(REFRESH_JOB.STATE, CONCLUSION.SUCCESS),
        job(REFRESH_JOB.DATA, CONCLUSION.TIMED_OUT),
      ]),
    );
    expect(watchEmail(held).text).toContain("Stopped where the data job timed out.");
  });

  // GitHub reports a step allowed to fail alone (continue-on-error) as passed,
  // so on 2026-12-21 the email said "No step failed" of one that had.
  it("names the steps to look at when GitHub reports every step as passed", () => {
    const github = found(run(RUN_STATUS.COMPLETED, CONCLUSION.SUCCESS), [
      ...PASSED,
      job(REFRESH_JOB.DATA, CONCLUSION.SUCCESS),
    ]);
    const { text } = watchEmail(
      report([{ part: PART.STATIONS, refreshedUtc: "2026-12-16T22:58:00Z" }], github),
    );
    expect(text).toContain(
      `- The station readings: last refreshed Dec 16, 2:58 PM. The run went on without it. To see why, look in the data job's log at "Station readings" and "Sanity checks".`,
    );
    expect(text).not.toContain("No step failed");
    expect(text).toContain("Its log says what held each part back.");
  });

  it("uses no em dashes, and no double dashes as punctuation (a command's flags are fine)", () => {
    const held = report(
      forecastHeld,
      found(run(RUN_STATUS.COMPLETED, CONCLUSION.FAILURE), [DATA_FAILED]),
    );
    for (const email of [watchEmail(held), watchEmail(report(forecastHeld))]) {
      expect(`${email.subject}${email.text}`).not.toMatch(/\u2014| -{2} /);
    }
  });
});
