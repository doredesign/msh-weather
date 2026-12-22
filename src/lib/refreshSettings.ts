// The settings of the Worker's Cron Triggers: which workflow it asks GitHub
// to start, on which branch, and how it names itself (plan 06, ADR-0016); and
// the watch that starts a refresh again when the snow data is missing
// (ADR-0036) and emails Peter when a part stays held back (plan 11).
// Apart from settings.ts, which is at its length limit. The times are below,
// and wrangler.jsonc ("triggers") repeats them as cron strings, in UTC.

import { PART, type PartId } from "./dataParts";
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

// ---------------------------------------------------------------------------
// When the refresh starts, and the watch's two checks after it: the first may
// start it again, the last may do so once more and emails Peter when a part
// was held back (plan 11, decision 8; ADR-0036). wrangler.jsonc ("triggers")
// repeats the two cron strings below exactly, since the Worker tells them
// apart by the string it is handed (controller.cron). UTC.
// ---------------------------------------------------------------------------
export const REFRESH_MINUTE_UTC = 52;
export const REFRESH_HOURS_UTC: readonly number[] = [12, 22];
// A refresh takes about 20 minutes, a few more with NRCS down, so each check
// finds the run before it finished. Both checks fall in the hour after the
// refresh's, which lets one cron expression hold them (a test checks this).
export const WATCH_AFTER_MINUTES = { FIRST: 30, LAST: 60 } as const;
const MINUTES_PER_HOUR = 60;
const WATCH_MINUTES_UTC = Object.values(WATCH_AFTER_MINUTES).map(
  (after) => (REFRESH_MINUTE_UTC + after) % MINUTES_PER_HOUR,
);
const EVERY_DAY = "* * *";
export const REFRESH_CRON = `${String(REFRESH_MINUTE_UTC)} ${REFRESH_HOURS_UTC.join(",")} ${EVERY_DAY}`;
export const WATCH_CRON = `${WATCH_MINUTES_UTC.join(",")} ${REFRESH_HOURS_UTC.map((hour) => hour + 1).join(",")} ${EVERY_DAY}`;

// The parts worth starting the refresh again for: they come from NRCS, which
// has failed for one of GitHub's machines and answered the next (R-0001).
export const RETRY_PARTS: ReadonlySet<PartId> = new Set([PART.ESTIMATE, PART.STATIONS]);

// GitHub's "List workflow runs for a workflow" and "List jobs for a workflow
// run". Read with the dispatch token: Actions read covers both, and the token
// has Actions read and write. Runs come newest first; at two a day, ten
// reach well past the refresh the watch asks about.
const RUNS_ROOT = `${GITHUB_API_URL}/repos/${GITHUB_REPOSITORY}/actions`;
export const WORKFLOW_RUNS_URL = `${RUNS_ROOT}/workflows/${REFRESH_WORKFLOW_FILE}/runs`;
export const WORKFLOW_RUNS_PAGE_SIZE = 10;
export function runJobsUrl(runId: number): string {
  return `${RUNS_ROOT}/runs/${String(runId)}/jobs`;
}

// The jobs of .github/workflows/refresh.yml, by their ids, which GitHub's API
// gives as each job's name while a job sets no name of its own.
export const REFRESH_JOB = {
  STATE: "state",
  NOTES: "notes",
  DATA: "data",
  SATELLITE: "satellite",
  SHARE: "share",
  PUBLISH: "publish",
} as const;
export type RefreshJob = (typeof REFRESH_JOB)[keyof typeof REFRESH_JOB];

// The jobs each part passes through on its way to the bucket: a step that
// fails in any of them can hold the part back. The data job takes the notes
// job's work, and every part waits on the state job and lands in publish.
const ALWAYS = [REFRESH_JOB.STATE, REFRESH_JOB.PUBLISH] as const;
export const PART_JOBS: Readonly<Record<PartId, readonly RefreshJob[]>> = {
  [PART.ESTIMATE]: [...ALWAYS, REFRESH_JOB.DATA],
  [PART.FORECAST]: [...ALWAYS, REFRESH_JOB.DATA],
  [PART.NOTES]: [...ALWAYS, REFRESH_JOB.NOTES, REFRESH_JOB.DATA],
  [PART.BIVOUAC]: [...ALWAYS, REFRESH_JOB.DATA],
  [PART.SATELLITE]: [...ALWAYS, REFRESH_JOB.SATELLITE],
  [PART.STATIONS]: [...ALWAYS, REFRESH_JOB.DATA],
};

// Where each part is made or held back: the job, and its steps by the names the
// workflow gives them (refreshSettings.test.ts holds the two together). Most of
// these steps may fail without stopping the run (continue-on-error), and
// GitHub then reports them as passed, so the email names them instead.
const SANITY_CHECKS = "Sanity checks";
const FORECAST_STEP = "Forecast (one retry, then keep the live forecast)";
export interface MakingSteps {
  readonly job: RefreshJob;
  readonly steps: readonly string[];
}
export const PART_STEPS: Readonly<Record<PartId, MakingSteps>> = {
  [PART.ESTIMATE]: { job: REFRESH_JOB.DATA, steps: ["Sno-park estimate", SANITY_CHECKS] },
  [PART.FORECAST]: { job: REFRESH_JOB.DATA, steps: [FORECAST_STEP, SANITY_CHECKS] },
  [PART.NOTES]: { job: REFRESH_JOB.NOTES, steps: ["Summarize changed sources"] },
  [PART.BIVOUAC]: { job: REFRESH_JOB.DATA, steps: [FORECAST_STEP, SANITY_CHECKS] },
  [PART.SATELLITE]: { job: REFRESH_JOB.SATELLITE, steps: ["Render the satellite view"] },
  [PART.STATIONS]: { job: REFRESH_JOB.DATA, steps: ["Station readings", SANITY_CHECKS] },
};

// How much older than the refresh's start a part may be before the watch
// emails about it. Nothing for the parts every refresh should produce. The
// satellite view keeps its last image whenever the passes are too cloudy,
// which in a wet spell is most refreshes for a week or more, so it alerts
// only once its view is this old (the page says so after a day and a half).
const MS_PER_DAY = 86_400_000;
const SATELLITE_WATCH_GRACE_DAYS = 7;
export const WATCH_GRACE_MS: Readonly<Record<PartId, number>> = {
  [PART.ESTIMATE]: 0,
  [PART.FORECAST]: 0,
  [PART.NOTES]: 0,
  [PART.BIVOUAC]: 0,
  [PART.SATELLITE]: SATELLITE_WATCH_GRACE_DAYS * MS_PER_DAY,
  [PART.STATIONS]: 0,
};

// The email. It goes out through the Worker's send_email binding, from an
// address on the sending domain Peter onboards (docs/One-time-setup.md), to
// the address in the Worker secret below, which never enters the repo.
export const WATCH_EMAIL = {
  FROM_NAME: "Mt. St. Helens snow page",
  FROM_ADDRESS: "refresh@msh-weather.nodecreek.com",
  SUBJECT_LEAD: "Snow page",
} as const;
export const WATCH_EMAIL_TO_SECRET_NAME = "WATCH_EMAIL_TO";

// The watch's test (docs/One-time-setup.md, section 8): a POST to PATH that
// carries the key held in the Worker secret below runs the watch now and
// always emails what it finds, so Peter can check the email setup on the
// deployed Worker. With the secret unset, as it is between tests
// (scripts/test-watch-email.sh deletes it), the path is the site's ordinary
// 404. wrangler.jsonc sends ROUTE_PATTERN to the Worker first
// (run_worker_first), as it does /data/*.
export const WATCH_TEST = {
  PATH: "/refresh-watch/test",
  ROUTE_PATTERN: "/refresh-watch/*",
  SUBJECT_LEAD: "Test",
} as const;
export const WATCH_TEST_KEY_SECRET_NAME = "WATCH_TEST_TOKEN";
