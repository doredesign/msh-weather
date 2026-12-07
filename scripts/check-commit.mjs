// Runs the pre-commit hook's checks (package.json "lint-staged") on exactly
// what a commit would contain, without touching git or the working tree, so a
// session can see the hook's errors before Peter commits.
//
// Why it exists: the hook runs on the staged snapshot (lint-staged hides
// unstaged changes first) and passes each staged file by absolute path. A
// check run on the working tree, or from another folder, can pass while the
// hook fails, as it did on 2026-12-03 when a patched config was not staged.
//
// Usage: node scripts/check-commit.mjs [file ...]   or   --all   [--patch <file>]
// The files are the ones the printed `git add` will stage, as paths from the
// repo root. The script builds the commit's tree in a temporary folder (the
// index, with those files taken from the working tree), runs every hook task
// there on the files that would be staged, and exits 1 if any task fails.
// Git is only read (diff --cached, ls-files, cat-file).
import { execFileSync, spawnSync } from "node:child_process";
import {
  cpSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import picomatch from "picomatch";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
// Ignored folders the tools need beside the code: installed packages and
// Astro's generated types.
const LINKED = ["node_modules", ".astro"];
const log = (message) => console.error(`${new Date().toISOString()} ${message}`);
const git = (args, input) =>
  execFileSync("git", args, { cwd: root, input, maxBuffer: 256 * 1024 * 1024 });
const splitNul = (buffer) => buffer.toString("utf8").split("\0").filter(Boolean);

function readIndexInto(folder) {
  const entries = splitNul(git(["ls-files", "-s", "-z"])).map((line) => {
    const [meta, path] = line.split("\t");
    return { sha: meta.split(" ")[1], path };
  });
  const batch = git(["cat-file", "--batch"], entries.map((entry) => entry.sha).join("\n") + "\n");
  let offset = 0;
  for (const entry of entries) {
    const headerEnd = batch.indexOf(10, offset);
    const size = Number(batch.subarray(offset, headerEnd).toString().split(" ")[2]);
    const target = join(folder, entry.path);
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(target, batch.subarray(headerEnd + 1, headerEnd + 1 + size));
    offset = headerEnd + 1 + size + 1;
  }
  return entries.length;
}

function overlayWorkingFiles(folder, files) {
  for (const file of files) {
    const target = join(folder, file);
    if (existsSync(join(root, file))) {
      mkdirSync(dirname(target), { recursive: true });
      cpSync(join(root, file), target);
    } else {
      rmSync(target, { force: true });
    }
  }
}

function filesTheCommitStages(files) {
  const staged = splitNul(git(["diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"]));
  const added = files.filter((file) => existsSync(join(root, file)));
  return [...new Set([...staged, ...added])].sort();
}

function matchingFiles(pattern, files) {
  const isMatch = picomatch(pattern, {
    dot: true,
    matchBase: !pattern.includes("/"),
    posixSlashes: true,
    strictBrackets: true,
  });
  return files.filter((file) => isMatch(file));
}

const quote = (path) => `'${path.replaceAll("'", "'\\''")}'`;

function runTask(folder, command, files) {
  const paths = files.map((file) => quote(join(folder, file))).join(" ");
  // lint-staged finds the tools in node_modules/.bin, as npm scripts do.
  const env = { ...process.env, PATH: `${join(root, "node_modules", ".bin")}:${process.env.PATH}` };
  const result = spawnSync("sh", ["-c", `${command} ${paths}`], {
    cwd: folder,
    encoding: "utf8",
    env,
  });
  return { ok: result.status === 0, output: `${result.stdout}${result.stderr}`.trim() };
}

// --all: every change in the working tree (edited, deleted and new files that
// git does not ignore), as a commit of "the WIP" would stage.
const ALL_CHANGES = "--all";
function everyChange() {
  const changed = splitNul(git(["diff", "--name-only", "-z"]));
  const untracked = splitNul(git(["ls-files", "--others", "--exclude-standard", "-z"]));
  return [...new Set([...changed, ...untracked])];
}

// --patch <file>: a patch Peter has yet to apply (a gate file change), applied
// to the temporary copy only, to check the commit as it will be after he
// applies it. Never applied to the repo.
const PATCH = "--patch";

const args = process.argv.slice(2);
const patchAt = args.indexOf(PATCH);
const patchFile = patchAt === -1 ? null : resolve(args[patchAt + 1]);
// Without --patch, patchAt is -1: only the patch's own two arguments are
// left out, never the first file.
const patchArgs = patchAt === -1 ? [] : [patchAt, patchAt + 1];
const named = args.filter((arg, at) => arg !== ALL_CHANGES && !patchArgs.includes(at));
const toAdd = args.includes(ALL_CHANGES) ? everyChange() : named;
const folder = mkdtempSync(join(tmpdir(), "check-commit-"));
let failures = 0;
try {
  log(`copied ${readIndexInto(folder)} files from the index`);
  overlayWorkingFiles(folder, toAdd);
  if (patchFile !== null) {
    // The copy is not a git repository, so git apply acts on its files only.
    execFileSync("git", ["apply", patchFile], { cwd: folder });
    log(`applied ${patchFile} to the copy`);
  }
  for (const name of LINKED) {
    if (existsSync(join(root, name))) symlinkSync(join(root, name), join(folder, name));
  }
  const staged = filesTheCommitStages(toAdd);
  // lint-staged reads its config from the working tree's package.json, which
  // matches the copy once the commit's files (and any patch) are in place.
  const tasks = JSON.parse(readFileSync(join(folder, "package.json"), "utf8"))["lint-staged"];
  log(`${staged.length} files would be staged`);
  for (const [pattern, commands] of Object.entries(tasks)) {
    const files = matchingFiles(pattern, staged);
    if (files.length === 0) continue;
    for (const command of commands) {
      log(`${pattern} (${files.length} files): ${command}`);
      const { ok, output } = runTask(folder, command, files);
      if (!ok) {
        failures += 1;
        console.error(output.replaceAll(folder, "<commit>"));
        log(`FAILED: ${command}`);
      }
    }
  }
} finally {
  rmSync(folder, { recursive: true, force: true });
}
log(
  failures === 0 ? "the commit hook would pass" : `the commit hook would fail: ${failures} task(s)`,
);
process.exit(failures === 0 ? 0 : 1);
