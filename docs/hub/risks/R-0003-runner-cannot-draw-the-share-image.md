---
id: R-0003
title: The GitHub runner's headless Chromium may not draw WebGL, so no share image is made
status: open
likelihood: medium
impact: low
topics: [pipeline, ui]
mitigation: SwiftShader is switched on by flag; the share page fails rather than publishing a sky with no mountain, and the live image stays
---

Plan 07. The runner has no GPU, and Chrome no longer falls back to software WebGL on its own. The `share` job passes `--use-angle=swiftshader --enable-unsafe-swiftshader`, which drew the same picture as the GPU in Chrome on this Mac (2026-12-04), but nobody has run it on a runner yet.

How it would show: the `share` job's "Make the share image" step fails with "this browser has no WebGL 2" or a timeout, the run stays green, and `share.jpg` is never published, so links show no picture. If so, the fallback Peter kept in Q-0009 is one image made by hand on this Mac and committed to `public/`.
