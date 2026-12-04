# src/styles

`global.css`: Tailwind, and the look's theme tokens in one `@theme static` block (colors, fonts, the chart's draw and fade animations). No other hand-written CSS. `static` emits every token as a CSS variable, because the SVG charts name colors by variable (`src/lib/chartColors.ts`).

The page follows the phone's light or dark setting. A color that differs is written `light-dark(light, dark)` in its token, and `<html>` carries `scheme-light-dark` (`src/layouts/BaseLayout.astro`), so no element needs a `dark:` class. The alpenglow header and the mountain chart's precipitation strip are dark in both and keep one value. To see the dark page headless: `node scripts/screenshot.mjs <url> <out-prefix> dark`.
