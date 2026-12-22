import { describe, expect, it } from "vitest";

import { PART, PART_FILE } from "./dataParts";
import type { DataBucket } from "./dataRoute";
import {
  REFRESH_CRON,
  TOKEN_SECRET_NAME,
  WATCH_CRON,
  WATCH_EMAIL,
  WATCH_EMAIL_TO_SECRET_NAME,
} from "./refreshSettings";
import { runCronTrigger, watchRefresh } from "./refreshWatchRun";
import {
  bucket,
  DESTINATION,
  DISPATCHES_PATH,
  env,
  FIRST_CHECK_TIME,
  github,
  GITHUB_HOST,
  JOBS_PATH,
  LAST_RUN,
  RUN_URL,
  RUNS_PATH,
  stored,
  WATCH_TIME,
} from "./testing/refreshWatchFakes";

describe("the refresh watch", () => {
  it("sends nothing, and never asks GitHub, when every part is from this refresh", async () => {
    const { sent, watchEnv } = env(bucket());
    const { asked, send } = github();
    expect(await watchRefresh(watchEnv, send, WATCH_TIME)).toBeNull();
    expect(sent).toEqual([]);
    expect(asked).toEqual([]);
  });

  it("emails Peter which part was held and the step that stopped it, with the run", async () => {
    const { sent, watchEnv } = env(bucket({ [PART.FORECAST]: LAST_RUN }));
    const { asked, send } = github();
    const subject = await watchRefresh(watchEnv, send, WATCH_TIME);
    expect(asked).toHaveLength(2);
    expect(asked.every((url) => new URL(url).host === GITHUB_HOST)).toBe(true);
    expect(asked[0]).toContain(RUNS_PATH);
    expect(asked[1]).toContain(`/runs/42${JOBS_PATH}`);
    expect(sent).toHaveLength(1);
    const [email] = sent;
    expect(email?.subject).toBe(subject);
    expect(email?.subject).toContain("held back the forecast");
    expect(email?.to).toBe(DESTINATION);
    expect(email?.from).toEqual({ name: WATCH_EMAIL.FROM_NAME, email: WATCH_EMAIL.FROM_ADDRESS });
    expect(email?.text).toContain('the data job\'s step "Sanity checks" failed');
    expect(email?.text).toContain(RUN_URL);
  });

  it("says the refresh never started when GitHub has no run since it was due", async () => {
    const { sent, watchEnv } = env(bucket({ [PART.ESTIMATE]: LAST_RUN }));
    const { send } = github({ runs: { total_count: 0, workflow_runs: [] } });
    await watchRefresh(watchEnv, send, WATCH_TIME);
    expect(sent[0]?.subject).toContain("never started");
  });

  it("still emails when GitHub turns the token away, saying it could not check", async () => {
    const { sent, watchEnv } = env(bucket({ [PART.NOTES]: null }));
    const { send } = github({ status: 401, runs: { message: "Bad credentials" } });
    await watchRefresh(watchEnv, send, WATCH_TIME);
    expect(sent[0]?.subject).toContain("could not be checked");
    expect(sent[0]?.text).toContain("401");
  });

  it("waits out the satellite view's grace: a cloudy day is no news", async () => {
    const { sent, watchEnv } = env(bucket({ [PART.SATELLITE]: "2026-12-15T13:00:00Z" }));
    const { asked, send } = github();
    expect(await watchRefresh(watchEnv, send, WATCH_TIME)).toBeNull();
    expect([sent, asked]).toEqual([[], []]);
  });

  it.each([
    [WATCH_EMAIL_TO_SECRET_NAME, { to: "" }],
    [TOKEN_SECRET_NAME, { token: "" }],
  ])("throws before sending when the secret %s is missing", async (name, secrets) => {
    const { sent, watchEnv } = env(bucket({ [PART.FORECAST]: LAST_RUN }), secrets);
    await expect(watchRefresh(watchEnv, github().send, WATCH_TIME)).rejects.toThrow(name);
    expect(sent).toEqual([]);
  });

  it("fails loudly, naming the part, when a part has no time", async () => {
    const every = bucket();
    const files: DataBucket = {
      get: async (key) => (key === PART_FILE[PART.NOTES] ? stored("{}") : await every.get(key)),
    };
    const { watchEnv } = env(files);
    await expect(watchRefresh(watchEnv, github().send, WATCH_TIME)).rejects.toThrow("notes part");
  });
});

const STILL_RUNNING = {
  total_count: 1,
  workflow_runs: [
    {
      id: 43,
      status: "in_progress",
      conclusion: null,
      created_at: "2026-12-17T13:22:03Z",
      html_url: RUN_URL,
    },
  ],
};
const started = (asked: readonly string[]): number =>
  asked.filter((url) => url.includes(DISPATCHES_PATH)).length;

// Peter, 2026-12-22: NRCS timed out for the morning refresh's machine and
// answered from elsewhere, and the page kept the night before's depths all day.
describe("starting the refresh again", () => {
  it.each([PART.ESTIMATE, PART.STATIONS])(
    "the first check does, with no email, when the %s part is missing",
    async (part) => {
      const { sent, watchEnv } = env(bucket({ [part]: LAST_RUN }));
      const { asked, send } = github();
      expect(await watchRefresh(watchEnv, send, FIRST_CHECK_TIME)).toBeNull();
      expect(started(asked)).toBe(1);
      expect(sent).toEqual([]);
    },
  );

  it("the last check does once more, and the email says so", async () => {
    const { sent, watchEnv } = env(bucket({ [PART.ESTIMATE]: LAST_RUN }));
    const { asked, send } = github();
    await watchRefresh(watchEnv, send, WATCH_TIME);
    expect(started(asked)).toBe(1);
    expect(sent).toHaveLength(1);
    expect(sent[0]?.text).toContain("has just started one more refresh");
  });

  it.each([FIRST_CHECK_TIME, WATCH_TIME])(
    "neither check does when only the Bivouac status is missing (%s)",
    async (time) => {
      const { watchEnv } = env(bucket({ [PART.BIVOUAC]: LAST_RUN }));
      const { asked, send } = github();
      await watchRefresh(watchEnv, send, time);
      expect(started(asked)).toBe(0);
    },
  );

  it.each([FIRST_CHECK_TIME, WATCH_TIME])(
    "neither check does while a refresh is still running (%s)",
    async (time) => {
      const { watchEnv } = env(bucket({ [PART.ESTIMATE]: LAST_RUN }));
      const { asked, send } = github({ runs: STILL_RUNNING });
      await watchRefresh(watchEnv, send, time);
      expect(started(asked)).toBe(0);
    },
  );

  it("the first check does when the refresh never started", async () => {
    const { watchEnv } = env(bucket({ [PART.ESTIMATE]: LAST_RUN }));
    const { asked, send } = github({ runs: { total_count: 0, workflow_runs: [] } });
    await watchRefresh(watchEnv, send, FIRST_CHECK_TIME);
    expect(started(asked)).toBe(1);
  });

  it("the first check does nothing when every part is fresh, or GitHub will not answer", async () => {
    const fresh = github();
    await watchRefresh(env(bucket()).watchEnv, fresh.send, FIRST_CHECK_TIME);
    expect(fresh.asked).toEqual([]);
    const refused = github({ status: 401, runs: { message: "Bad credentials" } });
    const { sent, watchEnv } = env(bucket({ [PART.ESTIMATE]: LAST_RUN }));
    await watchRefresh(watchEnv, refused.send, FIRST_CHECK_TIME);
    expect(started(refused.asked)).toBe(0);
    expect(sent).toEqual([]);
  });

  it("the last check still emails when GitHub will not start one, with its answer", async () => {
    const { sent, watchEnv } = env(bucket({ [PART.STATIONS]: LAST_RUN }));
    await watchRefresh(watchEnv, github({ startStatus: 403 }).send, WATCH_TIME);
    expect(sent[0]?.text).toContain("tried to start the refresh again and could not");
    expect(sent[0]?.text).toContain("403");
  });
});

describe("the Cron Triggers", () => {
  it("start the refresh on the refresh's cron", async () => {
    const { watchEnv } = env(bucket());
    const asked: string[] = [];
    const send = (request: Request): Promise<Response> => {
      asked.push(request.url);
      return Promise.resolve(new Response(null, { status: 200 }));
    };
    await runCronTrigger({ cron: REFRESH_CRON, scheduledTime: 0 }, watchEnv, send);
    expect(asked).toHaveLength(1);
    expect(asked[0]).toContain("/dispatches");
  });

  it("run the watch on the watch's cron, for the refresh due an hour before", async () => {
    const { sent, watchEnv } = env(bucket({ [PART.FORECAST]: LAST_RUN }));
    await runCronTrigger(
      { cron: WATCH_CRON, scheduledTime: WATCH_TIME.getTime() },
      watchEnv,
      github().send,
    );
    expect(sent).toHaveLength(1);
  });

  it("refuse a cron they have no job for", async () => {
    const { watchEnv } = env(bucket());
    await expect(
      runCronTrigger({ cron: "0 0 * * *", scheduledTime: 0 }, watchEnv, github().send),
    ).rejects.toThrow('no job for the cron "0 0 * * *"');
  });
});
