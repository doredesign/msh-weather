# src/assets

Images a component imports, which Astro fingerprints and copies into the build.

- `stations/relief-light.webp`, `stations/relief-dark.webp`: the shaded relief under "Snow at the stations" (plan 14), for the light and the dark page. Made by `scripts/stations-ground.py` from USGS 3DEP elevation (public domain; credited in the footer), with `src/lib/stationsGround.json`, which holds the same frame's skyline and where each station and sno-park sits in it. The three belong together: run the script again when the mountain's config gains or moves a station or sno-park, and commit all three.

```sh
cd /Users/peter/personal/msh-weather && uv run --project pipeline python scripts/stations-ground.py
```
