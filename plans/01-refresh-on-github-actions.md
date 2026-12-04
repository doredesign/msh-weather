# Mt. St. Helens page: move to GitHub Actions

**Status:** Done
**Lands in:** pipeline/, state/, site source (src/), wrangler.jsonc, the refresh workflow
**Last touched:** 2026-12-03, imported from the Claude Doc [Mt. St. Helens page: move to GitHub Actions](https://claude.ai/artifact/EJdTtMXy4mG7D74kPqHw49) (written 2026-12-03). This file is now the source; the doc is not kept in step.

## Changed since the doc (2026-12-03, Peter)

The body below is the doc as written. Where these lines disagree with it, these win:

- **Hosting is a Cloudflare Worker, not GitHub Pages.** The site is served at `msh-weather.nodecreek.com` (a custom domain on the Worker, in the account that holds the nodecreek.com zone) and deployed with `npx wrangler deploy`. The `deploy` job, the Pages actions and `actions/deploy-pages` go; each refresh's data reaches the Worker through R2 (ADR-0007; tasks below).
- **The repo is `msh-weather`, public,** in this folder. Not `msh-snow`.
- **Every page is styled with Tailwind CSS.** The Astro port is not a copy of the old stylesheet: pass 1 keeps the content and charts but takes the look chosen from `mockups/look/`.
- **Every data source must be one we may legally use and credit correctly.** `docs/Data-sources.md` holds the check (2026-12-03). It changes this plan: `notes.py` summarizes four sources, not five, because NWAC's terms forbid scraping (NWAC is linked only, unless it grants written permission); every summary is labeled as AI-written; the Mountain-Forecast link goes to its home page; the User-Agent names the site; grib filter requests are spaced 10 s apart; and the page carries ECMWF's required credit.
- **The page has a winter order and a climbing-season order, and background sits out of the way** (Peter, 2026-12-03). Winter leads with sno-park depth and the 7-day; climbing season leads with Climbers Bivouac access and summit weather. Past seasons, the SNOTEL table, how the estimate works, the full NWS discussion and per-model tables start collapsed or move to a page of their own. The order per season is in `mockups/look/BRIEF.md`; the rule that picks the season from the date and conditions is still to be decided.
- The guardrails playbook rules out CI. The refresh workflow is a scheduled data job, not CI, and is the one workflow this repo has.

## Summary

The twice-daily refresh moves to a scheduled GitHub Actions workflow in a public repo, and the page is rebuilt as an Astro site you host on GitHub Pages instead of as a Claude artifact. The two Python scripts (`forecast.py`, `update.py`) move over unchanged. A new `notes.py` uses the Claude API only to summarize the five written sources. The API key lives only in a GitHub environment secret, never in the repo.

- **Stays the same:** the data sources, the forecast and estimate math, the page's look and charts, and roughly the same schedule (about 4:52 AM and 2:52 PM Pacific).
- **Changes:** the job runs on GitHub's Ubuntu runner, not in a Claude session. The page is served from `<you>.github.io/<repo>` or your own domain. Notes come from one Claude API call, skipped when the source pages haven't changed.
- **Why:** today's runs depend on a publishing tool that isn't always in the session, and every run spends Claude usage on a job that is mostly a fixed script. A failed Actions run emails you its log.
- **Retired at cutover:** the Claude scheduled task (paused, not deleted) and the claude.ai artifact (left as a pointer to the new site, or deleted).

## How it will work

One public repo holds the pipeline, the Astro site, and a small `state/` folder the workflow commits back after each run. Generated files (`data.json`, `forecast.json`) are rebuilt every run and deployed straight to GitHub Pages, so they never pile up in git history.

The key reaches only the notes job, which can't push or deploy; the two jobs that can push or deploy never see it.

```
msh-snow/
├─ .github/workflows/refresh.yml   scheduled job: notes → data → build → deploy
├─ pipeline/
│  ├─ forecast.py                  unchanged from the artifact's tools/
│  ├─ update.py                    unchanged
│  ├─ notes.py                     new: fetch the 5 sources, ask Claude, validate
│  ├─ check.py                     new: today's step-7 sanity checks
│  └─ requirements.txt             pygrib, numpy, anthropic, beautifulsoup4 (pinned)
├─ state/                          committed by the workflow each run
│  ├─ forecast_log.json            grows ~3 KB/day; kept for model calibration
│  ├─ forecasters.json
│  ├─ notes.json
│  └─ source_hashes.json           lets notes.py skip unchanged pages
├─ site/                           the Astro project (next section)
│  └─ public/data/climo.json       static; copied once from the artifact
├─ .gitignore                      raw.pkl*, *.grib2, .env*, site/dist/, generated JSON
└─ README.md
```

Each run, in order:

1. Check out the repo; set up Python 3.12 and Node 22, with pip and npm caches.
2. `notes.py` refreshes `state/forecasters.json` and `state/notes.json`. Any failure keeps the old notes and the run carries on.
3. `forecast.py` writes `site/public/data/forecast.json` and appends to `state/forecast_log.json`. If it fails outright, the run downloads the live `forecast.json` from the site so the previous forecast stays up.
4. `update.py` writes `site/public/data/data.json`. If it fails, the run stops and nothing is deployed.
5. `check.py` runs today's checks: at least 2 models per mountain level, `parks.marble.days` present, both parks' series reach today, 6 stations.
6. `astro build` produces `site/dist/`, which the official Pages actions deploy.
7. The workflow commits `state/` back to `main`. Those regular commits also keep GitHub from pausing the schedule for inactivity.

Every host the scripts call (NOMADS, ECMWF open data, api.weather.gov, NRCS AWDB, NOHRSC, the Forest Service site) is a public HTTPS endpoint a GitHub runner can reach; no allowlist is involved.

## Rebuilding the page in Astro

The page is already a static site: one `index.html` (about 900 lines of HTML, CSS and chart script) that loads `data.json`, `forecast.json` and `climo.json` from beside itself. That makes the port low-risk. Do it in two passes, so the first pass changes nothing a visitor can see.

**Pass 1: same page, split into parts.**

- `src/pages/index.astro` holds the page shell and `<head>`: title, meta, and fonts.
- The `<style>` block moves to `src/styles/global.css`, unchanged.
- Each `<section>` becomes a component in `src/components/`: Header, ParkCards, SnowDepthChart, SevenDay, MountainForecast, ForecasterNotes, PastSeasons, Reports, Stations, Method, Links.
- The chart script moves to `src/scripts/page.ts` and loads through a normal `<script>` tag, which Astro bundles. It still fetches the JSON at page load, exactly as now.
- `astro.config.mjs` sets `site` and `base` (for example `base: '/msh-snow'` on a project Pages site), and the script fetches `${import.meta.env.BASE_URL}data/data.json` so paths work under the base.
- Done when Playwright screenshots of the new page match the current artifact at phone and desktop widths, in light and dark.

**Pass 2 (optional): bake the numbers in at build time.** Each run rebuilds the site anyway, so `index.astro` can import the fresh JSON and render the park cards, station table, written reports and forecaster notes as plain HTML. The charts stay client-side. The page shows today's numbers before any script runs, works with JavaScript off, and can carry today's depth in its link-preview tags.

**Fonts.** The page loads Fraunces and IBM Plex from Google Fonts. Optionally self-host them through the Fontsource npm packages, so visitors' browsers make no third-party requests.

**Hosting.** GitHub Pages is free for a public repo, deploys from the same workflow, and serves a custom domain with automatic HTTPS (add a `CNAME` file and one DNS record). Cloudflare Pages works too, but deploying to it from Actions needs a second secret, a Cloudflare API token. Your own server adds upkeep with no gain for a static page.

**Why Astro over plain HTML.** Keeping one hand-edited `index.html` would also work. Astro earns its place once you want the build-time numbers, more pages (per-station pages, a season archive), or a codebase that's easier to change than one 900-line file.

## Data through R2 (ADR-0007, added 2026-12-03)

Replaces the doc's `deploy` job and GitHub Pages. The `build` job keeps everything up to the site build, then uploads instead of deploying.

- [x] `src/worker.ts`: answers `GET /data/<name>` from the `DATA` R2 binding (404 for a missing key, `etag` and `If-None-Match` honored, `Cache-Control: public, max-age=300`), and hands every other request to the static assets. Tests run in the Workers runtime against a local bucket. Proved by `src/lib/dataRoute.test.ts` (8 unit tests on fakes) and a check under `wrangler dev` with a local bucket (2026-12-03).
- [x] `wrangler.jsonc` (not a gate file, so edited directly): `main`, the `DATA` binding to `msh-weather-data`, `run_worker_first` limited to `/data/*`.
- [x] Local development serves the sample data from a local bucket filled by a script from `reference/`. Proved by `scripts/fill-local-bucket.mjs` and README's Run it locally.
- [x] Workflow upload step: `aws s3 cp` of `data.json`, `forecast.json` (and later plan 02's image) to `s3://msh-weather-data/` at `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`, region `auto`, with the token's key pair from a GitHub environment secret used only by that step. `climo.json` stays a static asset.
- [x] Peter, once (`docs/One-time-setup.md`): `npx wrangler r2 bucket create msh-weather-data`, an R2 API token with Object Read & Write on that bucket only, and the two secrets in a GitHub environment (printed commands; the values go through 1Password).

## Keeping the Claude API key out of the repo

The key is stored once, as a GitHub environment secret, and only one step in one job can read it. That job has no permission to push or deploy. The jobs that push and deploy never see the key.

**Where it lives**

- Create an environment named `notes` (Settings → Environments) and add `ANTHROPIC_API_KEY` there as an environment secret. Limit the environment's deployment branches to `main`.
- Nothing key-shaped goes in the repo: no `.env` file, no config value, no example with a real key. `.gitignore` lists `.env*`. For local testing, export the key in your shell.
- Leave secret scanning and push protection on (on by default for public repos). They block a push that contains a recognizable API key.

**Who can trigger a run that sees it**

- The workflow runs only on `schedule` and `workflow_dispatch`. Only people with write access can dispatch a run.
- No `pull_request` or `pull_request_target` triggers. Forks of a public repo never receive your secrets, and scheduled runs don't fire in forks by default.

**What each job can do**

| Job      | Sees the key  | Token permissions                 | Does                                                                                   |
| -------- | ------------- | --------------------------------- | -------------------------------------------------------------------------------------- |
| `notes`  | yes, one step | `contents: read`                  | fetches sources, calls Claude, uploads two JSON files as a run artifact                |
| `build`  | no            | `contents: write`                 | runs the forecast and update scripts and the checks, builds the site, commits `state/` |
| `deploy` | no            | `pages: write`, `id-token: write` | publishes `site/dist` to Pages                                                         |

- The key is set as `env:` on the single `notes.py` step, not the whole job, and nothing prints it. GitHub also masks it in logs.
- Actions are limited to GitHub's own (`actions/checkout`, `setup-python`, `setup-node`, `upload-artifact`, `download-artifact`, `upload-pages-artifact`, `deploy-pages`), each pinned to a full commit SHA. Dependabot proposes updates.
- The `notes` job installs Python packages with `pip install --require-hashes`. A tampered package release can't run code next to the key.

**On Anthropic's side**

- Make a separate Console workspace for this site, give it a low monthly spend limit (for example $5), and create the key there. A leaked key can then cost at most that cap, and revoking it touches nothing else.
- Rotate the key once a year, or at once if a log or commit ever looks wrong.

**Treating the model's output as untrusted**

The source pages are written by other people, so `notes.py` treats Claude's answer as data, never as page code. It checks the reply against a fixed JSON shape and length limits, strips anything that looks like HTML, accepts only the five known source URLs, and rejects future dates. If any check fails, the old note stays. The Astro page renders note text as escaped text, not with `innerHTML` as the current page does. The model call has no tools, so injected text in a source page can at worst produce an odd sentence, which these checks catch or contain.

## The workflow file

`refresh.yml` runs three jobs in a row: `notes` → `build` → `deploy`. GitHub's schedule is in UTC, so `52 12,22 * * *` means 4:52 AM and 2:52 PM in winter (PST) and an hour later in summer. Scheduled runs often start a few minutes late, and sometimes up to half an hour late at busy times.

```yaml
name: refresh
on:
  schedule:
    - cron: "52 12,22 * * *"
  workflow_dispatch:
permissions: {}
concurrency: { group: refresh, cancel-in-progress: false }

jobs:
  notes:
    runs-on: ubuntu-latest
    environment: notes # the only job that can read the key
    permissions: { contents: read }
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@<sha>
      - uses: actions/setup-python@<sha>
        with: { python-version: "3.12" }
      - run: pip install --require-hashes -r pipeline/requirements-notes.txt
      - name: Summarize sources
        continue-on-error: true # a failure keeps the old notes
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
        run: python -I pipeline/notes.py --state state
      - uses: actions/upload-artifact@<sha>
        with: { name: notes, path: state/*.json }

  build:
    needs: notes
    if: ${{ !cancelled() }}
    runs-on: ubuntu-latest
    permissions: { contents: write }
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@<sha>
      - uses: actions/download-artifact@<sha>
        with: { name: notes, path: state }
      - uses: actions/setup-python@<sha>
        with: { python-version: "3.12", cache: pip }
      - uses: actions/setup-node@<sha>
        with: { node-version: 22, cache: npm, cache-dependency-path: site/package-lock.json }
      - run: pip install -r pipeline/requirements.txt
      - name: Forecast (one retry, then keep the live forecast)
        run: |
          F="python -I pipeline/forecast.py --out site/public/data/forecast.json --log state/forecast_log.json --notes state/forecasters.json --cache raw.pkl"
          $F || $F || curl -fsS "$SITE/data/forecast.json" -o site/public/data/forecast.json
      - run: python -I pipeline/update.py --out site/public/data/data.json --notes state/notes.json --forecast site/public/data/forecast.json
      - run: python -I pipeline/check.py site/public/data
      - run: cd site && npm ci && npx astro build
      - uses: actions/upload-pages-artifact@<sha>
        with: { path: site/dist }
      - name: Commit state
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add state/
          git diff --cached --quiet || (git commit -m "data: refresh" && git pull --rebase && git push)

  deploy:
    needs: build
    runs-on: ubuntu-latest
    permissions: { pages: write, id-token: write }
    environment: { name: github-pages, url: "${{ steps.d.outputs.page_url }}" }
    steps:
      - id: d
        uses: actions/deploy-pages@<sha>
```

`<sha>` stands for each action's full commit hash, filled in when the file is written. `SITE` is a repo variable holding the live site's URL.

| If this fails                                      | What happens                                                             |
| -------------------------------------------------- | ------------------------------------------------------------------------ |
| `notes.py` (a source down, a bad reply, API error) | old notes kept; run continues                                            |
| `forecast.py`, twice                               | the live `forecast.json` from the last good run is reused; run continues |
| `update.py`                                        | `build` fails; nothing deployed; GitHub emails you the log               |
| `check.py`                                         | same as above: the live page keeps its last good data                    |
| `deploy`                                           | live page unchanged; GitHub emails you                                   |

GitHub sends failed-run emails for a scheduled workflow to whoever last changed its cron line, so that should be you.

## The notes step

`notes.py` replaces steps 3 and 4 of today's Claude task. It calls Claude only for a source whose page text changed since the last run, so most runs make zero or one API call.

| Source                                                                                          | How it's read                        | Needs Claude                                                      |
| ----------------------------------------------------------------------------------------------- | ------------------------------------ | ----------------------------------------------------------------- |
| [NWAC mountain weather](https://nwac.us/mountain-weather-forecast/)                             | page text                            | yes, when a new forecast is issued                                |
| [Cliff Mass blog RSS](https://cliffmass.blogspot.com/feeds/posts/default?alt=rss)               | title, date and link parsed directly | only the one-line "local or broader context" note, for a new post |
| [Mount St. Helens Institute conditions](https://www.mshinstitute.org/current-conditions)        | page text                            | yes, when the page changes                                        |
| [WA State Parks: Marble Mountain](https://parks.wa.gov/find-sno-parks/marble-mountain-sno-park) | page text + grooming log             | yes, when the page changes                                        |
| [WA State Parks: Lone Butte](https://parks.wa.gov/find-sno-parks/lone-butte-sno-park)           | page text + grooming log             | yes, when the page changes                                        |

The Forest Service's Climbers Bivouac status stays where it is: `forecast.py` already reads it without Claude.

**For each source:**

1. Fetch it with a plain HTTP client and an honest User-Agent that includes a contact address. Pull the main text with BeautifulSoup and cut it to about 6,000 characters.
2. Hash the text and compare it with `state/source_hashes.json`. If the hash matches, keep the current note and move on.
3. If it changed, send one Messages API request: model from a `CLAUDE_MODEL` repo variable (default `claude-haiku-5-5`), temperature 0, about 600 output tokens, no tools. The prompt carries today's rules, for example NWAC in 2–3 sentences of its own words covering the southern volcanoes, West Slopes South, the Mt St Helens precipitation and snow numbers, snow levels and ridgeline winds, with the issue date and forecaster's name. The reply must fit a fixed JSON schema: `text`, `date`, `who`.
4. Validate the reply (see the key section). Replace the stored item only if the reply passes and its date is newer than the stored one. Keep the NWAC item first.
5. Write `forecasters.json` and `notes.json` in exactly today's shapes, with `checked_utc` set to now, so `forecast.py`, `update.py` and the page need no changes.

If Haiku's summaries read worse than today's, switch the variable to `claude-sonnet-5-5`; the cost section covers both. The first parallel-run days should also confirm that none of these sites blocks requests from GitHub's runners.

## Migration steps

The old page keeps running until the new one has matched it for a few days; nothing is switched off before that.

**1. Set up accounts (you, about 15 minutes)**

- [x] Create the public repo (for example `msh-snow`) with a README and nothing else. Done: `doredesign/msh-weather`.
- [x] Settings → Pages → Source: **GitHub Actions**. Not needed: the site is a Worker (ADR-0001), data goes through R2 (ADR-0007).
- [x] (`docs/One-time-setup.md`, step 3) Anthropic Console: create a workspace for this site, set its monthly spend limit, and create an API key in it. Done by Peter 2026-12-04; the notes job passes with it.
- [x] (`docs/One-time-setup.md`, step 4, which also makes the `r2` environment) Settings → Environments → new environment `notes`: add the key as secret `ANTHROPIC_API_KEY`, and limit deployment branches to `main`. Paste the key only into that form; never into a chat, file or commit. Done by Peter 2026-12-04; every refresh since run 47274643437 uses it.
- [x] (`docs/One-time-setup.md`, step 4) Settings → Variables: add `CLOUDFLARE_ACCOUNT_ID` and `CLAUDE_MODEL` (`claude-haiku-5-5`). `SITE` is not needed: the workflow names the live forecast's URL itself. Done by Peter 2026-12-04; the publish and notes jobs read them.

**2. Build the repo contents (Claude)**

- [x] Export from the artifact: `index.html`, `climo.json`, both scripts, and the current `forecast_log.json`, `forecasters.json` and notes as the starting `state/`.
- [x] Write `notes.py`, `check.py`, both requirements files (pinned, with hashes) and `refresh.yml` (actions pinned to SHAs). Done as `pipeline/` with `uv.lock` in place of requirements files (ADR-0009).
- [x] Port the page to Astro (pass 1) and compare screenshots with the current artifact at phone and desktop widths, light and dark.
- [x] Run the whole pipeline here once without the key (notes step skipped) to confirm the build. Proved 2026-12-03: forecast 13 min, update 6 s, check passed; same keys and types as the reference JSON.
- [x] Hand the files over (Peter commits and pushes): a zip you push yourself, or a pull request if you give a token limited to this one repo for that session. No token or key is ever written into the repo.

**3. First runs (you)**

- [x] Actions → refresh → **Run workflow**. Check that all three jobs pass and the site loads. Run 47274643437 (2026-12-04): notes, data and publish passed; both files read back from the bucket. The site loads once deployed.
- [x] Open the run log and confirm the key never appears (it should show as `***` at most). Checked: `***` only.
- [ ] ~~Let it run on schedule for 3–4 days next to the Claude task, comparing the two.~~ Dropped (Peter, 2026-12-04): no side-by-side run. Instead the first refresh started by the Worker's cron (plan 06) passes and the deployed page shows it; if it fails, fix it. Met 2026-12-04: run 47442013693, the first the cron started, passed and the live site serves its data (plan 06).

**4. Cut over**

- [x] Pause the Claude scheduled task "Mt. St. Helens Weather & Snow refresh" (pause, don't delete, so its history stays). Paused 2026-12-04 at 23:24 UTC (`trig_01NsoZqCwYojys51XchaaG22`, now `enabled: false`), before its next run at 12:52 UTC.
- [x] Replace the claude.ai artifact with a one-line page linking to the new site, or delete it. Replaced 2026-12-04 (Peter: point it to the new site): version `1796426766-1657` is a short page in the site's header look linking to msh-weather.nodecreek.com; the old data files stay in the artifact, unused, and its earlier versions stay in its history.
- [ ] Optional, later: Astro pass 2 (numbers baked in at build time), self-hosted fonts, a custom domain.

Until cutover, the Claude task still can't publish unless its prompt gets the interim fix discussed in chat.

## Cost and limits

Expected total: well under $1 a month, all of it Claude API usage. GitHub charges nothing for this setup.

| Item                          | Monthly cost | Why                                                                                                 |
| ----------------------------- | ------------ | --------------------------------------------------------------------------------------------------- |
| GitHub Actions                | $0           | standard runners are free and unlimited for public repos; doesn't touch your private-repo minutes   |
| GitHub Pages                  | $0           | free for public repos; the site is about 0.3 MB against a 1 GB site limit                           |
| Claude Haiku 5.5, typical     | about $0.02  | ~40 calls a month (NWAC daily, the others when they change), ~2,500 tokens in and ~300 out per call |
| Claude Haiku 5.5, worst case  | about $0.12  | all 5 sources changing on all 60 runs                                                               |
| Claude Sonnet 5.5, worst case | about $2.40  | the same worst case at Sonnet prices                                                                |

Prices used: Haiku 5.5 $0.10 in / $0.50 out per million tokens (prompts under 100K tokens); Sonnet 5.5 $2 / $10 ([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)). The token counts are estimates; the first week of runs will show the real figures in the Console.

**Limits to watch**

- **Inactivity pause:** GitHub disables scheduled workflows in a public repo after 60 days with no repo activity. The `state/` commits each run count as activity.
- **Late starts:** scheduled runs can start several minutes late, so the page may refresh at 5:00 rather than 4:52.
- **Repo size:** `forecast_log.json` grows by roughly 3 KB a day and is committed twice a day. Git compresses this well, but check the repo size after a month; if it grows fast, commit the log once a day instead.

## Decisions needed before starting

| Decision                             | Options                                                                  | Suggested                                      |
| ------------------------------------ | ------------------------------------------------------------------------ | ---------------------------------------------- |
| Repo owner and name                  | your personal account or an org; any name                                | personal, `msh-snow`                           |
| Web address                          | `<you>.github.io/msh-snow`, or a custom domain you own                   | start on github.io; add a domain any time      |
| How files reach the repo             | a zip you push, or a pull request using a token limited to this one repo | the zip; no token to manage                    |
| Notes model                          | Haiku 5.5 or Sonnet 5.5                                                  | Haiku first; switch if summaries read worse    |
| Astro pass 2                         | with the port, or after cutover                                          | after cutover, once pass 1 matches             |
| The claude.ai artifact after cutover | a one-line page linking to the new site, or delete it                    | the pointer page, for anyone with the old link |

## Sources

- [GitHub Actions pricing in 2026 (RunsOn)](https://runs-on.com/github-actions/pricing/)
- [GitHub Actions pricing changes 2026 (DEV Community)](https://dev.to/sengi_runners/github-actions-pricing-changes-2026-price-per-minute-the-self-hosted-runner-fee-and-cheaper-1jo5)
- [Claude API pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- [Cloudflare Workers limits](https://developers.cloudflare.com/workers/platform/limits)

## Log

- 2026-12-03: Imported from the Claude Doc. Hosting changed to a Cloudflare Worker at msh-weather.nodecreek.com, Tailwind for all styling, data licensing to be checked. Old page and scripts saved in `reference/artifact-2026-12-02/`. Next: pick a look from `mockups/look/`, answer how data reaches the Worker, then pass 1 of the port.
- 2026-12-03: Peter reviewed round 1 of the look; direction recorded as ADR-0003. Round 2 (`mockups/look-2/`) builds it with four phone menu variants.
- 2026-12-03: Peter reviewed round 2: bottom tabs for phones, snow depth above the forecasters, real mountain shapes from USGS data (ADR-0004). Round 3 (`mockups/look-3/`) tries three calmer headers.
- 2026-12-03: Peter picked the look: `mockups/look-3/1-two-numbers.html` (ADR-0006). Pass 1 of the port starts.
- 2026-12-03: Peter chose R2 for the data (ADR-0007); tasks added under "Data through R2". The Worker entry and wrangler change wait until the page port lands.
- 2026-12-03: Pass 1 of the Astro port built in the chosen look (`mockups/look-3/1-two-numbers.html`): `src/lib` (pure logic, every setting in `settings.ts`, 79 unit tests), `src/client` (fetches `data/*.json` at load, builds the DOM with createElement and textContent only), `src/components` and `src/layouts`, `src/styles/global.css` (one `@theme` block), the USGS skyline as `src/lib/mshSkyline.json` (`scripts/msh-skyline.py --json`), `public/data/climo.json`, and `e2e/page.spec.ts` (12 passing at phone, iPad and desktop on the reference data). `npm run verify`, `npx playwright test` and `npm run deploy:check` pass. Not yet: the snow depth chart's SNOTEL station picker, its scrolling 6-week view and the hover readouts on the two snow charts; the calibration chart in "How the estimate works"; a dark theme. The port task stays unticked until those land and the comparison with the artifact is done.
- 2026-12-03: Peter: keep following the phone's dark mode. Built: every color token that changes is `light-dark(light, dark)` in the one `@theme` block and `<html>` carries `scheme-light-dark`, so pages and charts switch with no per-element classes; the alpenglow header and the precipitation strip are the same in both. The freezing level line got its own token (`freezing`), since the header's `dusk` is too dark on a dark page. Browser test added (dark page, light text); `npm run verify`, `npx playwright test` (18), `npm run test:coverage` (with Peter's `src/client` exclusion) and `npm run deploy:check` pass. Left of the port gaps: the station picker and 6-week scroll, hover readouts on the snow charts, the calibration chart.
- 2026-12-03: Peter: "do the stuff that's left". Built: the snow chart's station picker, 6-week view and readouts, the calibration chart, a tap-readout fix (compared with the old page at phone and desktop, light and dark; differences in session 2026-12-03-03); the Worker serving `/data/*` from R2 (`src/worker.ts`, `src/lib/dataRoute.ts`) and `wrangler.jsonc`'s binding; `scripts/fill-local-bucket.mjs`; `pipeline/` (notes, check, the moved forecast and update scripts, ADR-0009), `state/`, `.github/workflows/refresh.yml` (notes, data, publish to R2); `docs/One-time-setup.md`. Checks: `npm run verify` (107 unit, 48 hook tests), the pipeline's checks (81 tests, 99% branch coverage), `npx playwright test` (32, 1 touch-only skip on desktop) and `npm run deploy:check` pass. Left: Peter's gate patch and one-time setup, the first run on GitHub, 3 to 4 days side by side with the Claude task, then cutover.
- 2026-12-03: Peter created the `msh-weather-data` bucket. "How the estimate works" has the old page's full text again (Peter's call). The first commit attempt failed in the pre-commit hook (Ruff linted the moved-unchanged scripts when named); fixed by a `force-exclude` patch for Peter, held by `pipeline/tests/test_commit_hook_paths.py`.
- 2026-12-03: Second commit failure traced (unstaged config, and Ruff's exclusions ignored from the repo root). `scripts/check-commit.mjs` added so a session sees the hook's result before printing a commit; `package.json` patch for Peter runs the hook's Ruff from `pipeline/`.
- 2026-12-04: Peter finished the one-time setup. First run on GitHub passed (forecast with all five sources and no errors, Marble 1.5 in, Lone Butte 2.1 in, state committed back, both files in the bucket); Cliff Mass's note was rejected for length, fixed by naming each limit in the request. Next: Peter deploys, then side-by-side days.
- 2026-12-04: Peter dropped the 3 to 4 day side-by-side run with the Claude task: "if this one works, I'll use it. if not, fix it." The cutover follows the first cron-started refresh that passes.
- 2026-12-04: The first cron-started refresh passed (run 47442013693, session 2026-12-04-09), which was the condition for cutover. Setup steps ticked from the runs that use them. Left: the cutover, both Peter's. The old Claude scheduled task is still running (its artifact was updated 22:56 UTC on 2026-12-04), and the old artifact is still up.
- 2026-12-04: Cutover done on Peter's word (session 2026-12-04-09): the old scheduled task is paused and the old artifact now points to the new site. Done; the optional later items stay open as ideas, not as part of this plan.
