---
id: ADR-0022
title: Each mountain's ground data lives in the R2 bucket, not git; test fixtures stay in git
status: accepted
date: 2026-12-04
decision-makers: [peter]
topics: [architecture, hosting, pipeline, testing]
---

## Context

Q-0018. Git held about 7 MB of St. Helens' ground data, made once by scripts and remade only by hand: the satellite step's 10 m elevation (5.7 MB), the 3D view's heightmap and routes (0.9 MB) and past seasons (0.2 MB). Every new mountain would add its own, and every rebuild another full copy to git's history. Peter: "seems like the data would be better in R2". Asked about test fixtures, he agreed they are not the data he meant.

## Options

1. **Keep the ground data in git.** Simple, but the repo grows with each mountain and each rebuild.
2. **Move it to the R2 bucket** the refresh data already lives in, under each mountain's id.
3. **Move the test fixtures too.** The tests would need network and a key to run, and code and its fixtures could no longer land in one commit.

## Outcome

Option 2 (Peter, 2026-12-04), built as plan 08's stage B2:

- Bucket keys: `ground/<id>/elevation-10m.*` (never served), `terrain/<id>/{terrain.json,heightmap.u16,routes.json}` (the Worker serves them at the same path), and `climo.json` (served at `/data/climo.json`).
- The scripts that make them write into `r2/`, a gitignored folder mirroring the bucket's keys; `src/scripts/ground/uploadGround.ts` checks the 3D view's files (`src/lib/terrainChecks.ts`) and uploads them. Peter runs it.
- The refresh's state job, the only job with an R2 key, downloads the elevation for the satellite job; the share job takes the terrain and past seasons from the live site.
- Test fixtures stay in git. The tests draw a made-up mountain (`e2e/fixtures/terrain/`, about 52 KB) instead of the real terrain.

## Consequences

- A new mountain's ground never enters git. The files already committed stay in git's history; rewriting history for 7 MB is not worth it.
- Order matters once: upload, then deploy (the Worker serves `/terrain/` from the bucket), then commit (which removes the files and changes the refresh). Later uploads of a remade file need no deploy.
- Local viewing needs the files in `public/`: `npx tsx src/scripts/ground/fetchGround.ts` copies them from `r2/` or the live site, no key needed.
