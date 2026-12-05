---
id: Q-0018
title: Which data lives in R2 and which in git, now that each mountain brings its own ground data?
status: answered
ask: [peter]
raised: 2026-12-04
topics: [architecture, hosting, pipeline]
answered: 2026-12-04
answer: Ground data moves to R2 under each mountain's id; test fixtures stay in git (Peter, 2026-12-04). Built as plan 08 stage B2. ADR-0022.
---

Peter, 2026-12-04: "why do we keep committing data to the repo? seems like the data would be better in R2, right?" His lean: data belongs in R2, not the repo.

What git holds today (measured 2026-12-04):

- **Built-once ground data, about 6.9 MB:** St. Helens' 10 m elevation for the satellite step (`pipeline/terrain/`, 5.7 MB), the 3D view's heightmap and routes (`public/terrain/`, 0.9 MB), past seasons (`public/data/climo.json`, 0.2 MB). Each new mountain adds its own (Rainier's grid is larger than St. Helens'), and every rebuild adds another full copy to git's history for good.
- **Test fixtures, about 1 MB:** recorded responses the tests replay (`pipeline/tests/fixtures/`, `scripts/fixtures/`).
- The live refresh data (data.json, forecast.json, the satellite images, the state) is already in R2 only (ADR-0007, ADR-0016).

Proposal:

- **Ground data moves to R2**, under each mountain's id, like the refresh data: the Worker serves the 3D view's files from the bucket, the satellite job downloads the elevation as the state job does, and the setup script writes the files for Peter to upload (a `wrangler r2` command he runs). Do it in plan 08 before Hood's terrain is made, so no second mountain's ground ever lands in git.
- **Test fixtures stay in git.** The tests run with no network and no keys (the commit hook, a fresh checkout), and a change to the code and to what it is tested against land in one commit. In R2 they would need a token to run the tests and could drift from the code. They get smaller instead: the setup script's 37 small files become one gzipped file.
