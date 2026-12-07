// GitHub refuses a workflow file it cannot parse, and then refuses to start
// it at all: the Worker's cron dispatch is turned away and no refresh runs.
// A duplicated key in one step did exactly that on 2026-12-05 (plan 08, B2).
// This reads every workflow the way GitHub's parser does, duplicate keys
// included, so a broken file fails here before it is pushed.

import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";
import { parseDocument } from "yaml";

import { MOUNTAIN_IDS } from "./groundSettings";
import { DATA_DIRECTORY } from "./settings";

const WORKFLOWS_DIR = join(import.meta.dirname, "../../.github/workflows");
const WORKFLOW_EXTENSION = ".yml";
const ROOT = join(import.meta.dirname, "../..");
const REFRESH_WORKFLOW = "refresh.yml";
const MOUNTAIN_WORKFLOW = "refresh-mountain.yml";
const MOUNTAIN_ID_ENV = "MOUNTAIN_ID";
const MOUNTAIN_INPUT = "${{ inputs.mountain }}";
const LIVE_MOUNTAINS_ENV = "LIVE_MOUNTAINS_FILE";
const LIVE_MOUNTAINS_FILE = "mountains/live.json";
// The shell words the workflow writes each key with.
const PUBLISH_KEY = `"s3://$R2_BUCKET/${DATA_DIRECTORY}$MOUNTAIN_ID/$1"`;
const STATE_KEY = `"s3://$R2_BUCKET/state/$MOUNTAIN_ID/$name"`;

const workflowNames = readdirSync(WORKFLOWS_DIR).filter((name) =>
  name.endsWith(WORKFLOW_EXTENSION),
);

describe("workflow files", () => {
  it("finds the refresh workflow and the one it runs for each mountain", () => {
    expect(workflowNames).toContain(REFRESH_WORKFLOW);
    expect(workflowNames).toContain(MOUNTAIN_WORKFLOW);
  });

  it.each(workflowNames)("%s parses with no errors and no duplicate keys", (name) => {
    const document = parseDocument(readFileSync(join(WORKFLOWS_DIR, name), "utf8"), {
      uniqueKeys: true,
    });
    expect(document.errors.map((error) => error.message)).toEqual([]);
  });
});

// Plan 08, B3 and stage D: refresh.yml runs refresh-mountain.yml once for each
// mountain in mountains/live.json, which publishes that mountain's files where
// the Worker serves them, data/<id>/<file>, and keeps its state at state/<id>/.
describe("the refresh's mountains and keys", () => {
  const dispatcher = parseDocument(
    readFileSync(join(WORKFLOWS_DIR, REFRESH_WORKFLOW), "utf8"),
  ).toJS() as { env: Record<string, string> };
  const oneMountain = readFileSync(join(WORKFLOWS_DIR, MOUNTAIN_WORKFLOW), "utf8");
  const oneMountainEnv = (parseDocument(oneMountain).toJS() as { env: Record<string, string> }).env;

  it("are the live mountains the Worker serves", () => {
    expect(dispatcher.env[LIVE_MOUNTAINS_ENV]).toBe(LIVE_MOUNTAINS_FILE);
    const live = JSON.parse(readFileSync(join(ROOT, LIVE_MOUNTAINS_FILE), "utf8")) as unknown;
    expect(live).toEqual(MOUNTAIN_IDS);
  });

  it("run each mountain under its own id", () => {
    expect(oneMountainEnv[MOUNTAIN_ID_ENV]).toBe(MOUNTAIN_INPUT);
  });

  it("put the published files at data/<id>/ and the state at state/<id>/", () => {
    expect(oneMountain).toContain(PUBLISH_KEY);
    expect(oneMountain).toContain(STATE_KEY);
  });
});
