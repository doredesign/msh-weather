#!/bin/sh
# PostToolUse hook for Write and Edit.
#
# 1. Formats the written file with Prettier, so the agent's writes and Peter's
#    editor always produce identical output.
# 2. Under src/ or e2e/, notes that source changed, for the fan out reminder at Stop.
# 3. Under docs/hub/, lints the project record and hands any problem back to
#    the session (exit 2), so a malformed record is fixed while it is fresh.

file=$(jq -r '.tool_response.filePath // .tool_input.file_path // empty')
[ -n "$file" ] || exit 0
cd "$CLAUDE_PROJECT_DIR" || exit 0

npx prettier --write --ignore-unknown "$file" >/dev/null 2>&1 || true

case "$file" in
  "$CLAUDE_PROJECT_DIR"/src/*|src/*|"$CLAUDE_PROJECT_DIR"/e2e/*|e2e/*)
    mkdir -p .claude/state && touch .claude/state/source-changed ;;
  "$CLAUDE_PROJECT_DIR"/docs/hub/*.md|docs/hub/*.md)
    if ! output=$(npx tsx src/scripts/hub/hubCommand.ts lint 2>&1); then
      printf 'The project record has problems. Fix them now:\n%s\n' "$output" >&2
      exit 2
    fi ;;
esac
exit 0
