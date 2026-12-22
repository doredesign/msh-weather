// Fakes for the refresh watch's tests (refreshWatchRun.test.ts and
// refreshWatchTest.test.ts): a bucket of parts, GitHub's two answers, and a
// Worker env whose email binding records what it was asked to send.

import { PART, PART_FILE, PART_IDS, type PartId } from "../dataParts";
import type { DataBucket, DataObject } from "../dataRoute";
import type { EmailBinding } from "../refreshWatchRun";
import type { WatchTestEnv } from "../refreshWatchTest";
import { SATELLITE_FIELD } from "../settings";

// The watch's two checks, 30 and 60 minutes after the morning refresh of 2026-12-17 (due 12:52 UTC).
export const FIRST_CHECK_TIME = new Date("2026-12-17T13:22:00Z");
export const WATCH_TIME = new Date("2026-12-17T13:52:00Z");
export const THIS_RUN = "2026-12-17T13:09:00Z";
export const LAST_RUN = "2026-12-16T22:58:00Z";
export const RUN_URL = "https://github.com/doredesign/msh-weather/actions/runs/42";
export const DESTINATION = "someone@example.com";
export const TOKEN = "not-a-real-token";
export const GITHUB_HOST = "api.github.com";
export const RUNS_PATH = "/runs?";
export const JOBS_PATH = "/jobs";
export const DISPATCHES_PATH = "/dispatches";
export const MESSAGE_ID = "test-message";

export type Sent = Parameters<EmailBinding["send"]>[0];

export function stored(text: string): DataObject {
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
export function bucket(changes: Partial<Record<PartId, string | null>> = {}): DataBucket {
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

// GitHub, answering the two reads the watch makes and its request to start a
// refresh, and recording each URL.
export function github(
  answers: { runs?: unknown; jobs?: unknown; status?: number; startStatus?: number } = {},
) {
  const asked: string[] = [];
  const send = (request: Request): Promise<Response> => {
    asked.push(request.url);
    if (request.url.includes(DISPATCHES_PATH)) {
      return Promise.resolve(new Response("{}", { status: answers.startStatus ?? 200 }));
    }
    const status = answers.status ?? 200;
    const body = request.url.includes(JOBS_PATH) ? (answers.jobs ?? JOBS) : (answers.runs ?? RUNS);
    return Promise.resolve(new Response(JSON.stringify(body), { status }));
  };
  return { asked, send };
}

// The Worker's env. "" stands for a secret that is not set; sendError makes
// the binding throw, as Cloudflare's does with its E_* codes.
export function env(
  data: DataBucket,
  { to = DESTINATION, token = TOKEN, testKey = "", sendError = "" } = {},
) {
  const sent: Sent[] = [];
  const watchEnv: WatchTestEnv = {
    DATA: data,
    WATCH_EMAIL: {
      send: (message) => {
        if (sendError !== "") return Promise.reject(new Error(sendError));
        sent.push(message);
        return Promise.resolve({ messageId: MESSAGE_ID });
      },
    },
    WATCH_EMAIL_TO: to,
    GITHUB_DISPATCH_TOKEN: token,
    WATCH_TEST_TOKEN: testKey,
  };
  return { sent, watchEnv };
}
