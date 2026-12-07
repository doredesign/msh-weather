---
id: ADR-0023
title: A base's snow, the written sources and the ground each have one block in the mountain's config
status: proposed
date: 2026-12-05
decision-makers: [claude]
topics: [architecture, estimate, notes, pipeline]
---

## Context

Plan 08, stages B and C. Three things were still Mount St. Helens' alone in code: the written sources Claude summarizes and their briefs (`settings.py`), the satellite view's center, grid and viewpoint (`satellite_settings.py`), and a sno-park that could only have a fitted estimate, so Hood's Timberline (nearest station, ADR-0018) had no way to be written down. Peter asked for the shape to change once, in Python and TypeScript together.

## Options

1. **Each park gains optional fields** (`estimate`, `measured_station`, `nearest_station`). Small change, but a park could claim two at once, or none by mistake.
2. **Each park has one `snow` block with a `kind`:** `estimate` (the fitted formulas, unchanged), `measured` (a station at the base, Q-0015), `nearest_station` (ADR-0018) or `none`. Only one can be written.
3. For the sources: keep the briefs in code with the mountain's name filled in, or **move each source whole into the config**, its brief included.

## Outcome

Option 2 for the snow, and each source whole in the config:

- `parks[].snow.kind` is one of the four; the readers refuse anything else and any station a park names that the config lacks.
- `notes` lists the sources. Each says who its note is for with `note_for`, a park's key or `forecasters`, instead of the old file and list pair that allowed impossible combinations. The rules every request starts with stay in `settings.py` (`SUMMARY_RULES`), the same for every mountain but its name, which comes from the config.
- `ground` holds the fitted center, the grid's half width, the views' radius and the header view (viewpoint, eye height, half width). The still's pixel size and sampling stay in `satellite_settings.py`, the same for all.

The move changed nothing: the golden tests pass unchanged, a fixture written before the move pins every source's system prompt byte for byte, and a test pins the satellite view to the old settings.

## Consequences

- A new mountain's sources are config, not code; each still needs its `docs/Data-sources.md` row first.
- The refresh works out only `estimate` today; a park of another kind fails loudly naming the park (`park_estimate.fitted_estimate`) until stage D builds the other three.
- The setup script's `--check` is where ADR-0018's and Q-0015's distances are checked, since it holds those limits; the config readers check only that the named station exists.
