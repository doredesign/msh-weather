---
id: ADR-0024
title: The details of reading, judging, logging and showing reported depths, as plan 09 built them
status: proposed
date: 2026-12-16
decision-makers: [claude]
topics: [estimate, pipeline, ui, testing]
---

## Context

ADR-0023 set the rule. Building it (plan 09, session 2026-12-16-02) needed calls the plan left open. Each is reversible.

## Options

Each call below names the other option it passed over.

## Outcome

- **One report per source.** Each source's newest report within 30 days (`REPORT_LIST_DAYS`) is judged; a source's own newer report supersedes its older one. The other option: judge every report in the log. Statuses: `used`, `older` (a newer usable report won), `too_old`, `no_formula`, `changed`.
- **The word table is small.** "a foot" 12, "a foot and a half" 18, "half a foot" 6, "an inch" 1, and number words one to twelve before inches or feet. Refused: vague amounts ("a few inches", "a couple of inches"), ranges, bounds ("over a foot"), new snow, more than one amount in a sentence, anything over 240 in. The Institute's reading counts for the sno-park its sentence names, and none if it names neither or both.
- **The phrase** is the amount with its qualifier and up to five words after it, at most 60 characters, checked for plain characters before it is stored. The page quotes it in full in curly quotes, with the depth read after it. The other option: the plan's hand-shortened phrases, which would mean cutting untrusted text by pattern.
- **The estimate log's projection rows carry the NWS gridpoint day** (snow, precipitation, mean temperature) that `update.py`'s projection actually runs on, not the middle forecast the plan's decision 6 named.
- **The goldens stay as they were.** The data.json golden test drops `basis` and `reported_depths` and compares the rest byte for byte; a second test checks a usable report takes over the number, verdict and projection. The other option: make the goldens again with the new fields.
- **Reported depths on the season chart are rings** (sheet fill, ink outline, the size of the today dot), one key entry for both sources, the source named in the readout. The other option: the calibration chart's filled dot, which cannot be told apart from the today dot on the line.
- **Chart readout values never wrap**, on every chart, so "2 in" stays on one line beside a long label.
- **msh-check warns, never fails,** when a report sits more than twice the typical error from the formula on its day (`report_gap.py`).

## Consequences

The blurb and the log are easy to read back against the rule. If a source starts posting several depths a week, or a better phrase window is wanted, each call above changes in one place (`report_settings.py`, `park_depth.py`, `src/lib/estimateBasis.ts`).
