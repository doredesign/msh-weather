# src/components

The page's sections as Astro components, in the chosen look (`mockups/look-3/1-two-numbers.html`, ADR-0006). Each renders its static words, credits and links at build time and leaves empty containers, by id, for `src/client` to fill with this run's numbers. Sections carry `id="sec-<key>"` and `data-sec`; their order per season is `SECTION_ORDER` in `src/lib/seasonView.ts`.

`SectionTitle`, `Disclosure` and `MoreItem` are the repeated pieces. `ParkHeader` is the header of a sno-park's own page (Lone Butte, plan 04); `MountainControls` is the main header's sky bar for the 3D satellite view (routes, zoom, back to the start; plan 03), hidden until the view starts, and its route swatches set the lines' colors; `MoreSection` takes the page's sno-park and shows its own estimate method and links. Each page is about one sno-park, so there is no sno-park switch. Styling is Tailwind classes only.
