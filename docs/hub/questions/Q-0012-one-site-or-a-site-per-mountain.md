---
id: Q-0012
title: With more mountains, is it one site with a page per mountain, or a site per mountain?
status: answered
ask: [peter]
raised: 2026-12-04
topics: [architecture, hosting, ui]
answered: 2026-12-04
answer: One site, a page per mountain, at /peak/<mountain> (for example /peak/mt-st-helens). Peter is considering terraforecast.com as its name. ADR-0017.
---

Plan 08 adds Rainier, Hood, Adams, Shasta and others. Either way it is one codebase, one Worker, one refresh workflow and one bucket (plan 08, decision 1); this question settles only the addresses and the name, but those reach into the page links, the share image, the bucket keys and the Worker's routes.

1. **One site, a page per mountain** (for example `<new-name>.nodecreek.com/hood`), with `msh-weather.nodecreek.com` forwarding to the St. Helens page. A reader can move between mountains; one name to remember; one place to add a mountain picker. Needs a new name that is not about one mountain.
2. **A subdomain per mountain** (`hood-weather.nodecreek.com`), all served by the same Worker, which reads the mountain from the host name. Each mountain feels like its own site and `msh-weather` keeps its name; moving between mountains is a link in the footer. Each new mountain needs a DNS record and a route Peter adds.

Proposal: option 1. Most people who climb one of these climb several, and one site makes the mountain picker the natural way in. The name is Peter's.
