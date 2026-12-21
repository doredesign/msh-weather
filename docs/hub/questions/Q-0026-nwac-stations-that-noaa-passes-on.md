---
id: Q-0026
title: Should we tell NOAA, and ask NWAC, before using the NWAC network's stations that api.weather.gov passes on?
status: open
ask: [peter]
raised: 2026-12-20
topics: [data-sources, licensing, forecast]
---

Nothing on Mount St. Helens reports numbers above 4,450 ft, so plan 13 cannot score or correct the summit forecast against the mountain. The nearest high measurements are NWAC network stations: Camp Muir on Rainier (10,110 ft, about 80 km away; temperature and wind) and, for Mount Hood, the ski area stations up to 7,300 ft (Meadows Cascade Express, Timberline Magic Mile and five more). They reach api.weather.gov, which we already use, marked as coming from MesoWest and NWAC (read 2026-12-20).

What the terms say, as read on 2026-12-20:

- NWAC's terms cover nwac.us only, and forbid automated reading of it (ADR-0002). We would not touch nwac.us.
- NOAA's MADIS, the feed behind api.weather.gov, lists NWAC's stations as "Public - Full distribution", and also says: "The mesonet data providers request that users not redistribute or place the data on web pages without notifying NOAA", and that such a page should name the source and carry a disclaimer (https://madis.ncep.noaa.gov/madis_restrictions.shtml).

So scoring against them in the pipeline, with nothing shown, looks allowed; showing a reading on the page asks for a notice to NOAA first. Both asks are emails only Peter can send. Recommended: add one line about these stations to the email plan 12 already drafts for NWAC (`plans/drafts/12-permission-email.md`, Q-0024), and send NOAA's notice only when a plan wants a reading on the page. This matters more for Mount Hood (plan 08's pilot) than for Mount St. Helens.

Default until answered: these stations are not fetched.
