#!/bin/sh
# PreToolUse hook for Bash. Refuses a shell command that writes to a gate file.
# The Write and Edit side is guard-gate-file-writes.sh. The rules are in
# gateGuard.mjs, in Node rather than shell, because telling a write from a
# mention needs real parsing of quotes, heredocs and redirections.
exec node "$CLAUDE_PROJECT_DIR/.claude/hooks/gateGuardCli.mjs"
