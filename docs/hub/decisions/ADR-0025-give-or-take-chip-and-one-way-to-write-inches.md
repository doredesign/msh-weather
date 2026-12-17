---
id: ADR-0025
title: The info mark is the give or take chip, and the page writes inches one way
status: accepted
date: 2026-12-16
decision-makers: [peter]
topics: [ui, estimate]
---

## Context

Plan 09 stage C showed three info marks beside the estimate (`mockups/estimate-info/`). Looking at them, Peter found the panel's wording mixed two ways of writing inches: the source's own words quoted with an inch mark inside the quote ("about 8" of snow"), next to "point to 1.6 in less", where "in" can read as a preposition. He asked for one way across the page.

## Options

1. **A circled "i" after the number**, with a popover.
2. **"Why 6 in?"**, a text link that opens the panel in the page.
3. **The give or take as the mark**: a "± 8 in" chip beside the verdict, a bottom sheet on phones and a popover wider up.

For inches: keep quoting sources and normalize their marks, or never quote them and give the number read.

## Outcome

Option 3 (Peter, 2026-12-16). For inches, the rule in the Vocabulary (`docs/hub/README.md`, "Inches on the page"): digits and "in" everywhere, never an inch mark, "inches" spelled out only without a number, a change as "up 9 in" or "down 1.6 in", and a source's wording of a depth never quoted: the page gives the number read and links the source. The page already wrote inches this way everywhere but the new panel, so only the panel changed.

## Consequences

The give or take stops being a bare number and becomes the way into how the estimate was worked out. Untrusted text from the sources no longer reaches the page at all. `src/lib/estimateBasis.test.ts` holds the panel to the rule; other copy follows it by the Vocabulary.
