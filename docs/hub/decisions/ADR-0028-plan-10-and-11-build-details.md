---
id: ADR-0028
title: Build details for the scorecard and the parts, decided by the session
status: proposed
date: 2026-12-17
decision-makers: [claude]
topics: [pipeline, estimate, architecture]
---

## Context

Building plans 10 and 11 (ADR-0026, ADR-0027) left choices the plans did not settle. Each is reversible in a few lines.

## Options

Each choice below names the other way.

## Outcome

The scorecard (plan 10):

1. Its actuals are this refresh's own `data.json` series (the stations' daily readings fetched from NRCS that run, and the formula over them), so `msh-score` fetches nothing. Other way: refetch the readings itself.
2. "Typical miss" is the mean absolute miss, the measure behind the config's `typical_error_in`. Other way: root mean square.
3. Rounding half widths: 3 in for an amount in words or feet, 2 in for inches, 1 in for Peter's measurements. Spike 12 in. Echo flag at 75% of at least 5 reports. Winter is November through April. Other way: widths as a share of the depth.
4. `scorecard.json` is state the refresh rebuilds whole, downloaded when there and never required (`DERIVED_STATE_FILES` in `refresh.yml`), so the first run needs no seeding. Other way: in `STATE_FILES`, seeded by hand.
5. Settings in `score_settings.py`, since `settings.py` is at its length limit.
6. (2026-12-17, later.) A station's daily reading dated d is the depth at midnight ending d (measured, Q-0021), so a projection row dated d is scored against the reading dated d; a lead day counts the refresh's own date as 1. Peter's measurements carry their hour and meet the formula at it, never timing unsure (Q-0022). Other way, for the second: the same timing rule as reports.

The parts (plan 11):

6. Published under `parts/` (`parts/estimate.json`, `parts/forecast.json`, `parts/notes.json`, `parts/bivouac.json`), beside today's `data.json` and `forecast.json` until the page reads them; the satellite view keeps `satellite.json`, whose `made_utc` stands for `refreshed_utc`.
7. The NWS gridpoint forecast at each sno-park stays in the estimate part: `update.py` fetches it in the same pass and builds the projection from it, so a forecast that fell back to the live file does not hold back fresh NWS days. Other way: in the forecast part, as plan 11's starting point had it. **Peter approved this with the workflow draft on 2026-12-17.**
8. The notes part comes from the state's notes files, and is held when neither was checked within `PART_STALE_AFTER` of the estimate; no workflow flag is needed. Other way: read only the two outputs, which would hold the notes on every forecast fallback.
9. A failed fetch of the Bivouac page writes `access: {}`, not a null, so the deployed page keeps loading (decision 6 of ADR-0027). The reader moved into `bivouac.py`, under the strict checks, with the old patterns unchanged so the goldens keep their bytes.
10. The refresh watch gives the satellite view a week's grace before it counts as held, since cloudy weeks keep the old view; and a GitHub answer it cannot read becomes the email's news (R-0002). Sender `refresh@msh-weather.nodecreek.com`, so the sending domain's DMARC record lands on the subdomain, not on nodecreek.com.

## Consequences

Each is listed for Peter to accept or reverse. Item 1 ties the scorecard to `data.json`'s series fields; when plan 11's parts replace `data.json`, `score_inputs.read_readings` follows them into the estimate part.

The freshness stamps (plan 11, stage F; session 2026-12-17-03):

12. Peter picked layout 4, "with the satellite line" (`mockups/freshness/4-with-the-satellite-line.html`). A part held back keeps its stamp however old it is, with one exception: the forecast part is hidden once it is more than `FORECAST_HIDE_AFTER` (2 days) older than the newest part, since a forecast that old misleads more than it helps. Other way: keep every part with its stamp, however old; or hide every part after a few days.
13. (Stage E and F's build.) With the forecast part missing, unreadable or hidden, the whole 7-day section shows one line in its place, its NWS days included, though those come from the estimate. Other way: draw the NWS days alone. The satellite view is not counted in the stamps (it has its own dated line); a section fed by two held parts shows the newer of their times; the Bivouac held with the forecast is named as the forecast. `FORECAST_HIDE_AFTER_MS` lives in `src/lib/dataParts.ts`, since `settings.ts` is at its length limit. The page uses `zod/mini` (about 12 KB gzipped added) rather than full zod (about 92 KB).
14. (Peter asked for a test from the deployed Worker, not a local run.) The Worker answers `POST /refresh-watch/test` when it carries the key in the secret `WATCH_TEST_TOKEN`; `scripts/test-watch-email.sh` stores a fresh random key, asks, and deletes the secret however it ends, so between tests the path is the site's ordinary 404, as it is to any request without the key. The keys are compared by their SHA-256 digests. The test always emails, listing each part's time, GitHub's answer and what the watch itself would send. Other way: send through Email Sending's REST API with a new Cloudflare API token, which tests the domain and the address but not the Worker's binding or its secrets.
