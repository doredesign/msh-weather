// The site's address has one home, site.json. The refresh workflow and
// wrangler.jsonc cannot import it, so this holds them to it: when the domain
// changes (plan 08), changing site.json makes these fail and name the lines
// that must change with it.

import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";
import { parse } from "yaml";

import site from "../../site.json";
import { SITE_URL } from "./settings";

const ROOT = join(import.meta.dirname, "../..");
const WORKFLOW = join(ROOT, ".github/workflows/refresh.yml");
const WRANGLER = join(ROOT, "wrangler.jsonc");
// The workflow's env names that carry the address, and the address's parts.
const ENV = { ORIGIN: "SITE_ORIGIN", DATA: "SITE_DATA_URL", FORECAST: "SITE_FORECAST_URL" };
const USER_AGENT_ENV = "USER_AGENT";
const ROUTE_PATTERN = /"pattern":\s*"([^"]+)"/;

function workflowEnv(): Record<string, string> {
  const workflow = parse(readFileSync(WORKFLOW, "utf8")) as { env: Record<string, string> };
  return workflow.env;
}

describe("the site's address", () => {
  it("is the one site.json gives", () => {
    expect(SITE_URL).toBe(site.origin);
  });

  it("is the refresh workflow's, in every env value that names it", () => {
    const env = workflowEnv();
    expect(env[ENV.ORIGIN]).toBe(site.origin);
    expect(env[ENV.DATA]?.startsWith(`${site.origin}/`)).toBe(true);
    expect(env[ENV.FORECAST]?.startsWith(`${site.origin}/`)).toBe(true);
    expect(env[USER_AGENT_ENV]).toBe(`msh-weather (+${site.origin})`);
  });

  it("is the Worker's route in wrangler.jsonc", () => {
    const pattern = ROUTE_PATTERN.exec(readFileSync(WRANGLER, "utf8"))?.[1];
    expect(pattern).toBe(new URL(site.origin).host);
  });
});
