---
id: ADR-0009
title: The pipeline is one strict Python package; the old scripts move in unchanged; the refresh runs as notes, data, publish
status: proposed
date: 2026-12-03
decision-makers: [peter]
topics: [pipeline, testing, architecture]
---

## Context

Plan 01 moves the old page's `forecast.py` and `update.py` (about 1,200 lines) into the repo and adds `notes.py` and `check.py`. The draft Python checks (Q-0004) are strict: basedpyright "all", Ruff with every rule and Part 2's complexity ceilings, 90% branch coverage. The old scripts pass none of that, and CLAUDE.md puts the estimate math behind a plan.

## Options

1. **Move the old scripts unchanged and exclude exactly those two files from the strict checks;** everything new passes them in full. Refactor the two later, under golden-output tests.
2. Rewrite both scripts to pass the checks now. Risks changing the forecast and estimate math with nothing to compare against.
3. Loosen the checks for the whole pipeline.

## Outcome

Option 1, by the session building it after Peter said "do the stuff that's left". The two files differ from `reference/artifact-2026-12-02/tools/` only in the User-Agent, the 10 s grib filter spacing (docs/Data-sources.md), the download folder and the usage lines; `pipeline/pyproject.toml` names them in a commented exclusion.

Alongside it:

- **Three jobs:** `notes` (environment `notes`, the only job with the Claude key, on one step), `data` (forecast, estimate, checks, commits `state/`), `publish` (environment `r2`, the only job with the R2 key pair, on one step).
- **Dependencies:** uv installs from `pipeline/uv.lock` with every hash checked, through `astral-sh/setup-uv` (the one action not from GitHub, pinned to a commit). The notes job installs only anthropic and beautifulsoup4, with no cache.
- **Claude's reply** is `{text, date}`. The source's name and link come from settings, never from the model. The request sends no temperature, because Haiku 5.5 refuses sampling parameters; it uses `effort: "low"` instead.

## Consequences

The forecast and estimate match the old page exactly, and new code is held to the full checks from the start. The two excluded files are the pipeline's weak spot until they are refactored; revisit once a few weeks of real runs give golden outputs to test against.
