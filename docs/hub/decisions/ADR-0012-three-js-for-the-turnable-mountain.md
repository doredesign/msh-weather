---
id: ADR-0012
title: The turnable mountain is drawn with three.js, loaded only when the 3D view starts
status: accepted
date: 2026-12-04
decision-makers: [peter]
topics: [ui, architecture]
---

## Context

Plan 03 turns the header's still satellite view (ADR-0011) into a 3D view the reader can turn and zoom, with routes drawn on it. It needs a textured mesh, an edge fade, gestures that leave vertical swipes to the page, and lines that keep their width on screen at any zoom. Plan 02 had left interactive 3D out until the still proved worth it; Peter's ask settles that.

## Options

1. **three.js, imported only when the 3D view starts,** with our own gestures in place of its OrbitControls (which takes every touch). One new dependency, and a script the page does not load until the header needs it.
2. **Hand-written WebGL2.** No dependency, but our own matrices, mipmaps, resizing, context loss handling and wide lines, a few hundred lines to own and test.

## Outcome

Option 1, Peter, 2026-12-04 (Q-0006). It handles the parts most likely to go wrong by hand.

## Consequences

`package.json` is a gate file, so Peter applies the dependency patch before plan 03 stage C. The script's size is measured and reported then. The still image stays as first paint and fallback, so a browser without WebGL loses nothing it has today.
