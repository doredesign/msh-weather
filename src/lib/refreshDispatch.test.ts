import { describe, expect, it } from "vitest";

import { refreshDispatchRequest, startRefresh } from "./refreshDispatch";
import { DISPATCH_URL, GITHUB_API_VERSION, REFRESH_REF } from "./refreshSettings";
import { SITE_URL } from "./settings";

const TOKEN = "github_pat_test";
const RUN_URL = "https://github.com/doredesign/msh-weather/actions/runs/1";

// A fetch that answers with the given status and body, and keeps each request.
function fakeFetch(status: number, body: string | null) {
  const sent: Request[] = [];
  const fetcher = (request: Request) => {
    sent.push(request);
    return Promise.resolve(new Response(body, { status }));
  };
  return { fetcher, sent };
}

const startedRun = JSON.stringify({ workflow_run_id: 1, run_url: RUN_URL, html_url: RUN_URL });

describe("the request that starts a refresh", () => {
  it("posts to the refresh workflow's dispatch endpoint on main", async () => {
    const request = refreshDispatchRequest(TOKEN);
    expect(request.method).toBe("POST");
    expect(request.url).toBe(
      "https://api.github.com/repos/doredesign/msh-weather/actions/workflows/refresh.yml/dispatches",
    );
    expect(request.url).toBe(DISPATCH_URL);
    expect(await request.json()).toEqual({ ref: REFRESH_REF });
  });

  it("carries the token, GitHub's JSON type, a pinned API version and the site's User-Agent", () => {
    const { headers } = refreshDispatchRequest(TOKEN);
    expect(headers.get("Authorization")).toBe(`Bearer ${TOKEN}`);
    expect(headers.get("Accept")).toBe("application/vnd.github+json");
    expect(headers.get("X-GitHub-Api-Version")).toBe(GITHUB_API_VERSION);
    expect(headers.get("User-Agent")).toBe(`msh-weather (+${SITE_URL})`);
  });
});

describe("starting a refresh", () => {
  it("sends the request once, and GitHub's 200 means the run started", async () => {
    const { fetcher, sent } = fakeFetch(200, startedRun);
    await expect(startRefresh(TOKEN, fetcher)).resolves.toBeUndefined();
    expect(sent).toHaveLength(1);
  });

  it("throws on the 204 of GitHub's older API version, so a version change can't pass unseen", async () => {
    const { fetcher } = fakeFetch(204, null);
    await expect(startRefresh(TOKEN, fetcher)).rejects.toThrow("GitHub answered 204");
  });

  it("throws on any other answer, naming the status and GitHub's message, never the token", async () => {
    const { fetcher } = fakeFetch(403, '{"message":"Resource not accessible"}');
    const failure = startRefresh(TOKEN, fetcher);
    await expect(failure).rejects.toThrow(
      `Starting the refresh at ${DISPATCH_URL}: GitHub answered 403: {"message":"Resource not accessible"}`,
    );
    await expect(failure).rejects.not.toThrow(TOKEN);
  });

  it.each([undefined, ""])(
    "throws before sending anything when the secret is %j",
    async (missing) => {
      const { fetcher, sent } = fakeFetch(200, startedRun);
      await expect(startRefresh(missing, fetcher)).rejects.toThrow(
        "the secret GITHUB_DISPATCH_TOKEN is not set",
      );
      expect(sent).toEqual([]);
    },
  );
});
