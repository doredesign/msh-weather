// GitHub refuses a workflow file it cannot parse, and then refuses to start
// it at all: the Worker's cron dispatch is turned away and no refresh runs.
// A duplicated key in one step did exactly that on 2026-12-05 (plan 08, B2).
// This reads every workflow the way GitHub's parser does, duplicate keys
// included, so a broken file fails here before it is pushed.

import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";
import { parseDocument } from "yaml";

const WORKFLOWS_DIR = join(import.meta.dirname, "../../.github/workflows");
const WORKFLOW_EXTENSION = ".yml";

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
