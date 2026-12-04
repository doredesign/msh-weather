# 06. The pipeline's state moves from git to the R2 bucket, and Cloudflare starts each refresh

**Status:** Not started
**Blocked by:** Peter's go ahead on this plan
**Lands in:** `.github/workflows/refresh.yml`, `src/worker.ts` and `src/lib/` (a cron handler), `wrangler.jsonc`, `pipeline/` (one sanity check), `docs/One-time-setup.md`, `state/` (removed)
**Last touched:** 2026-12-04, written (session 2026-12-04-03)

## Problem and approach

Each refresh commits `state/` back to `main`. These four files are the pipeline's working memory: the forecast log (48 KB, growing about 3 KB a day), the AI notes, the forecasters' notes, and the hashes that skip unchanged sources. Committing them fills the history with a bot commit twice a day and rejects Peter's pushes whenever a refresh landed since his last pull (2026-12-04). Plan 01 chose git while the site was headed for GitHub Pages. ADR-0007 later put the published data in R2, but nobody moved the state with it.

- **State in R2.** The four files live in the `msh-weather-data` bucket under `state/`. A first job downloads them and hands them to the jobs that need them as an artifact. The publish job, which already holds the R2 key pair, uploads them back with `data.json`. The Worker serves only the names on its list (`PUBLISHED_FILES`), so `state/` is never public. The existing token (Object Read & Write, this bucket only) already covers it.
- **Nothing resets silently.** `update_log` in `forecast.py` starts an empty log when it can't read one, and the next upload would then overwrite the real log. So the first job fails the run when any state file is missing, and the sanity check refuses a forecast log with fewer entries than the one downloaded.
- **Cloudflare starts the refresh.** The `state/` commits are also what kept GitHub from switching off the schedule. GitHub's docs: "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days." With no commits, a quiet summer would stop the refresh. A Cron Trigger on the Worker calls GitHub's "Create a workflow dispatch event" endpoint at the same two times. The 60-day rule is worded for scheduled workflows only, and the GitHub schedule is removed. This also replaces the scheduler that started no run at 12:52 UTC on 2026-12-04.

## Decisions

1. **Same bucket, `state/` prefix, or a bucket of its own?** Proposed: the same bucket. One token already reads and writes it, and the Worker's name list keeps `state/` private. A second bucket only pays off with a second, narrower token, and nothing here is secret.
2. **Cloudflare's cron instead of GitHub's schedule, or both?** Proposed: instead. With both, every slot starts two runs, and the `refresh` concurrency group cancels the one waiting. Manual runs (`workflow_dispatch`) stay.
3. **The GitHub token.** A fine-grained token limited to this one repository with one permission: Actions, write, the permission GitHub's table lists for the dispatch endpoint. With it, the worst anyone could do is start this workflow. It is kept as a Worker secret. Expiry: none, or a year with a reminder, Peter's pick at setup.

## Read first

- `.github/workflows/refresh.yml` (the four jobs, the `Commit state` step)
- `src/lib/dataRoute.ts` and `src/worker.ts` (what the Worker serves; the cron handler joins the entry)
- `docs/One-time-setup.md` (where the new token and seed commands go)
- ADR-0007 and ADR-0009

## Tasks

**Must**

- [ ] Write ADR-0016 (or the next free id) recording the three decisions.
- [ ] Seed the bucket: print the four `npx wrangler r2 object put msh-weather-data/state/<file> --remote` commands for Peter to run, from the files as they are on `main`.
- [ ] Add a `state` job (environment `r2`, no repository permissions): download `state/*.json` from R2, fail the run if any is missing, and upload them as the `state` artifact.
- [ ] `notes` and `data` take the `state` artifact instead of the checked-out folder. `data` drops `Commit state` and `contents: write` and keeps `contents: read`. `notes` still uploads its three files for `data`.
- [ ] `publish` uploads the four state files back to `state/` after `data.json` and `forecast.json`, never with a public cache header.
- [ ] Sanity check: `msh-check` refuses a forecast log with fewer issued forecasts than the downloaded one. The test comes first and fails on today's code.
- [ ] Worker test: `/data/state/notes.json` answers 404 without reading the bucket.
- [ ] The cron handler: a pure function in `src/lib/` builds the dispatch request (`ref: main`, a generic `User-Agent`, `Accept: application/vnd.github+json`), with tests. `src/worker.ts` exports `scheduled`, sends it with the secret, and throws on any answer other than 204, so Workers Logs record the failure. The times go in `wrangler.jsonc` (`"triggers": {"crons": ["52 12,22 * * *"]}`; Cloudflare runs crons in UTC).
- [ ] Remove `schedule:` from `refresh.yml`.
- [ ] `docs/One-time-setup.md`: creating the token (this repository only, Actions: write) and `npx wrangler secret put GITHUB_DISPATCH_TOKEN`, both for Peter.
- [ ] Remove `state/` from the repo (`git rm -r state` in Peter's commit), ignore it locally, and update `pipeline/README.md`: local runs start from a scratch folder, as they already do.
- [ ] Update `docs/Architecture.md` and the workflow's header comment.

**Should**

- [ ] `npm run deploy:check` passes with the cron in `wrangler.jsonc` (a cron change replaces the old crons on every deploy).

## Done when

- [ ] A run started by the Cloudflare cron passes, with no commit to `main`, and the state in R2 has grown by that run's forecast log entry.
- [ ] `npm run verify` and the browser tests pass.

## Left out on purpose

- Keeping old copies of the state in R2. The shrink check guards the one file that builds up history; the others are rebuilt from their sources on the next run.
- D1 or KV. Four JSON files read and written whole, twice a day, are what R2 already does.
- Alerts when the cron's dispatch fails. Workers Logs record it, and the page already says when its data is more than a day old.

## Log

- 2026-12-04: Written after Peter's push was rejected by the refresh's state commit and he asked for the state in a data store. Facts checked at the source: Workers Free allows 5 Cron Triggers per account, 10 ms of CPU each (waiting on fetch does not count), times in UTC; the dispatch endpoint needs Actions: write on a fine-grained token, which can be limited to one repository.
