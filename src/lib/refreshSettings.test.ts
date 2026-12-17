// The Cron Trigger's times and the refresh's job names are written once here
// and repeated in files TypeScript cannot import (wrangler.jsonc and
// .github/workflows/refresh.yml). These hold the copies to the settings.

import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";
import { parse } from "yaml";

import { PART_IDS } from "./dataParts";
import {
  PART_JOBS,
  REFRESH_CRON,
  REFRESH_JOB,
  WATCH_CRON,
  WATCH_EMAIL,
  WATCH_GRACE_MS,
  WATCH_TEST,
} from "./refreshSettings";

const ROOT = join(import.meta.dirname, "../..");
const WRANGLER_CONFIG = readFileSync(join(ROOT, "wrangler.jsonc"), "utf8");
const REFRESH_WORKFLOW = parse(
  readFileSync(join(ROOT, ".github/workflows/refresh.yml"), "utf8"),
) as { jobs: Record<string, { name?: unknown }> };

// wrangler.jsonc's crons list. It is JSONC; the list itself is plain JSON.
function wranglerCrons(): unknown {
  const list = /"crons":\s*(\[[^\]]*\])/.exec(WRANGLER_CONFIG)?.[1];
  if (list === undefined) throw new Error("Reading wrangler.jsonc: no triggers.crons list");
  return JSON.parse(list);
}

describe("the cron times", () => {
  it("are 12:52 and 22:52 UTC for the refresh, and an hour later for the watch", () => {
    expect(REFRESH_CRON).toBe("52 12,22 * * *");
    expect(WATCH_CRON).toBe("52 13,23 * * *");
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
