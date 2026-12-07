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
const REFRESH_WORKFLOW = "refresh.yml";
const MOUNTAIN_ID_ENV = "MOUNTAIN_ID";
// The shell words the workflow writes each key with.
const PUBLISH_KEY = `"s3://$R2_BUCKET/${DATA_DIRECTORY}$MOUNTAIN_ID/$1"`;
const STATE_KEY = `"s3://$R2_BUCKET/state/$MOUNTAIN_ID/$name"`;

const workflowNames = readdirSync(WORKFLOWS_DIR).filter((name) =>
  name.endsWith(WORKFLOW_EXTENSION),
);

describe("workflow files", () => {
  it("finds the refresh workflow", () => {
    expect(workflowNames).toContain("refresh.yml");
  });

  it.each(workflowNames)("%s parses with no errors and no duplicate keys", (name) => {
    const document = parseDocument(readFileSync(join(WORKFLOWS_DIR, name), "utf8"), {
      uniqueKeys: true,
    });
    expect(document.errors.map((error) => error.message)).toEqual([]);
  });
});

// Plan 08, B3: the refresh publishes each mountain's files where the Worker
// serves them, data/<id>/<file>, and only for a mountain the Worker knows.
describe("the refresh's keys", () => {
  const refresh = readFileSync(join(WORKFLOWS_DIR, REFRESH_WORKFLOW), "utf8");
  const env = (parseDocument(refresh).toJS() as { env: Record<string, string> }).env;

  it("are for a mountain the Worker serves", () => {
    expect(MOUNTAIN_IDS).toContain(env[MOUNTAIN_ID_ENV]);
  });

  it("put the published files at data/<id>/ and the state at state/<id>/", () => {
    expect(refresh).toContain(PUBLISH_KEY);
    expect(refresh).toContain(STATE_KEY);
  });
});
