---
id: Q-0015
title: How close must a SNOTEL station be for the page to call its depth measured at the base?
status: answered
ask: [peter]
raised: 2026-12-04
topics: [estimate, ui]
answered: 2026-12-04
answer: Within 1 mile and 500 ft, as the setup script has it (AT_BASE_MAX_MILES, AT_BASE_MAX_GAP_FT). Inside both, the page calls the depth measured at the base; otherwise it names the station and the gap. Timberline names Mt Hood Test Site, 559 ft lower.
---

ADR-0018 settled when the nearest station may be shown for a base without one. It did not say when a station counts as being at the base, in which case the page shows its depth as the base's measured depth, with no "station 560 ft lower" line.

The setup script (plan 08, stage C) uses within 1 mile and within 500 ft, a first guess. Under it, Timberline on Hood is a nearest-station base, not a measured one: Mt Hood Test Site is 0.7 mi away but 559 ft lower. Paradise on Rainier would be measured (its station is at the base).

Options:

- **1 mile and 500 ft** (as built): Timberline shows "Mt Hood Test Site, 560 ft lower, 0.7 mi away".
- **1 mile and 600 ft:** Timberline counts as measured.
- **No "at the base" class:** every base without a fitted estimate names its station and the gap, however small.

Proposal: the third. It is the most honest wording, costs one short line, and removes a threshold nobody has a source for.
