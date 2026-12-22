---
id: ADR-0033
title: An outage keeps the last good estimate; no other source stands in for NRCS
status: accepted
date: 2026-12-21
decision-makers: [peter]
topics: [estimate, pipeline, data-sources]
---

## Context

The estimate came from NRCS's station readings, with NOAA NOHRSC's copy of them as the fallback when NRCS failed or had no recent depth for a station. On 2026-12-21 NRCS timed out, NOHRSC held 172 in for Spencer Meadow where NRCS had 27, and the page showed 84.7 in at Lone Butte. NRCS's readings give 29.3 (R-0009).

Peter, the same day: "outages should at worst leave what was there before. or mark as faded or something or otherwise indicate it's out of date."

## Options

1. **NRCS alone; with it down, hold the estimate part.** The last good estimate stays and the page says how old it is, as it already does for any held part (ADR-0027). A long outage leaves an old estimate.
2. **Keep NOHRSC and check its readings.** It carries no water in the snow to check a depth against, so any rule would be a guess at how far off is too far.

## Outcome

Option 1.

- `msh-update` asks NRCS up to three times, then writes no `data.json` and exits 1. It does the same when NRCS answers but sends too little for a sno-park's formulas.
- A station NRCS has no recent depth for counts as missing, and the formula made for that case is used (for example "Spencer Meadow only"). Nothing fills it in.
- The workflow goes on: the forecast, notes and Bivouac parts still publish. The estimate log and scorecard get no entry for that refresh.
- The page needed no change: the header, the words under the mountain and the tags on the sections the estimate feeds say when it last updated.

## Consequences

- When a station is silent the estimate leans on fewer stations, with the wider typical error the config gives that case.
- A wrong depth sent by NRCS itself still gets through (R-0009).
- `nohrsc_id` in the mountains' configs is now read by nothing in the refresh, and the footer still credits NOHRSC. Both can go in a cleanup.
