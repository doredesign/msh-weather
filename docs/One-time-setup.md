# One-time setup (Peter)

What has to exist outside the repo before the refresh can run and the site can go live, in order. Every command runs from any folder. Nothing here is run by Claude: each one changes an account. Values go through 1Password and never into a file, a chat or a commit.

## 1. The R2 bucket

```zsh
cd /Users/peter/personal/msh-weather && npx wrangler r2 bucket create msh-weather-data
```

`wrangler.jsonc` pins the account, so the bucket lands in the one that holds nodecreek.com.

## 2. The token the refresh uploads with

In the Cloudflare dashboard: R2 → Manage API tokens → Create API token. Permission **Object Read & Write**, applied to **the `msh-weather-data` bucket only**, no expiry or a year. It shows an access key ID and a secret access key once. Store both:

```zsh
read -rs 'KEY_ID?R2 access key ID: ' && echo && \
read -rs 'SECRET?R2 secret access key: ' && echo && \
op item create --vault nodecreek --category "Password" --title msh-weather-r2 \
  "access_key_id[password]=$KEY_ID" \
  "secret_access_key[password]=$SECRET"; unset KEY_ID SECRET
```

## 3. The Claude API key

In the Anthropic Console: create a workspace `msh-weather`, set its monthly spend limit (plan 01 suggests $5), and create an API key in it. Store it:

```zsh
read -rs 'KEY?Anthropic API key: ' && echo && \
op item create --vault nodecreek --category "Password" --title msh-weather-anthropic \
  "api_key[password]=$KEY"; unset KEY
```

## 4. The GitHub environments, secrets and variables

Two environments, each usable only from `main`: `notes` holds the Claude key and is used by the one notes step; `r2` holds the upload token and is used by the jobs that download the state and upload the results. Secrets are piped from 1Password, so they never appear in a command line.

```zsh
for ENV_NAME in notes r2; do gh api -X PUT repos/doredesign/msh-weather/environments/$ENV_NAME -F "deployment_branch_policy[protected_branches]=false" -F "deployment_branch_policy[custom_branch_policies]=true" && gh api -X POST repos/doredesign/msh-weather/environments/$ENV_NAME/deployment-branch-policies -f name=main -f type=branch; done
op read "op://nodecreek/msh-weather-anthropic/api_key" | gh secret set ANTHROPIC_API_KEY --env notes --repo doredesign/msh-weather
op read "op://nodecreek/msh-weather-r2/access_key_id" | gh secret set R2_ACCESS_KEY_ID --env r2 --repo doredesign/msh-weather
op read "op://nodecreek/msh-weather-r2/secret_access_key" | gh secret set R2_SECRET_ACCESS_KEY --env r2 --repo doredesign/msh-weather
gh variable set CLOUDFLARE_ACCOUNT_ID --repo doredesign/msh-weather --body a28dd18645bab3aec6962d757b0fe84f
gh variable set CLAUDE_MODEL --repo doredesign/msh-weather --body claude-haiku-5-5
```

The account ID is not a secret (it is in `wrangler.jsonc`); the workflow builds the R2 endpoint from it.

## 5. First run, then the first deploy

Push first, so the workflow file is on `main`. Then run the refresh once by hand and watch it:

```zsh
gh workflow run refresh --repo doredesign/msh-weather
gh run watch --repo doredesign/msh-weather $(gh run list --repo doredesign/msh-weather --workflow refresh --limit 1 --json databaseId --jq '.[0].databaseId')
```

When every job passes, the bucket holds `data.json` and `forecast.json`. Check the run log shows the key only as `***`, then deploy the site:

```zsh
cd /Users/peter/personal/msh-weather && npm run deploy
```

Deploying before the first run works, but the page shows its "couldn't load" message until the bucket has data. The hostname `msh-weather.nodecreek.com` must have no DNS record of its own before the first deploy; Cloudflare creates it.

## 6. State in R2, and Cloudflare starts the refresh (plan 06)

Each refresh used to commit `state/` to `main`. Now the four state files live in the bucket under `state/`, and the Worker's Cron Trigger starts each refresh (ADR-0016). Do these in order, outside a refresh: not between 12:52 and about 13:45 UTC, or 22:52 and about 23:45 UTC, and not while a run started by hand is going. `gh run list --repo doredesign/msh-weather --workflow refresh --limit 1` shows whether one is.

**The GitHub token.** On github.com: Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token. Name `msh-weather refresh dispatch`, resource owner `doredesign`, expiry none or a year (if a year, put a reminder in the calendar a week before; R-0002), repository access **Only select repositories: `doredesign/msh-weather`**, repository permissions **Actions: Read and write** and nothing else (Metadata: Read is added on its own). Store it, then give it to the Worker:

```zsh
read -rs 'TOKEN?GitHub dispatch token: ' && echo && \
op item create --vault nodecreek --category "Password" --title msh-weather-github-dispatch \
  "token[password]=$TOKEN"; unset TOKEN
```

```zsh
cd /Users/peter/personal/msh-weather && op read "op://nodecreek/msh-weather-github-dispatch/token" | npx wrangler secret put GITHUB_DISPATCH_TOKEN
```

**Seed the bucket** from the state on `main`, so the first run finds it. Pull first, so the files are the latest the refresh committed:

```zsh
cd /Users/peter/personal/msh-weather && git pull
cd /Users/peter/personal/msh-weather && for name in forecast_log.json notes.json forecasters.json source_hashes.json; do npx wrangler r2 object put "msh-weather-data/state/$name" --file "state/$name" --content-type application/json --cache-control "private, no-store" --remote || break; done
```

Check all four landed (each prints its size):

```zsh
cd /Users/peter/personal/msh-weather && for name in forecast_log.json notes.json forecasters.json source_hashes.json; do npx wrangler r2 object get "msh-weather-data/state/$name" --pipe --remote | wc -c; done
```

**Then commit plan 06's change** (it removes `state/` from the repo and the schedule from the workflow), push, and deploy the Worker with its cron:

```zsh
cd /Users/peter/personal/msh-weather && npm run deploy
```

**Check it.** Start one run by hand and watch it; it should pass with no commit to `main`:

```zsh
gh workflow run refresh --repo doredesign/msh-weather
gh run watch --repo doredesign/msh-weather $(gh run list --repo doredesign/msh-weather --workflow refresh --limit 1 --json databaseId --jq '.[0].databaseId')
```

At the next cron slot, `gh run list --repo doredesign/msh-weather --workflow refresh --limit 3` shows a new `workflow_dispatch` run at :52. If none appears, the Worker's logs say why: Cloudflare dashboard → Workers & Pages → msh-weather → Logs, filtered to the scheduled event.

## 7. The estimate log and the reported depths (plan 09)

Plan 09 adds two files to the refresh's state: `estimate_log.json` (every refresh's estimate, its inputs and its projection, kept for good) and `reported_depths.json` (every snow depth the Forest Service and the Mount St. Helens Institute have reported at the sno-parks). The state job refuses a missing file, so both go into the bucket, empty, **before** the workflow that names them reaches `main`. Pushing it first would stop every refresh at the state job.

**Apply the gate patch** that adds the `msh-reports` and `msh-log` commands to `pipeline/pyproject.toml`, and check it:

```zsh
cd /Users/peter/personal/msh-weather && git apply /Users/peter/personal/msh-weather-gate-patches/09-reports-and-log-steps.patch && sh pipeline/scripts/check.sh
```

**Seed both files**, empty:

```zsh
cd /Users/peter/personal/msh-weather && printf '{"entries":[]}' | npx wrangler r2 object put "msh-weather-data/state/estimate_log.json" --pipe --content-type application/json --cache-control "private, no-store" --remote
cd /Users/peter/personal/msh-weather && printf '{"reports":[]}' | npx wrangler r2 object put "msh-weather-data/state/reported_depths.json" --pipe --content-type application/json --cache-control "private, no-store" --remote
```

Check both landed (each prints its size, 14 bytes):

```zsh
cd /Users/peter/personal/msh-weather && for name in estimate_log.json reported_depths.json; do npx wrangler r2 object get "msh-weather-data/state/$name" --pipe --remote | wc -c; done
```

**Then commit and push** the plan 09 change, start one run by hand, and watch it:

```zsh
gh workflow run refresh --repo doredesign/msh-weather
gh run watch --repo doredesign/msh-weather $(gh run list --repo doredesign/msh-weather --workflow refresh --limit 1 --json databaseId --jq '.[0].databaseId')
```

The data job's "Reported depths at the sno-parks" step should log the Forest Service's Marble Mountain reading, and "Add this run to the estimate log" one entry. The page shows nothing new until the Worker is deployed with the page side (`npm run deploy`).

## 8. The refresh watch's email (plan 11)

An hour after each refresh starts, the Worker checks that every part of the data was refreshed, and emails you when one was held back or the refresh never ran. The email goes out through Cloudflare Email Sending (beta), which on the Workers Free plan sends only to destination addresses verified in the account, and at no cost to them. Do these before deploying the Worker change that adds the watch (built from `plans/drafts/11-refresh-watch.md`); a deploy without them works, but the first email it tries fails in the Worker's logs. The same deploy ships the page that reads the parts, so deploy only after a refresh has uploaded them: the run's publish job logs `uploaded parts/estimate.json` and the other three. Don't wait for `/data/parts/estimate.json` to answer first; it can't, because the Worker running before this deploy serves no file under `parts/` and answers 404 even with the parts in the bucket.

**Onboard the sending domain.** The watch sends from `refresh@msh-weather.nodecreek.com`, so onboard the subdomain `msh-weather.nodecreek.com`, not nodecreek.com: Cloudflare adds a DMARC record with `p=reject` when the domain has none, and on the subdomain that record covers only the watch's mail, never mail sent as nodecreek.com. In the Cloudflare dashboard: Compute → Email Service → Email Sending → **Onboard Domain**, choose `msh-weather.nodecreek.com`, review the records, **Done**. It adds an MX and an SPF record on `cf-bounce.msh-weather.nodecreek.com`, a DKIM record on `cf-bounce._domainkey.msh-weather.nodecreek.com`, and the DMARC record on `_dmarc.msh-weather.nodecreek.com`; none touches the site's own address record. Cloudflare says it usually takes 5 to 15 minutes; until then a send fails with `E_EMAIL_SENDING_NOT_READY`, and Email Sending → Settings shows each record's status. Cloudflare's pages (checked 2026-12-17) allow up to 30 sending domains per zone, "including the apex domain", but never say outright that a subdomain can be onboarded. If the dashboard will not offer the subdomain, stop and tell Claude rather than onboarding nodecreek.com: the sender address in `src/lib/refreshSettings.ts` (`WATCH_EMAIL`) and `wrangler.jsonc` would change with it, and nodecreek.com's existing DMARC record needs checking first.

**Verify your address as a destination.** Compute → Email Service → Email Routing → Destination Addresses: enter your address and submit, then open the email Cloudflare sends and click its verify button. Destination addresses belong to the account, so one verified for Email Routing already counts.

**Give the Worker your address.** It is a Worker secret, so it never sits in the public repo:

```zsh
cd /Users/peter/personal/msh-weather && read -r 'TO?Your verified address: ' && printf '%s' "$TO" | npx wrangler secret put WATCH_EMAIL_TO; unset TO
```

**Send a test email** from your own machine before the deploy. This runs the Worker locally against the local bucket, whose parts come from the saved reference refresh, so the watch finds every part older than the last refresh; with a made-up GitHub token, GitHub refuses the question, so the email that arrives is the one headed "could not be checked". For this one run, add `"remote": true` to the `send_email` entry in `wrangler.jsonc` (without it, `wrangler dev` only logs the email; with it, Cloudflare says the binding sends "real emails to real recipients"), and take it out again afterwards. `wrangler` must be logged in to the account in `wrangler.jsonc`. Then:

```zsh
cd /Users/peter/personal/msh-weather && read -r 'TO?Your verified address: ' && printf 'WATCH_EMAIL_TO=%s\nGITHUB_DISPATCH_TOKEN=not-a-real-token\n' "$TO" > .dev.vars; unset TO
cd /Users/peter/personal/msh-weather && node scripts/fill-local-bucket.mjs && npm run build && npx wrangler dev
```

In a second terminal, start the watch:

```zsh
curl "http://localhost:8787/cdn-cgi/local/scheduled?cron=52+13,23+*+*+*"
```

The email should arrive within a minute (check spam the first time). Then stop `wrangler dev` with Ctrl-C, take `"remote": true` back out of `wrangler.jsonc`, and remove the local file that holds your address:

```zsh
cd /Users/peter/personal/msh-weather && rm .dev.vars
```

**Then deploy** the Worker with the watch:

```zsh
cd /Users/peter/personal/msh-weather && npm run deploy
```

Workers Free allows 5 Cron Triggers in the whole account, and the watch is this Worker's second. If the deploy refuses for that reason, see `plans/drafts/11-refresh-watch.md`, section 5, for the way that needs no new trigger.
