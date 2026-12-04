---
id: Q-0009
title: Should the share image be made by each refresh, from the real 3D view in headless Chrome in GitHub Actions, or once by hand?
status: answered
ask: [peter]
raised: 2026-12-04
topics: [architecture, pipeline, ui]
answered: 2026-12-04
answer: Made by each refresh, from the real 3D view in headless Chrome in GitHub Actions, "for now" (Peter). The one-time image made by hand stays the fallback if the job proves not worth it.
---

Plan 07. A link to the site shows no picture today. Proposed: a new `share` job in the refresh workflow builds the site, opens a 1200 by 630 page with the real 3D view in headless Chromium, screenshots it, and publishes `share.jpg` beside the satellite images, so the preview shows the mountain and the estimate as of the last refresh. It adds a Node install and a browser to the workflow, and whether WebGL draws in the runner without a GPU is unverified until the first run.

The cheaper option: one image made once on this Mac from the 3D view and committed to `public/`, with no numbers on it and a snow cover that never changes. Rejected: a Python render in the satellite step (a second renderer to keep in step with three.js) and Cloudflare Browser Rendering (no documented WebGL support, a community report of no GPU, 10 minutes a day on the free plan). Nothing is built until this is answered.
