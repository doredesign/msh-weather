---
id: Q-0006
title: Should the turnable mountain be drawn with three.js, loaded only when it starts, or with hand-written WebGL?
status: answered
ask: [peter]
raised: 2026-12-04
topics: [ui, architecture]
answered: 2026-12-04
answer: three.js, loaded only when the 3D view starts (ADR-0012).
---

Plan 03, decision 1. The header's mountain becomes a 3D view the reader can turn and zoom, with routes drawn on it. It needs a textured mesh, an edge fade, our own gesture handling (so a vertical swipe always scrolls the page), and lines that keep the same width on screen at any zoom.

What it touches: one new dependency (`package.json` is a gate file, so Peter applies the patch), the size of the script a reader downloads for the header, and how much drawing code this repo owns and has to test.

Proposal: three.js, imported only when the 3D view starts, so the page's first load is unchanged, and without its OrbitControls (we write the gestures either way). It handles mipmaps, context loss, resizing and wide lines, which are the parts most likely to go wrong by hand. Hand-written WebGL2 means no dependency but a few hundred lines of drawing code of our own, and constant-width lines alone are a small project. The size of three.js in this build is unmeasured; stage C measures and reports it. Stage A's prototype is plain HTML in `mockups/`, so it can try three.js without installing anything.
