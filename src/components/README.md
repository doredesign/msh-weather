# src/components

The page's sections as Astro components, in the chosen look (`mockups/look-3/1-two-numbers.html`, ADR-0006). Each renders its static words, credits and links at build time and leaves empty containers, by id, for `src/client` to fill with this run's numbers. Sections carry `id="sec-<key>"` and `data-sec`; their order per season is `SECTION_ORDER` in `src/lib/seasonView.ts`.

`SectionTitle`, `ParkToggle`, `Disclosure` and `MoreItem` are the repeated pieces. Styling is Tailwind classes only.
