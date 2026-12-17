#!/usr/bin/env bash
# Sends a test of the refresh watch's email from the deployed Worker
# (docs/One-time-setup.md, section 8). Run it from anywhere:
#
#   /Users/peter/personal/msh-weather/scripts/test-watch-email.sh
#
# It makes a one-time key, stores it as the Worker secret WATCH_TEST_TOKEN,
# asks the Worker's test address for a test, and deletes the secret again
# however it ends, which shuts the address. The email goes to the address in
# the secret WATCH_EMAIL_TO, and lists each part's time and GitHub's answer
# (src/lib/refreshWatchTest.ts). Each wrangler call changes the live Worker's
# secrets, so only Peter runs this.
set -euo pipefail

cd "$(dirname "$0")/.."

TEST_URL="https://msh-weather.nodecreek.com/refresh-watch/test"
KEY_SECRET="WATCH_TEST_TOKEN"
# A new secret takes a few seconds to reach Cloudflare's edge; until then the
# address is still a 404. Tries this many times, this many seconds apart.
TRIES=6
WAIT_SECONDS=5
STATUS_SENT=200
STATUS_SHUT=404

step() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }

answer_file=$(mktemp)
shut_address() {
  rm -f "$answer_file"
  step "Deleting the secret $KEY_SECRET, which shuts the test address"
  # No terminal on stdin, so wrangler takes its default answer (yes) to
  # "Are you sure you want to permanently delete the secret?"
  npx wrangler secret delete "$KEY_SECRET" < /dev/null > /dev/null
  step "Done"
}
trap shut_address EXIT

key=$(openssl rand -hex 32)
step "Storing a one-time key as the secret $KEY_SECRET"
printf '%s' "$key" | npx wrangler secret put "$KEY_SECRET" > /dev/null

for try in $(seq 1 "$TRIES"); do
  step "Asking for a test (try $try of $TRIES)"
  status=$(curl -sS -o "$answer_file" -w '%{http_code}' -X POST \
    -H "Authorization: Bearer $key" "$TEST_URL")
  if [ "$status" = "$STATUS_SENT" ]; then
    step "Sent: $(cat "$answer_file")"
    step "Look for it in your inbox, and in spam the first time"
    exit 0
  fi
  if [ "$status" != "$STATUS_SHUT" ]; then
    step "The test failed ($status): $(cat "$answer_file")"
    exit 1
  fi
  sleep "$WAIT_SECONDS"
done

step "Still a 404 after $TRIES tries. Is the Worker with the test address deployed (npm run deploy)?"
exit 1
