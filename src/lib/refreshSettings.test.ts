// The Cron Trigger's times and the refresh's job names are written once here
// and repeated in files TypeScript cannot import (wrangler.jsonc and
// .github/workflows/refresh.yml). These hold the copies to the settings.

import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";
import { parse } from "yaml";

import { PART_FILE, PART_IDS, PARTS_DIRECTORY } from "./dataParts";
import {
  PART_JOBS,
  PART_STEPS,
  REFRESH_CRON,
  REFRESH_HOURS_UTC,
  REFRESH_JOB,
  REFRESH_MINUTE_UTC,
  WATCH_AFTER_MINUTES,
  WATCH_CRON,
  WATCH_EMAIL,
  WATCH_GRACE_MS,
  WATCH_TEST,
} from "./refreshSettings";

const ROOT = join(import.meta.dirname, "../..");
const WRANGLER_CONFIG = readFileSync(join(ROOT, "wrangler.jsonc"), "utf8");
const REFRESH_WORKFLOW = parse(
  readFileSync(join(ROOT, ".github/workflows/refresh.yml"), "utf8"),
) as {
  env: { PARTS: string };
  jobs: Record<string, { name?: unknown; steps?: WorkflowStep[] }>;
};
// A step as the workflow writes it, and the two fields these tests read.
type WorkflowStep = Record<string, unknown>;
const STEP = { RUN: "run", CONTINUE_ON_ERROR: "continue-on-error" } as const;

// wrangler.jsonc's crons list. It is JSONC; the list itself is plain JSON.
function wranglerCrons(): unknown {
  const list = /"crons":\s*(\[[^\]]*\])/.exec(WRANGLER_CONFIG)?.[1];
  if (list === undefined) throw new Error("Reading wrangler.jsonc: no triggers.crons list");
  return JSON.parse(list);
}

describe("the cron times", () => {
  it("are 12:52 and 22:52 UTC for the refresh, and 30 and 60 minutes later for the watch", () => {
    expect(REFRESH_CRON).toBe("52 12,22 * * *");
    expect(WATCH_CRON).toBe("22,52 13,23 * * *");
    const [minutes = "", hours = ""] = WATCH_CRON.split(" ");
    const checks = hours
      .split(",")
      .flatMap((hour) => minutes.split(",").map((minute) => Number(hour) * 60 + Number(minute)));
    const due = REFRESH_HOURS_UTC.flatMap((hour) =>
      Object.values(WATCH_AFTER_MINUTES).map((after) => hour * 60 + REFRESH_MINUTE_UTC + after),
    );
    expect(checks).toEqual(due);
  });

  it("are wrangler.jsonc's two crons, exactly as the Worker compares them", () => {
    expect(wranglerCrons()).toEqual([REFRESH_CRON, WATCH_CRON]);
  });
});

describe("the watch's email", () => {
  it("sends only from the one address the binding in wrangler.jsonc allows", () => {
    const allowed = /"allowed_sender_addresses":\s*(\[[^\]]*\])/.exec(WRANGLER_CONFIG)?.[1];
    expect(allowed === undefined ? undefined : JSON.parse(allowed)).toEqual([
      WATCH_EMAIL.FROM_ADDRESS,
    ]);
  });

  it("keeps the destination out of wrangler.jsonc, which is public", () => {
    expect(WRANGLER_CONFIG).not.toMatch(/"(allowed_)?destination_address(es)?"/);
  });
});

describe("the watch's test address", () => {
  it("is sent to the Worker first, by a pattern in wrangler.jsonc that covers it", () => {
    const list = /"run_worker_first":\s*(\[[^\]]*\])/.exec(WRANGLER_CONFIG)?.[1];
    expect(list === undefined ? undefined : JSON.parse(list)).toContain(WATCH_TEST.ROUTE_PATTERN);
    expect(WATCH_TEST.PATH.startsWith(WATCH_TEST.ROUTE_PATTERN.replace(/\*$/, ""))).toBe(true);
  });
});

describe("the refresh's jobs", () => {
  it.each(Object.values(REFRESH_JOB))(
    "%s is a job in refresh.yml with no name of its own, so GitHub's API names it by its id",
    (id) => {
      const job = REFRESH_WORKFLOW.jobs[id];
      expect(job).toBeDefined();
      expect(job?.name).toBeUndefined();
    },
  );

  it("cover every part, and every part has a grace", () => {
    expect(Object.keys(PART_JOBS).toSorted()).toEqual(PART_IDS.toSorted());
    expect(Object.keys(WATCH_GRACE_MS).toSorted()).toEqual(PART_IDS.toSorted());
  });
});

describe("the parts the refresh uploads", () => {
  // The workflow's PARTS list is what publish uploads from out/parts/. A part
  // the Worker serves and the list leaves out would never reach the bucket.
  it("are every part the Worker serves under parts/, and no other", () => {
    const uploaded = REFRESH_WORKFLOW.env.PARTS.split(" ").map(
      (part) => `${PARTS_DIRECTORY}${part}.json`,
    );
    const served = PART_IDS.map((part) => PART_FILE[part]).filter((file) =>
      file.startsWith(PARTS_DIRECTORY),
    );
    expect(uploaded.toSorted()).toEqual(served.toSorted());
  });

  // Plan 14: a failed NRCS fetch must never stop the refresh, and msh-check
  // must see the stations part before the data job hands the parts on.
  it("include the station readings, fetched by a step that may fail alone", () => {
    const steps = REFRESH_WORKFLOW.jobs[REFRESH_JOB.DATA]?.steps ?? [];
    const runs = steps.map((step) => {
      const run = step[STEP.RUN];
      return typeof run === "string" ? run : "";
    });
    const stations = runs.findIndex((run) => run.includes("msh-stations out"));
    expect(steps[stations]?.[STEP.CONTINUE_ON_ERROR]).toBe(true);
    expect(stations).toBeGreaterThan(runs.findIndex((run) => run.includes("msh-update")));
    expect(stations).toBeLessThan(runs.findIndex((run) => run.includes("msh-check out")));
  });

  // ADR-0036: a step left out would wait out NRCS's timeouts all over again,
  // and the watch's first check would find the refresh still running.
  it.each(["msh-forecast", "msh-update", "msh-stations"])(
    "%s shares the one file that marks NRCS down",
    (command) => {
      const steps = REFRESH_WORKFLOW.jobs[REFRESH_JOB.DATA]?.steps ?? [];
      const run = steps
        .map((step) => step[STEP.RUN])
        .find((text) => String(text).includes(command));
      expect(run).toContain('--nrcs-down "$NRCS_DOWN_FILE"');
    },
  );
});

describe("the steps the watch's email names", () => {
  it.each(PART_IDS)("are the workflow's own, in the %s part's job", (part) => {
    const { job, steps } = PART_STEPS[part];
    const names = (REFRESH_WORKFLOW.jobs[job]?.steps ?? []).map((step) => step["name"]);
    expect(names).toEqual(expect.arrayContaining([...steps]));
    expect(PART_JOBS[part]).toContain(job);
  });
});
