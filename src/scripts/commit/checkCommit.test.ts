// scripts/check-commit.mjs checks exactly the files a commit will add. With no
// --patch argument it dropped the first file named (found 2026-12-07): a
// commit of one new file was reported as "0 files would be staged" and passed
// unlinted, and in a longer list the first file was never checked.

import { spawnSync } from "node:child_process";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

const ROOT = join(import.meta.dirname, "../../..");
const SCRIPT = join(ROOT, "scripts/check-commit.mjs");
// Two tracked files the hook only formats; the check never changes the repo.
const FILES = ["package.json", "tsconfig.json"];

describe("check-commit.mjs", () => {
  it("checks every file it is named, the first included", () => {
    const run = spawnSync("node", [SCRIPT, ...FILES], { cwd: ROOT, encoding: "utf8" });
    expect(run.stderr).toContain(`${String(FILES.length)} files would be staged`);
    expect(run.status).toBe(0);
  }, 60_000);
});
