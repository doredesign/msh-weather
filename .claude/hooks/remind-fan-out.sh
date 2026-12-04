#!/bin/sh
# Stop hook. If source files changed after the newest session record, block the
# stop once and ask for the fan out (docs/hub/README.md, Rule 4). Checks
# stop_hook_active so it never asks twice in a row.

if [ "$(jq -r '.stop_hook_active // false')" = "true" ]; then
  exit 0
fi
cd "$CLAUDE_PROJECT_DIR" || exit 0
marker=.claude/state/source-changed
[ -f "$marker" ] || exit 0

newest_session=$(ls -t docs/hub/sessions/*.md 2>/dev/null | head -n 1)
if [ -n "$newest_session" ] && [ "$newest_session" -nt "$marker" ]; then
  exit 0
fi

echo "Source changed since the last session record. Before stopping, fan out per docs/hub/README.md Rule 4: a session file in docs/hub/sessions/, and any decisions, questions and risks, closing questions this work answered. If this session produced nothing worth recording, say so and stop." >&2
exit 2
