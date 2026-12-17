---
id: R-0005
title: A retune learns the noise in reported depths instead of a real pattern
status: open
likelihood: medium
impact: medium
topics: [estimate, data-sources]
mitigation: Plan 10's rules for rounding, rough dates, echoed stations and glitches, retune minimums, and adopting new math only if it wins on days it was not fitted to
---

Reported depths are rounded ("about 8 inches", "a foot"), dated when a page was edited rather than when someone looked, few (one or two a week), and possibly read from the June Lake station (Q-0020; assumed measured until known otherwise, Peter 2026-12-16). SNOTEL depth sensors spike and get corrected later. A refit on a handful of such pairs could move the formula or the projection toward noise and make the page worse while looking better on paper.

It would show up as a retune that beats the old math on the days it was fitted to and loses on newer ones, or a bias that flips sign from one month to the next. Plan 10 holds each retune to minimum amounts of data and a backtest on held-out days; if a retune made it through and the next month's scorecard got worse, the retune is reverted by its own plan.
