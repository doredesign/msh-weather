---
id: Q-0022
title: Should one of Peter's own measurements be left out of fitting as timing unsure, like a report?
status: answered
ask: [peter]
raised: 2026-12-17
topics: [estimate]
answered: 2026-12-17
answer: "No. A measurement's time is known, so it is never timing unsure; it is scored against the formula at its hour. Settled by Claude after Peter asked why it was a question at all (session 2026-12-17-03)."
---

Plan 10's scorecard marks a pair timing unsure when the formula moved more than the depth's rounding range across the readings around its date, because a report's date may be when a page was edited, not when anyone looked. It applies that rule to Peter's observations too (`mountains/mt-st-helens/observations.json`), whose range is only 2 in. His 2026-12-16 measurement (6 in at noon, snow falling) will likely be marked timing unsure once the 2026-12-17 reading is in: still listed in the scorecard, but left out of the numbers a retune would fit.

The other way: an observation's time is known, so it is never timing unsure; it is compared with the formula interpolated to its hour, or with the reading before it. **In use until it is answered: the same rule as reports.** Changing it is a few lines in `score_pairs.py`.

**Answer (2026-12-17).** It should not have been a question: the timing rule exists because a report's date is unreliable, and a measurement's is not. Each observation now carries its hour (`observations.json`'s `time`, now required), and is scored against the formula at that hour, interpolated between the reading at midnight starting its date and the one at midnight ending it (Q-0021 settled which is which). It is never timing unsure; a station glitch on either reading still leaves it out. Carried forward, it meets the formula at its hour at both ends. The Dec 16 measurement (6 in at noon) will be scored once the Dec 16 readings are in a refresh's data. Tests in `pipeline/tests/test_score_pairs.py`.
