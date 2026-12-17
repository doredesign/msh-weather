import { describe, expect, it } from "vitest";

import { PART, PART_IDS, PART_NAME } from "./dataParts";
import { WATCH_EMAIL, WATCH_EMAIL_TO_SECRET_NAME, WATCH_TEST } from "./refreshSettings";
import { capitalized } from "./refreshWatch";
import { answerWatchTest, type WatchTestEnv } from "./refreshWatchTest";
import {
  bucket,
  DESTINATION,
  env,
  github,
  LAST_RUN,
  MESSAGE_ID,
  RUN_URL,
} from "./testing/refreshWatchFakes";

const SITE = "https://msh-weather.nodecreek.com";
const KEY = "a-one-time-key";
const NOW = new Date("2026-12-17T20:30:00Z");

function testRequest({
  path = WATCH_TEST.PATH,
  method = "POST",
  authorization = `Bearer ${KEY}`,
}: { path?: string; method?: string; authorization?: string | null } = {}): Request {
  const headers = new Headers();
  if (authorization !== null) headers.set("Authorization", authorization);
  return new Request(`${SITE}${path}`, { method, headers });
}

async function ask(request: Request, watchEnv: WatchTestEnv, answers = github()) {
  const response = await answerWatchTest(request, watchEnv, answers.send, NOW);
  return { response, asked: answers.asked };
}

describe("the watch's test address", () => {
  it.each([
    ["while the key's secret is unset", testRequest(), ""],
    ["to a wrong key", testRequest({ authorization: "Bearer not-the-key" }), KEY],
    ["to a request with no key", testRequest({ authorization: null }), KEY],
    ["to the key sent another way", testRequest({ authorization: KEY }), KEY],
    ["to a GET", testRequest({ method: "GET" }), KEY],
    ["at any other path", testRequest({ path: "/refresh-watch/other" }), KEY],
  ])("is the site's ordinary 404 %s, and sends nothing", async (_, request, testKey) => {
    const { sent, watchEnv } = env(bucket(), { testKey });
    const { response, asked } = await ask(request, watchEnv);
    expect(response).toBeNull();
    expect([sent, asked]).toEqual([[], []]);
  });

  it("emails Peter every part's time and GitHub's answer, even with nothing wrong", async () => {
    const { sent, watchEnv } = env(bucket(), { testKey: KEY });
    const { response } = await ask(testRequest(), watchEnv);
    expect(response?.status).toBe(200);
    expect(sent).toEqual([
      expect.objectContaining({
        to: DESTINATION,
        from: { name: WATCH_EMAIL.FROM_NAME, email: WATCH_EMAIL.FROM_ADDRESS },
        subject: expect.stringMatching(new RegExp(`^${WATCH_TEST.SUBJECT_LEAD}: `)),
      }),
    ]);
    const text = sent[0]?.text ?? "";
    for (const part of PART_IDS) expect(text).toContain(capitalized(PART_NAME[part]));
    expect(text).toContain(RUN_URL);
    expect(text).toContain("sends nothing");
    expect(await response?.json()).toEqual({ subject: sent[0]?.subject, messageId: MESSAGE_ID });
  });

  it("says what the watch itself would send when a part was held", async () => {
    const { sent, watchEnv } = env(bucket({ [PART.FORECAST]: LAST_RUN }), { testKey: KEY });
    await ask(testRequest(), watchEnv);
    expect(sent[0]?.text).toContain("held back the forecast");
  });

  it("shows GitHub turning the token away", async () => {
    const { sent, watchEnv } = env(bucket(), { testKey: KEY });
    await ask(
      testRequest(),
      watchEnv,
      github({ status: 401, runs: { message: "Bad credentials" } }),
    );
    expect(sent[0]?.text).toContain("GitHub would not answer");
    expect(sent[0]?.text).toContain("401");
  });

  it.each([
    [
      "Cloudflare refuses the send",
      { sendError: "E_EMAIL_SENDING_NOT_READY" },
      "E_EMAIL_SENDING_NOT_READY",
    ],
    ["the address secret is unset", { to: "" }, WATCH_EMAIL_TO_SECRET_NAME],
  ])("answers 500 with the reason when %s", async (_, problem, reason) => {
    const { sent, watchEnv } = env(bucket(), { testKey: KEY, ...problem });
    const { response } = await ask(testRequest(), watchEnv);
    expect(response?.status).toBe(500);
    expect(await response?.text()).toContain(reason);
    expect(sent).toEqual([]);
  });
});
