// Builds the plan 03 stage A pages: the fitted center, fade and blur side by
// side, four layouts for where the zoom, reset and routes controls sit, and the
// opening view from closer cameras (framing.json, from framing.py).
// Every page is the header of the chosen look (ADR-0006) with the 3D mountain
// (mountain.js) in the still's place (still.png: the Dec 3 test render,
// ../satellite-test/render.png, cut to the published still's 1600 x 302 by dropping
// its top 132 rows of sky), the "Try it" strip, and tall page content
// below so scrolling can be tested. Run: node mockups/turn-the-mountain/build.mjs
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const THREE_URL = "https://cdn.jsdelivr.net/npm/three@0.187.0/build/three.module.js";
const terrain = JSON.parse(readFileSync(join(here, "terrain.json"), "utf8"));

const DATE_LINE = "From the Dec 2 satellite pass. Some lower slopes are from November, the last time they were clear.";
const CREDIT_LINE = "Contains modified Copernicus Sentinel data 2026. Elevation: U.S. Geological Survey 3DEP.";
const STILL_ALT = "Mount St. Helens from the south-southeast, from the latest clear satellite images";

const head = (title) => `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <title>${title}</title>
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link
      href="https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600;9..40,700&family=Raleway:wght@500;700;800&display=swap"
      rel="stylesheet"
    />
    <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
    <style type="text/tailwindcss">
      @theme {
        --color-snow: #f3f7fa;
        --color-sheet: #ffffff;
        --color-ice: #e4f1f6;
        --color-line: #d3e0e8;
        --color-ink: #0d1b2a;
        --color-ink-soft: #33475a;
        --color-mute: #4d5f70;
        --color-cyan: #22d3ee;
        --color-cyan-dim: #0e7490;
        --color-rose: #ff3860;
        --color-night: #1c1842;
        --color-indigo: #2d2670;
        --color-dusk: #5a3a8c;
        --color-glow: #b4628e;
        --color-peach: #f3b2a8;
        --color-sun: #e8a400;
        --color-precip-mix: #c9a0dc;
        --font-display: "Raleway", ui-sans-serif, system-ui, sans-serif;
        --font-body: "DM Sans", ui-sans-serif, system-ui, sans-serif;
      }
      @layer base {
        html {
          font-family: var(--font-body);
          background: var(--color-snow);
          color: var(--color-ink);
        }
        :focus-visible {
          outline: 2px solid var(--color-cyan-dim);
          outline-offset: 3px;
          border-radius: 4px;
        }
        header :focus-visible {
          outline-color: #ffffff;
        }
      }
    </style>
    <script type="importmap">
      { "imports": { "three": "${THREE_URL}" } }
    </script>
  </head>`;

const ICON = {
  plus: `<svg viewBox="0 0 20 20" class="size-5" aria-hidden="true"><path d="M10 4v12M4 10h12" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" fill="none"/></svg>`,
  minus: `<svg viewBox="0 0 20 20" class="size-5" aria-hidden="true"><path d="M4 10h12" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" fill="none"/></svg>`,
  reset: `<svg viewBox="0 0 20 20" class="size-5" aria-hidden="true"><path d="M4.5 8.5a6 6 0 1 1 .8 5.2M4.5 3.8v4.7h4.7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>`,
  routes: `<svg viewBox="0 0 20 20" class="size-5" aria-hidden="true"><path d="M5 16.5c3-1 1.5-4.5 4.5-5.5s4-3 2.5-6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-dasharray="0.1 3.2" fill="none"/><circle cx="5" cy="16.5" r="1.8" fill="currentColor"/><circle cx="12" cy="4.5" r="1.8" fill="currentColor"/></svg>`,
};

// The routes switch's layers (plan 03, decision 6), drawn from the Forest
// Service lines in routes.json (routes.py). The keys match LAYER in mountain.js.
const routes = JSON.parse(readFileSync(join(here, "routes.json"), "utf8"));
const LAYER = { CLIMBING: "climbing", LOOWIT: "loowit", ROADS: "roads", TRAILS: "trails", SNOW: "snow" };
const SEASON = { WINTER: "winter", CLIMBING: "climbing" };
const LAYERS = [
  [
    LAYER.CLIMBING,
    "Climbing routes",
    "Monitor Ridge, and the Worm Flows up Swift Creek Trail (above treeline not drawn yet)",
    "bg-rose",
  ],
  [LAYER.LOOWIT, "Loowit Trail", "Round the mountain", "bg-cyan"],
  [LAYER.SNOW, "Ski and snowmobile trails", "Marble Mountain's ski loops, Sasquatch, June Lake, and the groomed snowmobile routes", "bg-white"],
  [LAYER.ROADS, "Roads", "Forest roads 83, 830 and 8123", "bg-sun"],
  [LAYER.TRAILS, "Other trails", "Ape Canyon, Blue Lake, Butte Camp, Castle Lake, June Lake, Kalama, Plains of Abraham, Sheep Canyon, Smith Creek, Toutle, Truman and others", "bg-precip-mix"],
];
const routesPanel = (place) => `<div data-part="routes" hidden class="absolute z-20 w-72 rounded-xl bg-sheet p-4 text-ink shadow-lg ring-1 ring-line ${place}">
            <p class="font-display text-sm font-bold">Show on the mountain</p>
            <ul class="mt-2 space-y-1">
              ${LAYERS.map(
                ([layer, name, note, swatch]) => `<li><label class="flex cursor-pointer items-start gap-3 rounded-lg px-1 py-1.5 hover:bg-ice">
                <input type="checkbox" data-layer="${layer}" class="mt-1 size-4 shrink-0 accent-cyan-dim" />
                <span class="mt-1.5 h-1.5 w-6 shrink-0 rounded-full ring-2 ring-ink/70 ${swatch}"></span>
                <span><span class="block text-sm font-medium">${name}</span><span class="block text-xs text-mute">${note}</span></span>
              </label></li>`,
              ).join("\n              ")}
            </ul>
          </div>`;

// Buttons on the page's snow (the mountain's faded foot): the page's sheet style.
const SHEET_ICON = "grid size-10 place-items-center text-ink-soft hover:bg-ice hover:text-ink";
const SHEET_BOX = "overflow-hidden rounded-xl bg-sheet/95 shadow-sm ring-1 ring-line";
const SHEET_ROUTES = `inline-flex h-10 items-center gap-2 rounded-xl bg-sheet/95 px-3.5 text-sm font-medium text-ink-soft shadow-sm ring-1 ring-line hover:bg-ice hover:text-ink aria-expanded:bg-ink aria-expanded:text-white`;
// Buttons in the sky: the header's own pill group (the season switch).
const SKY_GROUP = "flex items-center rounded-full bg-night/50 p-1 text-sm ring-1 ring-white/20 backdrop-blur-sm"; // darker than the season switch, since on phones it sits on the snow
const SKY_ICON = "grid size-9 place-items-center rounded-full text-white/85 hover:bg-white/15 hover:text-white";
const SKY_ROUTES = "inline-flex h-9 items-center gap-2 rounded-full px-3.5 text-white/85 hover:text-white aria-expanded:bg-white aria-expanded:text-night";

const zoomButtons = (cls) => `<button type="button" data-action="zoom-in" class="${cls}" aria-label="Zoom in" title="Zoom in">${ICON.plus}</button>
            <button type="button" data-action="zoom-out" class="${cls}" aria-label="Zoom out" title="Zoom out">${ICON.minus}</button>
            <button type="button" data-action="reset" class="${cls}" aria-label="Back to the start view" title="Back to the start view">${ICON.reset}</button>`;
const routesButton = (cls) => `<button type="button" data-action="routes" aria-expanded="false" class="${cls}">${ICON.routes}<span>Routes</span></button>`;

const LAYOUTS = {
  corner: {
    slot: `<div class="absolute right-3 bottom-6 z-10 flex items-end gap-2 sm:right-8 sm:bottom-12 sm:flex-col">
          ${routesButton(SHEET_ROUTES)}
          <div class="${SHEET_BOX} flex divide-x divide-line sm:flex-col sm:divide-x-0 sm:divide-y">
            ${zoomButtons(SHEET_ICON)}
          </div>
          ${routesPanel("right-0 bottom-full mb-2")}
        </div>`,
    caption: "",
  },
  sky: {
    slot: `<div class="absolute top-2 right-3 z-10 sm:right-8">
          <div class="${SKY_GROUP}">
            ${routesButton(SKY_ROUTES)}
            <span class="mx-1 h-5 w-px bg-white/20"></span>
            ${zoomButtons(SKY_ICON)}
          </div>
          ${routesPanel("right-0 top-full mt-2")}
        </div>`,
    caption: "",
  },
  caption: {
    slot: "",
    caption: `<div class="relative flex shrink-0 items-center gap-1 text-ink-soft">
            ${routesButton("inline-flex h-10 items-center gap-2 rounded-lg px-3 text-sm font-medium hover:bg-ice hover:text-ink aria-expanded:bg-ice aria-expanded:text-ink")}
            <span class="mx-1 h-5 w-px bg-line"></span>
            ${zoomButtons("grid size-10 place-items-center rounded-lg hover:bg-ice hover:text-ink")}
            ${routesPanel("right-0 top-full mt-1")}
          </div>`,
  },
  split: {
    slot: `<div class="absolute bottom-8 left-3 z-10 sm:bottom-12 sm:left-8">
          ${routesButton(SHEET_ROUTES)}
          ${routesPanel("left-0 bottom-full mb-2")}
        </div>
        <div class="absolute right-3 bottom-8 z-10 flex sm:right-8 sm:bottom-12">
          <div class="${SHEET_BOX} flex divide-x divide-line">
            ${zoomButtons(SHEET_ICON)}
          </div>
        </div>`,
    caption: "",
  },
};

// The mountain's box: still-sized (1600:302, the header's minimum height on
// phones), with the 3D canvas reaching up behind the readouts for headroom.
// The canvas's top fades out, so ground that a steep tilt lifts past it thins
// into the sky instead of ending in a straight line.
const TOP_FADE = "[mask-image:linear-gradient(to_bottom,transparent,black_22%)]";
const mountainBox = ({ edge, slot = "", extraClass = "mt-6 sm:mt-5", hostHeight = `h-[160%] ${TOP_FADE}` }) => `<div data-part="slot" class="relative ${extraClass} aspect-[1600/302] min-h-[9rem] w-full"${edge ? ` data-edge="${edge}"` : ""}>
        <div class="absolute inset-x-0 top-[66%] bottom-0 bg-snow"></div>
        <div data-part="mountain" class="absolute inset-x-0 bottom-0 ${hostHeight} opacity-0 transition-opacity duration-500"></div>
        <img data-part="still" src="still.png" alt="${STILL_ALT}" class="pointer-events-none absolute inset-0 h-full w-full object-cover object-bottom transition-opacity duration-500" />
        <div class="pointer-events-none absolute inset-x-0 bottom-0 h-[48%] bg-[linear-gradient(to_bottom,transparent,var(--color-snow)_52%)]"></div>
        ${slot}
      </div>`;

const GRADIENT =
  "bg-[linear-gradient(180deg,var(--color-night)_0%,var(--color-indigo)_40%,var(--color-dusk)_76%,var(--color-glow)_91%,var(--color-peach)_100%)]";

// The season switch's pill, as in SiteHeader.astro.
const PILL =
  "rounded-full px-3.5 py-1.5 whitespace-nowrap text-white/85 hover:text-white aria-pressed:bg-white aria-pressed:text-night aria-pressed:hover:text-night focus-visible:outline-white";

const readout = (label, value, unit, note) => `<div>
            <p class="text-sm text-white/75">${label}</p>
            <p class="mt-1 font-display text-5xl font-extrabold tracking-tight tabular-nums sm:text-6xl">${value}<span class="ml-1 text-2xl font-bold text-white/80">${unit}</span></p>
            <p class="mt-1 text-xs text-white/65">${note}</p>
          </div>`;

const header = (layout) => `<header data-mountain data-part="header" class="relative ${GRADIENT} text-white">
      <div class="pointer-events-none relative z-10 mx-auto max-w-[78rem] px-5 sm:px-8 [&_button]:pointer-events-auto [&_p]:pointer-events-auto">
        <div class="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 pt-5">
          <h1 class="font-display text-lg font-extrabold tracking-tight">Mount St. Helens <span class="font-medium text-white/75">snow and weather</span></h1>
          <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
            <p class="text-xs text-white/70 tabular-nums">Updated 5:10 am</p>
            <div class="flex rounded-full bg-white/10 p-1 text-sm ring-1 ring-white/15" role="group" aria-label="Show the page for">
              <button type="button" data-season="${SEASON.WINTER}" aria-pressed="true" class="${PILL}">Winter</button>
              <button type="button" data-season="${SEASON.CLIMBING}" aria-pressed="false" class="${PILL}">Climbing</button>
            </div>
          </div>
        </div>
        <div class="grid max-w-[44rem] grid-cols-2 gap-x-6 pt-20 sm:gap-x-20 sm:pt-32">
          ${readout("Snow at Marble Mountain", "41", "in", "Estimated from nearby stations")}
          ${readout("New snow by Sunday", "6", "in", "At the sno-park")}
        </div>
      </div>
      <figure>
        ${mountainBox({ slot: layout.slot })}
        <figcaption class="relative -mt-5 bg-snow lg:-mt-8">
          <div class="mx-auto flex max-w-[78rem] flex-wrap items-start justify-between gap-x-6 gap-y-2 px-5 pt-1 text-mute sm:px-8">
            <div>
              <p class="text-sm leading-snug">${DATE_LINE}</p>
              <p class="mt-0.5 text-xs leading-snug">${CREDIT_LINE}</p>
              <p data-part="routes-credit" hidden class="mt-0.5 text-xs leading-snug">${routes.credit}.</p>
            </div>
            ${layout.caption}
          </div>
        </figcaption>
      </figure>
    </header>`;

const radio = (name, value, label, checked) => `<label class="cursor-pointer">
            <input type="radio" name="${name}" value="${value}" class="peer sr-only"${checked ? " checked" : ""} />
            <span class="block rounded-full px-3 py-1.5 text-sm text-ink-soft peer-checked:bg-ink peer-checked:text-white peer-focus-visible:outline-2 peer-focus-visible:outline-cyan-dim">${label}</span>
          </label>`;

const tryStrip = () => `<section class="mx-auto mt-6 max-w-[78rem] px-5 sm:px-8" aria-label="Try it">
      <div class="rounded-2xl bg-sheet p-4 ring-1 ring-line sm:p-5">
        <p class="font-display text-base font-bold">Try it</p>
        <p class="mt-1 max-w-prose text-sm text-ink-soft">Drag sideways to turn it. Swipe up and down on it to scroll the page. Pinch, or Ctrl or Cmd with the scroll wheel, to zoom. On a computer, drag up and down to tilt; on a phone, drag up and down with two fingers.</p>
        <div class="mt-3 flex flex-wrap items-center gap-x-6 gap-y-3">
          <div class="flex items-center gap-2">
            <span class="text-sm text-mute">Two finger tilt</span>
            <div class="flex rounded-full bg-ice p-1" role="radiogroup" aria-label="Two finger tilt">
              ${radio("tilt", "on", "On", true)}
              ${radio("tilt", "off", "Off", false)}
            </div>
          </div>
          <label class="flex cursor-pointer items-center gap-2 text-sm text-ink-soft">
            <input type="checkbox" name="still" class="size-4 accent-cyan-dim" /> Lay today's still over it
          </label>
        </div>
        <p data-part="view" class="mt-3 text-sm text-mute tabular-nums" aria-live="off">Loading the 3D view</p>
      </div>
    </section>`;

const FILLER_SECTIONS = [
  ["Snow depth this season", "The season so far at both sno-parks, estimated from the SNOTEL stations around them."],
  ["Weather on the mountain", "Temperature, wind and what falls, from the sno-park to the summit, for the next seven days."],
  ["Seven days at the sno-park", "Each day's high and low, snow or rain, and wind."],
  ["What the forecasters say", "The Weather Service's discussion and the avalanche center's notes, in a sentence or two each."],
];
const filler = () => `<main class="mx-auto max-w-[78rem] px-5 pb-24 sm:px-8">
      ${FILLER_SECTIONS.map(
        ([title, text]) => `<section class="border-t border-line py-12 first:border-t-0">
        <h2 class="font-display text-2xl font-extrabold tracking-tight">${title}</h2>
        <p class="mt-2 max-w-prose text-ink-soft">${text}</p>
        <div class="mt-6 grid h-72 place-items-center rounded-2xl bg-line/40 p-6 text-center text-sm text-mute ring-1 ring-line">Stand-in for a page section, here so you can test scrolling past the mountain.</div>
      </section>`,
      ).join("\n      ")}
    </main>`;

const startScript = `<script type="module">
      import { startPage } from "./page.js";
      startPage();
    </script>`;

const layoutPage = (title, layout) => `${head(title)}
  <body class="min-h-screen">
    ${header(layout)}
    ${tryStrip()}
    ${filler()}
    ${startScript}
  </body>
</html>
`;

// Page 2 opens tilted and seen from the north, where the far edge of the
// ground shows; from the opening view it is hidden behind the mountain.
const EDGE_VIEW = { heading: 20, tilt: 12 };
const edgeColumn = (edge, label, note) => `<div data-mountain data-part="header" class="relative overflow-hidden rounded-2xl ${GRADIENT} pt-28 text-white sm:pt-36" data-edge="${edge}" data-start-heading="${EDGE_VIEW.heading}" data-start-tilt="${EDGE_VIEW.tilt}">
          <p class="absolute top-4 left-4 z-10 font-display text-lg font-bold">${label}</p>
          <p class="absolute top-11 left-4 z-10 max-w-[22rem] text-sm text-white/75">${note}</p>
          ${mountainBox({ edge, extraClass: "" })}
          <div class="min-h-6 bg-snow px-4 pb-2"><p data-part="routes-credit" hidden class="text-xs text-mute">${routes.credit}.</p></div>
        </div>`;

const edgesPage = () => `${head("Turn the mountain: fade and blur")}
  <body class="min-h-screen">
    <header class="mx-auto max-w-[96rem] px-5 pt-6 sm:px-8">
      <h1 class="font-display text-2xl font-extrabold tracking-tight">Fade or blur at the edge of the ground</h1>
      <p class="mt-1 max-w-prose text-ink-soft">The same view three ways. At the opening view the three look the same, because the far edge of the ground is hidden behind the mountain, so this page opens seen from the north and tilted down, where the edge shows. Turning or zooming one turns them all.</p>
      <div class="mt-3 flex flex-wrap gap-2">
        <button type="button" data-action="reset" class="inline-flex h-10 items-center gap-2 rounded-xl bg-sheet px-3.5 text-sm font-medium text-ink-soft ring-1 ring-line hover:bg-ice hover:text-ink">${ICON.reset}<span>Back to the view from the north</span></button>
        <button type="button" data-action="opening" class="inline-flex h-10 items-center gap-2 rounded-xl bg-sheet px-3.5 text-sm font-medium text-ink-soft ring-1 ring-line hover:bg-ice hover:text-ink"><span>The opening view</span></button>
      </div>
    </header>
    <div class="mx-auto grid max-w-[96rem] gap-4 px-5 pt-6 sm:px-8 lg:grid-cols-2">
      ${edgeColumn("fade", "Fade", "The ground thins into the sky over the last 1.5 km, and far ground takes on a little of the sky's color.")}
      ${edgeColumn("blur", "Blur", "The ground goes soft over the last 1.5 km, but still ends against the sky.")}
    </div>
    <div class="mx-auto max-w-[96rem] px-5 pt-4 sm:px-8">
      ${edgeColumn("both", "Both", "The fade with the blur in the same band.")}
    </div>
    <section class="mx-auto mt-6 max-w-[96rem] px-5 sm:px-8"><p data-part="view" class="text-sm text-mute tabular-nums">Loading the 3D view</p></section>
    ${filler()}
    ${startScript}
  </body>
</html>
`;

const framing = JSON.parse(readFileSync(join(here, "framing.json"), "utf8"));

const distanceRow = (camera, index) => {
  const today = index === 0;
  const front = camera.front_outside_pct;
  const verdict =
    front >= 1
      ? `Ground outside the circle sits in front of the mountain in ${front}% of the frame (${camera.front_outside_above_fade_pct}% above the faded foot): the silhouettes stay.`
      : front > 0
        ? `Almost none: ${front}% of the frame, a speck at the very bottom, under the faded foot.`
        : "None: every bit of ground in the frame is inside the circle.";
  return `<section class="border-t border-line py-8">
        <h2 class="font-display text-xl font-extrabold tracking-tight">${camera.distance_km.toFixed(0)} km out${today ? ", today's still" : ""}</h2>
        <p class="mt-1 text-sm text-ink-soft tabular-nums">Eye ${camera.eye_m.toLocaleString("en-US")} m (ground under it ${camera.ground_under_m.toLocaleString("en-US")} m), ${camera.wide_deg.toFixed(0)} degrees wide. ${verdict}</p>
        <div class="mt-4 grid items-start gap-4 lg:grid-cols-[3fr_2fr]">
          <div data-camera="${index}" data-part="header" class="relative overflow-hidden rounded-2xl ${GRADIENT} pt-16 text-white">
            ${mountainBox({ extraClass: "", hostHeight: "h-full" })}
            <div class="h-4 bg-snow"></div>
          </div>
          <figure>
            <img src="${camera.xray}" alt="What each part of the ${camera.distance_km.toFixed(0)} km frame sees first" class="block w-full rounded-lg bg-night" />
            <figcaption class="mt-1 text-xs text-mute">What each part of the frame sees first, with all the ground drawn.</figcaption>
          </figure>
        </div>
      </section>`;
};

const distancePage = () => `${head("Turn the mountain: camera distance")}
  <body class="min-h-screen">
    <main class="mx-auto max-w-[96rem] px-5 py-8 sm:px-8">
      <h1 class="font-display text-2xl font-extrabold tracking-tight">Closer camera, wider view</h1>
      <p class="mt-2 max-w-prose text-ink-soft">
        The still's white hill shapes along its foot are ground outside the 9 km circle, between the camera and the mountain, left out of the drawing so the page shows through.
        Here the opening view moves in along the same line, south-southeast of the mountain's center, with the view widened so the mountain spans about the same width. Each is drawn in 3D with a hard edge, as the still is.
      </p>
      <p class="mt-2 max-w-prose text-ink-soft">
        The cost of coming closer: the cone looks steeper and its lower slopes and the near foothills grow, because nearer ground is magnified more than the far rim. At 60 and 70 degrees wide the sides also stretch.
      </p>
      <ul class="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm">
        <li class="flex items-center gap-2"><span class="size-3 rounded-sm bg-[#cdd6de]"></span>Ground inside the circle</li>
        <li class="flex items-center gap-2"><span class="size-3 rounded-sm bg-rose"></span>Ground outside it, in front of the mountain (the silhouettes)</li>
        <li class="flex items-center gap-2"><span class="size-3 rounded-sm bg-sun"></span>Ground outside it, behind</li>
        <li class="flex items-center gap-2"><span class="size-3 rounded-sm bg-night"></span>Sky</li>
      </ul>
      <section class="py-8">
        <h2 class="font-display text-xl font-extrabold tracking-tight">Today's still, as published</h2>
        <p class="mt-1 text-sm text-ink-soft">The Dec 3 test render, for comparison with the 3D drawing of the same view below.</p>
        <div class="mt-4 lg:w-3/5">
          <div class="relative overflow-hidden rounded-2xl ${GRADIENT} pt-16">
            <div class="relative aspect-[1600/302] min-h-[9rem] w-full">
              <div class="absolute inset-x-0 top-[66%] bottom-0 bg-snow"></div>
              <img src="still.png" alt="${STILL_ALT}" class="absolute inset-0 h-full w-full object-cover object-bottom" />
              <div class="pointer-events-none absolute inset-x-0 bottom-0 h-[48%] bg-[linear-gradient(to_bottom,transparent,var(--color-snow)_52%)]"></div>
            </div>
            <div class="h-4 bg-snow"></div>
          </div>
        </div>
      </section>
      ${framing.cameras.map(distanceRow).join("\n      ")}
    </main>
    <script type="module">
      import { EDGE, mountMountain } from "./mountain.js";
      const { cameras } = await (await fetch("framing.json")).json();
      for (const root of document.querySelectorAll("[data-camera]")) {
        const fixedView = cameras[Number(root.dataset.camera)];
        const host = root.querySelector('[data-part="mountain"]');
        const mountain = await mountMountain({ host, slot: root.querySelector('[data-part="slot"]'), header: root, fixedView });
        mountain.setEdge(EDGE.NONE);
        host.classList.remove("opacity-0");
        root.querySelector('[data-part="still"]').classList.add("opacity-0");
      }
      window.distancesDrawn = true;
    </script>
  </body>
</html>
`;

function centerPage() {
  const c = terrain.center;
  return `${head("Turn the mountain: the mountain's center")}
  <body class="min-h-screen">
    <main class="mx-auto max-w-[78rem] px-5 py-8 sm:px-8">
      <h1 class="font-display text-2xl font-extrabold tracking-tight">The mountain's center, by fitting circles</h1>
      <p class="mt-2 max-w-prose text-ink-soft">
        At six heights on the cone, from ${terrain.center_from_heights_m[0].toLocaleString("en-US")} m to ${terrain.center_from_heights_m.at(-1).toLocaleString("en-US")} m, the contour is fitted with a circle; points far off each circle are dropped and the circle fitted again. The center is the middle of the six fitted centers:
        ${c.lat.toFixed(5)}, ${c.lon.toFixed(5)}, ${Math.round(Math.hypot(c.east - terrain.summit.east, c.north - terrain.summit.north))} m northeast of the summit point and
        ${Math.round(Math.hypot(c.east - terrain.dome.east, c.north - terrain.dome.north))} m south of the lava dome's place name point.
      </p>
      <table class="mt-4 text-sm tabular-nums">
        <thead class="text-left text-mute"><tr><th class="pr-6 font-medium">Height</th><th class="pr-6 font-medium">Circle across</th><th class="pr-6 font-medium">Points kept</th><th class="pr-6 font-medium">Dropped</th><th class="font-medium">Its center from the median</th></tr></thead>
        <tbody>
          ${terrain.fits
            .map(
              (f) =>
                `<tr><td class="pr-6">${f.height_m.toLocaleString("en-US")} m</td><td class="pr-6">${((2 * f.radius_m) / 1000).toFixed(1)} km</td><td class="pr-6">${f.kept}</td><td class="pr-6">${f.dropped}</td><td>${f.from_center_m} m</td></tr>`,
            )
            .join("\n          ")}
        </tbody>
      </table>
      <ul class="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm">
        <li class="flex items-center gap-2"><span class="size-3 rounded-full bg-[#ffd200] ring-2 ring-black"></span>Summit (the forecast's point, on the south rim)</li>
        <li class="flex items-center gap-2"><span class="size-3 rounded-full bg-[#ff3c5a] ring-2 ring-black"></span>Lava dome (USGS place name point)</li>
        <li class="flex items-center gap-2"><span class="size-3 rounded-full bg-cyan ring-2 ring-black"></span>Fitted center</li>
        <li class="flex items-center gap-2"><span class="size-3 rounded-full bg-white ring-1 ring-line"></span>Contour points kept, and each height's circle</li>
        <li class="flex items-center gap-2"><span class="size-3 rounded-full bg-[#ff8c00]"></span>Contour points dropped</li>
      </ul>
      <div class="mt-6 grid gap-6 lg:grid-cols-2">
        <figure>
          <div class="aspect-square overflow-hidden rounded-2xl ring-1 ring-line">
            <img src="center-map.png" alt="The cone from above, with the fitted circles and the three points" class="block w-[228.6%] max-w-none -translate-x-[29.17%] -translate-y-[23.96%]" />
          </div>
          <figcaption class="mt-2 text-sm text-mute">Close up, 8.4 km across.</figcaption>
        </figure>
        <figure>
          <img src="center-map.png" alt="The whole satellite grid, with the ${(terrain.circle_radius_m / 1000).toFixed(2)} km circle around the fitted center" class="block w-full rounded-2xl ring-1 ring-line" />
          <figcaption class="mt-2 text-sm text-mute">The whole satellite grid, 19.2 km across, centered on the summit. The cyan ring is the circle the 3D view keeps, ${terrain.circle_radius_m.toLocaleString("en-US")} m around the fitted center: 30 m less than 9 km, so it stays on the grid.</figcaption>
        </figure>
      </div>
    </main>
  </body>
</html>
`;
}

const PAGES = [
  ["1-center.html", "The mountain's center", "The fitted center, the summit and the lava dome on the satellite map, with each height's circle", centerPage()],
  ["2-fade-and-blur.html", "Fade and blur", "The edge of the ground three ways side by side, turning together, opening seen from the north where the edge shows (blur is Peter's pick)", edgesPage()],
  ["3-corner-stack.html", "Corner stack", "Routes, zoom and reset stacked at the mountain's lower right, on the snow, as map apps do", layoutPage("Turn the mountain: corner stack", LAYOUTS.corner)],
  ["4-sky-bar.html", "Sky bar", "Peter's pick: routes, zoom and reset in one pill at the top right. The routes list draws the Forest Service lines, both climbing routes all year", layoutPage("Turn the mountain: sky bar", LAYOUTS.sky)],
  ["5-caption-row.html", "Caption row", "Nothing on the mountain: the controls sit on the line under it, beside the date and credit", layoutPage("Turn the mountain: caption row", LAYOUTS.caption)],
  ["6-split-corners.html", "Split corners", "Routes at the lower left, where its list opens over the ground; zoom and reset in a row at the lower right", layoutPage("Turn the mountain: split corners", LAYOUTS.split)],
  ["7-camera-distance.html", "Camera distance", "The opening view from 22, 14, 11 and 9 km out, each widened to keep the mountain's size, and whether ground outside the circle shows in front", distancePage()],
];

for (const [file, , , html] of PAGES) writeFileSync(join(here, file), html);

writeFileSync(
  join(here, "index.html"),
  `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Turn the mountain: stage A</title>
    <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
  </head>
  <body class="bg-white p-6 font-sans text-slate-900 sm:p-10">
    <h1 class="mb-2 text-2xl font-semibold">Turn the mountain: stage A</h1>
    <p class="mb-6 max-w-prose text-slate-600">
      Plan 03. The header's mountain in 3D, from the Dec 3 test composite (<a class="text-sky-700 underline" href="../satellite-test/index.html">stage A of plan 02</a>) laid on USGS elevation.
      Pages 3 to 6 are the same view, with the blur edge, and the controls in different places; each has the two finger tilt switch and the routes list.
      Add <code>?routes</code> to a page's address to open it with every route on.
    </p>
    <table class="w-full max-w-4xl border-collapse text-left">
      <thead>
        <tr class="border-b border-slate-300">
          <th class="py-2 pr-4">#</th>
          <th class="py-2 pr-4">Page</th>
          <th class="py-2">What it shows</th>
        </tr>
      </thead>
      <tbody class="[&_a]:text-sky-700 [&_a]:underline [&_td]:py-2 [&_td]:pr-4 [&_tr]:border-b [&_tr]:border-slate-200">
${PAGES.map(([file, name, line], i) => `        <tr>
          <td>${i + 1}</td>
          <td><a href="${file}">${name}</a></td>
          <td>${line}</td>
        </tr>`).join("\n")}
      </tbody>
    </table>
  </body>
</html>
`,
);
console.log(`wrote index.html and ${PAGES.length} pages`);
