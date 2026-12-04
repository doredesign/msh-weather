---
id: ADR-0006
title: The page takes round 3's variant 1, "Two numbers", as its look
status: accepted
date: 2026-12-03
decision-makers: [peter]
topics: [ui]
---

## Context

Three rounds of look mockups (ADR-0003, ADR-0005). Round 3 (`mockups/look-3/`) offered three headers on one page.

## Options

1. Two numbers: no headline, each sno-park's depth and verdict, then the mountain.
2. One sentence carrying both depths.
3. Mountain first, with small readouts in the sky.

## Outcome

Option 1, `mockups/look-3/1-two-numbers.html`, is the look the Astro port matches: its colors, type, header, section order per season, bottom tabs on phones, scroll spy menu on desktop, and the skyline elevation picker (`mockups/look-3/skyline-preview.html` approved the same day).

## Consequences

Its tokens become the Tailwind theme. Pass 1 of plan 01 can start.
