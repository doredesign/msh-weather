# src/styles

`global.css`: Tailwind, and the look's theme tokens in one `@theme static` block (colors, fonts, the chart's draw and fade animations). No other hand-written CSS. `static` emits every token as a CSS variable, because the SVG charts name colors by variable (`src/lib/chartColors.ts`).
