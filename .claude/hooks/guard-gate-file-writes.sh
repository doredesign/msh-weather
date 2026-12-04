#!/bin/sh
# PreToolUse hook for Write and Edit. Refuses (exit 2) a write to a gate file:
# the configs that constrain code in this repo, and the hooks that guard them.
# See CLAUDE.md, Always, and guard-gate-files.sh for the Bash side.

file=$(jq -r '.tool_input.file_path // empty')
[ -n "$file" ] || exit 0

# The Claude Code files are guarded only in this project, never the user's own
# ~/.claude; the config files by name, wherever they are.
case "$file" in
  "$CLAUDE_PROJECT_DIR"/.claude/hooks/*|"$CLAUDE_PROJECT_DIR"/.claude/settings.json) is_gate=1 ;;
  *) case "${file##*/}" in
       eslint.config.mjs|tsconfig.json|tsconfig.site.json|tsconfig.e2e.json|vitest.config.ts|playwright.config.ts|prettier.config.mjs|.prettierignore|package.json|pyproject.toml|uv.lock|.python-version|check.sh|check_structure.py|conftest.py) is_gate=1 ;;
     esac ;;
esac

if [ "${is_gate:-0}" = 1 ]; then
  echo "BLOCKED. $file is one of the checks that constrains code in this repo. Weakening a check to make an error go away is not allowed. Stop, tell Peter what you were about to change and why, and let him decide. See CLAUDE.md, Always." >&2
  exit 2
fi
exit 0
