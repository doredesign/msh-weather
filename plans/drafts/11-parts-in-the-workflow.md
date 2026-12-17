# Plan 11, stage A: the parts in the refresh workflow (draft for Peter)

This is the workflow and Worker half of plan 11's stage A, written down to be shown before it is built (CLAUDE.md, Scope: the refresh workflow and the Worker). **Peter approved it as drafted on 2026-12-17, and it is built** (session 2026-12-17-03): the header comments, the `PARTS` list, the msh-parts step, the `data` artifact, the publish loop and `dataRoute.ts` with its tests. Stage E has since landed, so the share job's step is built too and the msh-parts step's `continue-on-error` is off. The pipeline half is built and tested: `msh-parts` (`pipeline/src/pipeline/parts.py`, settings in `parts_settings.py`, tests in `tests/test_parts.py`). Its entry point needs one line in `pipeline/pyproject.toml` (`msh-parts = "pipeline.parts:main"`), a gate change, patched separately.

## What msh-parts does

`msh-parts out --state state` reads this run's `out/data.json` and `out/forecast.json`, and the notes this run used (`state/notes.json` and `state/forecasters.json`), and writes `out/parts/<part>.json` for each part this refresh produced. A part it could not produce is not written, and any older copy of it in the folder is removed, so the folder holds exactly this run's parts. The log names each part written and each part held, with why.

## The split

Every top-level field moves whole, under its own name, so the page's code reads the same names it reads today, one level down in a different file. The table lives in `parts_settings.py` (`DATA_FIELD_PART`, `FORECAST_FIELD_PART`, and the two dropped lists); a field in neither table nor dropped fails the split, so a new field is never left out without a word.

| Part      | Fields                                                                                                                                                          | From          | `refreshed_utc`                    |
| --------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | ---------------------------------- |
| estimate  | `stations`, `parks` (each sno-park's estimate, series, NWS gridpoint forecast and periods, projection, range, basis, reported depths); `forecast_refreshed_utc` | data.json     | data.json's `generated_utc`        |
| forecast  | `runs`, `labels`, `nws`, `mountain`, `stations`, `parks`, `afd` (null when forecast.py could not fetch it)                                                      | forecast.json | forecast.json's `generated_utc`    |
| bivouac   | `access`                                                                                                                                                        | forecast.json | forecast.json's `generated_utc`    |
| notes     | `reports` (state/notes.json as it is), `forecasters` (state/forecasters.json as it is)                                                                          | the state     | the newer of the two `checked_utc` |
| satellite | unchanged: `satellite.json` and its images, published by the satellite job                                                                                      | msh-satellite | `made_utc`, as since plan 02       |

Dropped, each with its reason:

- data.json `generated_utc` and forecast.json `generated_utc`: they become each part's `refreshed_utc`.
- data.json `notes` (and `notes_error`, written only when update.py could not read the notes) and forecast.json `forecasters`: copies of the two state files, which the notes part takes as they are. Taking them from the state, not from forecast.json, matters when the forecast falls back to the live file: its `forecasters` are then last run's, while the notes job may have refreshed them this run.
- forecast.json `errors`: raw error text for the run's log. The page reads which models ran from `runs`. msh-parts quotes it in the log when it holds the Bivouac part.

Two calls in the split differ from the plan's starting point, and are for Peter to confirm or reverse:

1. **The NWS gridpoint forecast for each sno-park (its days and its written periods) stays in the estimate part**, not the forecast part. update.py fetches it in the same pass as the estimate and builds the projection from those very days. In the forecast part, a run whose forecast.py fell back to the live file would hold this run's fresh NWS days back with the models, and the seven day section would show last run's NWS days beside a projection built from this run's. The other way: move `parks.<key>.forecast` into the forecast part as the plan suggested, so the whole seven day table carries one time, at the cost of fresh NWS data held back whenever the models fail.
2. **Fields the page does not read stay in their part** (forecast.json's `nws` and `stations`, each station's NWS forecast and coordinates in data.json), so the split loses nothing and plan 11 stage H's typed producers can write exactly these parts. The other way: drop them, which makes each part and its contract smaller.

## How today's fallbacks carry over

Each is a rule in `parts.py` with a test on the goldens.

- **The estimate is always written.** It is the refresh's own clock: every other part is measured against data.json's `generated_utc`. If update.py fails, the data job fails and nothing is published, as today. (Publishing the forecast, notes and Bivouac parts without an estimate would need msh-parts to run without data.json and to take its clock from elsewhere; left out, and worth its own small change once the parts are live.)
- **The forecast's retry, then the live file.** No new signal is needed: a forecast.json more than `PART_STALE_AFTER` (2 hours) older than data.json came from the live site, so neither the forecast part nor the Bivouac part is written and the live ones stay. A forecast made on the retry is minutes old and is written. A run started by hand within 2 hours of the last one that falls back would write the live forecast again with its own old `refreshed_utc`: the same bytes as the live part, so harmless. A forecast newer than the estimate cannot happen in one job and fails the split.
- **The estimate's projection ranges.** update.py builds them from forecast.json's model ranges whichever way forecast.json came, so the estimate part records that forecast's `generated_utc` as `forecast_refreshed_utc`. It equals the `refreshed_utc` of the forecast part the page holds in both cases (this run's, or the live one, which last run wrote from that same file). The page gives a number built from both (the projection range) the older of the estimate's `refreshed_utc` and `forecast_refreshed_utc` (decision 7).
- **No Bivouac status.** forecast.py leaves `access` out, or (with the other session's stage D change in `forecast.py`) writes it empty, when the Forest Service's page could not be fetched. Then no Bivouac part; the forecast part is still written.
- **No forecast discussion.** forecast.py leaves `afd` out when the NWS discussion could not be fetched. The forecast part is still written with `afd: null`, meaning "could not be fetched this run", and the log says so. Stage B's contract names that null; today's page requires `afd` and would fail on it (a second case like R-0006 for stage E).
- **The notes job failing.** The files do say it, so no workflow flag is needed. `msh-notes` sets each notes file's `checked_utc` to the run's time whenever it read at least one of that file's sources, changed or not. If the notes job failed before its upload, the data job uses the downloaded notes; if `msh-notes` itself failed before writing (no key, every source down), its artifact holds the downloaded files unchanged. Either way both `checked_utc` are from an earlier refresh, about ten hours older than data.json, and the notes part is not written. When the notes step ran, its `checked_utc` is a few minutes older than data.json and the part is written. One source failing while another is read still counts as refreshed (plan 11, "Freshness within a part").
- **Reported depths.** A failed `msh-reports` keeps the downloaded log; the estimate still runs and its part is written. Each reported depth carries its own date.
- **The satellite view.** Unchanged.

## refresh.yml, proposed changes

Against the file as it stands (including the other session's uncommitted scorecard lines, which this does not touch).

### Header comment

In the `data` job's paragraph, after "adds this run to the estimate log,":

```yaml
#            splits this run's data into the published parts (plan 11:
#            each part it could not produce, such as a forecast taken from the
#            live site, is left out, and its live copy stays),
```

In the `publish` paragraph, replace "Uploads data.json and forecast.json," with:

```yaml
#            ... Uploads data.json and forecast.json, each part under parts/
#            that this run produced (logging each one held back),
```

### data job: a step after "Add this run to the estimate log"

```yaml
- name: Split into the published parts
  # Plan 11, stage A. Writes out/parts/<part>.json for each part this
  # run produced and logs each one held back. Until the page reads the
  # parts, a failure here must not stop data.json and forecast.json
  # from publishing; the parts are then simply not uploaded this run.
  continue-on-error: true
  run: uv run --project pipeline --no-sync msh-parts out --state state
```

It runs before "Sanity checks", so stage C's `msh-check` can check each part. The `continue-on-error` comes off when the page reads the parts (stage E), since msh-parts then fails only on a field in no part or an impossible time, both of which should stop the run.

### data job: the `data` artifact carries the parts

```yaml
- uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
  with:
    name: data
    path: |
      out/data.json
      out/forecast.json
      out/parts/
    if-no-files-found: error
    retention-days: 5
```

upload-artifact keeps paths below their common folder (`out/`), so downloading the artifact into `out` gives back `out/parts/<part>.json`.

### publish job: upload each part, log each one held

In "Upload to R2", after `upload forecast.json application/json`:

```sh
          # Plan 11: each part this run produced, under parts/. A part
          # msh-parts held back is not in out/parts/, so its live copy stays.
          for part in estimate forecast notes bivouac; do
            if [ -f "out/parts/$part.json" ]; then
              upload "parts/$part.json" application/json
            else
              echo "::warning::held the $part part this run; the live one stays (see the data job's 'Split into the published parts' step)"
            fi
          done
```

`upload` already takes a path under `out/` and writes the same key in the bucket, so `parts/estimate.json` lands at `parts/estimate.json`, beside `data.json`. The list of parts gains one env line at the top, `PARTS: estimate forecast notes bivouac`, beside `STATE_FILES`, so the loop reads `for part in $PARTS`. Stage C adds the contract check: only parts that passed are in `out/parts/`, and a run where every part is held fails before this step.

### share job

No change while the page reads data.json and forecast.json: it builds from the `data` artifact as now. When the page reads the parts (stage E), the share job takes each held part from the live site, as it does the satellite view, in a step after "Take this run's satellite view":

```yaml
- name: Or the live part, for each part this run held back
  # The share page reads every part; a held part's live copy is what
  # the page shows too.
  continue-on-error: true
  run: |
    mkdir -p out/parts
    for part in $PARTS; do
      [ -f "out/parts/$part.json" ] && continue
      curl -fsS -A "$USER_AGENT" "$SITE_DATA_URL/parts/$part.json" -o "out/parts/$part.json"
      echo "took the live parts/$part.json"
    done
```

`scripts/share-image.mjs` already answers `/data/<name>` from the run's folder by joining the name, so `/data/parts/estimate.json` reads `out/parts/estimate.json` with no change.

### Later, once the page reads the parts

data.json and forecast.json keep publishing until then (plan 11, decision 6). When they stop, the forecast's fallback can no longer fetch the live forecast.json, and update.py still needs one for its ranges. Recommendation: the publish job also uploads this run's forecast.json to `state/forecast.json` (private, not served), and the fallback copies that file instead of fetching from the site. That is a change to the state's file list and the state job's "missing file fails the run" rule, so it waits for its own review.

## dataRoute.ts, proposed

`PUBLISHED_FILES` gains the four new part files, taken from the page's settings (`src/lib/dataParts.ts`, made by another session with the same ids and names):

```ts
import { PART, PART_FILE } from "./dataParts";

export const PUBLISHED_FILES: ReadonlySet<string> = new Set([
  DATA_FILE.DATA,
  DATA_FILE.FORECAST,
  DATA_FILE.SATELLITE,
  PART_FILE[PART.ESTIMATE],
  PART_FILE[PART.FORECAST],
  PART_FILE[PART.NOTES],
  PART_FILE[PART.BIVOUAC],
  SATELLITE_IMAGE_FILE,
  SATELLITE_MAP_FILE.LARGE,
  SATELLITE_MAP_FILE.SMALL,
  SHARE_IMAGE.FILE,
  DATA_FILE.CLIMO,
]);
```

`dataFile` already takes everything after `/data/` as the name, so `/data/parts/estimate.json` is answered from the key `parts/estimate.json` with no other change. Tests in `dataRoute.test.ts`: each part is served from its key with the data cache time; `/data/parts/other.json` and `/data/parts/` are 404s; `/data/parts/../state/notes.json` (which the URL parser turns into `/data/state/notes.json`) is a 404 and never asks the bucket for a state file.

No change to `src/worker.ts` or `wrangler.jsonc` in stage A: `/data/*` already runs the Worker first.

## Order of the changes

1. Peter applies the pyproject patch adding `msh-parts`.
2. The workflow and dataRoute changes above, in one commit; deploy the Worker by hand before or after, either way (an unserved part is only a 404 nobody asks for yet).
3. The first refresh after that publishes the parts beside the old files; check the run log names four parts written, and that `/data/parts/estimate.json` answers.
4. Stage B onward reads them.
