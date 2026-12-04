---
id: Q-0013
title: Where a new mountain's base has no station and no past depth readings, what does the page show for the snow there?
status: answered
ask: [peter]
raised: 2026-12-04
topics: [estimate, ui]
answered: 2026-12-04
answer: The nearest SNOTEL station, only when it is within 10 miles, within 1,000 ft of the base (500 ft for Washington and Oregon Cascade bases below 4,000 ft) and on the same side of the mountain (bearing from the summit within 60 degrees). Otherwise no snow number. ADR-0018.
---

Marble Mountain needs an estimate because no station sits at the sno-park; its formula is fitted to 33 sno-park depths from The Columbian (2013 to 2017), and its typical error comes from that fit. Other bases differ, and the setup script sorts each into one of three cases (plan 08):

1. **A station at the base:** show its measured depth, no estimate. Paradise on Rainier has a SNOTEL station of its own (#679, 5,150 ft, checked 2026-12-04). Hood's Mt Hood Test Site station (#651, about 5,370 ft) is near Timberline; how near is for the script to measure.
2. **No station, but past depth readings we may use:** fit an estimate with `scripts/fit-estimate.py`, as was done for Marble Mountain.
3. **Neither:** this question. Cold Springs on Adams has no station that a search found; Shasta's stations near Bunny Flat belong to the Mount Shasta Avalanche Center, whose terms are not yet read.

For case 3 the options are:

- **No estimate:** the nearest SNOTEL stations' measured depths, named, with their elevations and 7-day projections.
- **A rough estimate** from nearby stations by elevation, labeled rough, with no typical error. Breaks "formulas, not guesses" in spirit.
- **Hold the mountain back** until readings are found.

Proposal: no estimate, the nearest stations instead.
