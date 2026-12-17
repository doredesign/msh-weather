import { describe, expect, it } from "vitest";

import { PART, PART_FILE, PART_IDS, type PartId } from "./dataParts";
import type { DataBucket, DataObject } from "./dataRoute";
import {
  REFRESH_CRON,
  TOKEN_SECRET_NAME,
  WATCH_CRON,
  WATCH_EMAIL,
  WATCH_EMAIL_TO_SECRET_NAME,
} from "./refreshSettings";
import { type EmailBinding, runCronTrigger, type WatchEnv, watchRefresh } from "./refreshWatchRun";
import { SATELLITE_FIELD } from "./settings";

// The watch an hour after the morning refresh of 2026-12-17 (due 12:52 UTC).
const WATCH_TIME = new Date("2026-12-17T13:52:00Z");
const THIS_RUN = "2026-12-17T13:09:00Z";
const LAST_RUN = "2026-12-16T22:58:00Z";
const RUN_URL = "https://github.com/doredesign/msh-weather/actions/runs/42";
const DESTINATION = "someone@example.com";
const TOKEN = "not-a-real-token";
const GITHUB_HOST = "api.github.com";
const RUNS_PATH = "/runs?";
const JOBS_PATH = "/jobs";

type Sent = Parameters<EmailBinding["send"]>[0];

function stored(text: string): DataObject {
  return {
    body: new Response(text).body ?? new ReadableStream(),
    httpEtag: '"x"',
    writeHttpMetadata: () => undefined,
  };
}

function partFile(part: PartId, time: string): string {
  const field = part === PART.SATELLITE ? SATELLITE_FIELD.MADE_UTC : "refreshed_utc";
  return JSON.stringify({ [field]: time });
}

// A bucket holding every part at this run's time, with the given changes;
// null leaves a part out.
function bucket(changes: Partial<Record<PartId, string | null>> = {}): DataBucket {
  const files = new Map<string, string>();
  for (const part of PART_IDS) {
    const time = part in changes ? changes[part] : THIS_RUN;
    if (time !== null && time !== undefined) files.set(PART_FILE[part], partFile(part, time));
  }
  return {
    get: (key) => {
      const text = files.get(key);
      return Promise.resolve(text === undefined ? null : stored(text));
    },
  };
}

const RUNS = {
  total_count: 1,
  workflow_runs: [
    {
      id: 42,
      status: "completed",
      conclusion: "failure",
      created_at: "2026-12-17T12:52:04Z",
      html_url: RUN_URL,
    },
  ],
};
const JOBS = {
  total_count: 1,
  jobs: [
    {
      id: 7,
      name: "data",
      status: "completed",
      conclusion: "failure",
      steps: [{ name: "Sanity checks", status: "completed", conclusion: "failure", number: 9 }],
    },
  ],
};

// GitHub, answering the two reads the watch makes, and recording each URL.
function github(answers: { runs?: unknown; jobs?: unknown; status?: number } = {}) {
  const asked: string[] = [];
  const send = (request: Request): Promise<Response> => {
    asked.push(request.url);
    const status = answers.status ?? 200;
    const body = request.url.includes(JOBS_PATH) ? (answers.jobs ?? JOBS) : (answers.runs ?? RUNS);
    return Promise.resolve(new Response(JSON.stringify(body), { status }));
  };
  return { asked, send };
}

function env(data: DataBucket, { to = DESTINATION, token = TOKEN } = {}) {
  const sent: Sent[] = [];
  const watchEnv: WatchEnv = {
    DATA: data,
    WATCH_EMAIL: {
      send: (message) => {
        sent.push(message);
        return Promise.resolve({ messageId: "test" });
      },
    },
    WATCH_EMAIL_TO: to,
    GITHUB_DISPATCH_TOKEN: token,
  };
  return { sent, watchEnv };
}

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
