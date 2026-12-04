// PreToolUse hook entry for Bash: reads the tool call as JSON on stdin and
// refuses (exit 2) a command that writes to a gate file. The logic and its
// reasoning are in gateGuard.mjs.

import { readFileSync } from "node:fs";
import process from "node:process";

import { checkCommandText } from "./gateGuard.mjs";

const input = JSON.parse(readFileSync(0, "utf8"));
const command = input?.tool_input?.command ?? "";
const reason =
  command.length === 0 ? null : checkCommandText(command, process.env.CLAUDE_PROJECT_DIR);

if (reason !== null) {
  process.stderr.write(
    `BLOCKED. This command ${reason}, and that file is a gate file. Weakening a check to make an error go away is not allowed, and changing one is Peter's decision, whatever tool makes the change. Stop, say what you were about to change and why, and let Peter decide. See CLAUDE.md, Always.\n`,
  );
  process.exit(2);
}
