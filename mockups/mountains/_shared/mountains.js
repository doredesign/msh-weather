// Shared by every layout in this round: the placeholder site name, the sample
// numbers (the same in every variant), and the pieces of the mountain page that
// do not change between variants (readouts, the satellite view, the bottom
// tabs, the footer). Sample numbers only, not a real refresh.

// The site's name is not settled (plan 08, ADR-0017). Change it here and every
// variant follows; each page shows it in one spot.
const SITE_NAME = "Site name";

const FRESH = "Refreshed Dec 4, 5:12 AM";

// NONE: no station at the base and none close enough to stand in for it (Q-0013:
// within 10 miles, within 1,000 ft of the base, 500 ft for bases below 4,000 ft,
// and on the same side of the mountain), so the base shows no number.
const KIND = { MEASURED: "measured", ESTIMATE: "estimate", NONE: "none" };

// North to south. Shasta is shown as a mountain that is not ready yet.
const MOUNTAINS = [
  {
    id: "mt-rainier",
    name: "Mount Rainier",
    short: "Rainier",
    summitFt: 14411,
    lat: 46.853,
    lon: -121.76,
    live: true,
    base: { name: "Paradise", depth: 52, kind: KIND.MEASURED, verdict: "Good" },
    freezingFt: 4600,
    newSnowIn: 6,
    windMph: 45,
  },
  {
    id: "mt-adams",
    name: "Mount Adams",
    short: "Adams",
    summitFt: 12281,
    lat: 46.202,
    lon: -121.49,
    live: true,
    base: { name: "Cold Springs", depth: null, kind: KIND.NONE, verdict: null },
    freezingFt: 4700,
    newSnowIn: 4,
    windMph: 35,
  },
  {
    id: "mt-st-helens",
    name: "Mount St. Helens",
    short: "St. Helens",
    summitFt: 8363,
    lat: 46.191,
    lon: -122.195,
    live: true,
    base: { name: "Marble Mountain", depth: 14, kind: KIND.ESTIMATE, verdict: "Fair" },
    second: { name: "Lone Butte", depth: 9, kind: KIND.ESTIMATE, verdict: "Thin" },
    freezingFt: 4800,
    newSnowIn: 3,
    windMph: 25,
  },
  {
    id: "mt-hood",
    name: "Mount Hood",
    short: "Hood",
    summitFt: 11249,
    lat: 45.374,
    lon: -121.696,
    live: true,
    base: { name: "Timberline", depth: 38, kind: KIND.MEASURED, verdict: "Good" },
    freezingFt: 5200,
    newSnowIn: 5,
    windMph: 35,
  },
  {
    id: "mt-shasta",
    name: "Mount Shasta",
    short: "Shasta",
    summitFt: 14179,
    lat: 41.409,
    lon: -122.195,
    live: false,
    base: { name: "Bunny Flat", depth: null, kind: null, verdict: null },
  },
];

const CURRENT_ID = "mt-st-helens";
const byId = (id) => MOUNTAINS.find((m) => m.id === id);
const ft = (n) => `${n.toLocaleString("en-US")} ft`;
const href = (m) => `#/peak/${m.id}`;

// What the base number is, in a few words
function baseNote(m) {
  const b = m.base;
  if (b.kind === KIND.MEASURED) return `${b.verdict}, measured at ${b.name}`;
  if (b.kind === KIND.ESTIMATE) return `${b.verdict}, estimate at ${b.name}`;
  if (b.kind === KIND.NONE) return `No snow station near ${b.name}`;
  return "";
}
const hasDepth = (m) => m.base.kind !== KIND.NONE;
// The short line under a base's number, or in its place when it has none
function verdictLine(m) {
  const b = m.base;
  return hasDepth(m) ? `${b.verdict} at ${b.name}` : baseNote(m);
}
const NOT_READY = "Coming later";

// Pieces of the mountain page that every variant shares

// huge: both readouts in a header share one size, the big one only when every number has two digits or fewer
function readout(name, big, unit, note, huge = true) {
  return `<div class="min-w-0">
    <p class="font-display font-bold text-[0.95rem] sm:text-xl leading-tight">${name}</p>
    <p class="mt-1 sm:mt-2 flex items-baseline gap-x-1.5 whitespace-nowrap"><span class="font-display font-black ${huge ? "text-7xl sm:text-9xl" : "text-[2.4rem] sm:text-7xl"} leading-[0.9] tracking-tight tabular-nums">${big}</span><span class="font-display font-bold text-xl sm:text-3xl">${unit}</span></p>
    <p class="mt-2 sm:mt-3 text-[0.95rem] sm:text-lg font-medium leading-snug text-peach">${note}</p>
  </div>`;
}
function helensReadouts() {
  const m = byId("mt-st-helens");
  return readout(m.base.name, m.base.depth, "in", m.base.verdict) + readout(m.second.name, m.second.depth, "in", m.second.verdict);
}

function satelliteFigure() {
  return `<figure>
    <div class="relative mt-6 sm:mt-5">
      <div class="absolute inset-x-0 top-[66%] bottom-0 bg-ground"></div>
      <img src="../share-image/img/south-southeast.webp" alt="Mount St. Helens from the south-southeast, from recent satellite passes" class="relative block h-auto min-h-[9rem] w-full object-cover object-bottom" />
      <div class="pointer-events-none absolute inset-x-0 bottom-0 h-[48%] bg-[linear-gradient(to_bottom,transparent,var(--color-snow)_52%)]"></div>
    </div>
    <figcaption class="relative -mt-5 bg-snow lg:-mt-8">
      <div class="mx-auto max-w-[78rem] px-5 pt-1 text-mute sm:px-8">
        <p class="text-sm leading-snug">From satellite passes on Dec 2 and Nov 28</p>
        <p class="mt-0.5 text-xs leading-snug">Contains modified Copernicus Sentinel data 2026. Terrain from USGS 3DEP.</p>
      </div>
    </figcaption>
  </figure>`;
}

const PILL =
  "rounded-full px-3.5 py-1.5 whitespace-nowrap text-white/85 hover:text-white aria-pressed:bg-white aria-pressed:text-night aria-pressed:hover:text-night";
function seasonPills() {
  return `<div class="flex rounded-full bg-white/10 p-1 text-sm ring-1 ring-white/15" role="group" aria-label="Show the page for">
    <button type="button" aria-pressed="true" class="${PILL}">Winter</button>
    <button type="button" aria-pressed="false" class="${PILL}">Climbing season</button>
  </div>`;
}
const QUIET_LINK =
  "text-xs text-white/70 underline decoration-white/30 underline-offset-3 hover:text-white hover:decoration-white";
const freshLine = () => `<p class="text-xs text-white/70 tabular-nums">${FRESH}</p>`;
const loneButteLink = () => `<a class="${QUIET_LINK}" href="#/peak/mt-st-helens/lone-butte">Lone Butte Sno-Park</a>`;
const siteNameLink = () => `<a class="${QUIET_LINK}" href="#/" data-site-name></a>`;

// The first section, cut short: the mockups are about the top of the page
const TOC = ["Weather on the mountain", "7-day forecast", "Snow depth this season", "What forecasters are saying", "Latest reports", "The sno-parks", "More about this page"];
function tocList() {
  return `<ol class="mt-3 space-y-0.5 border-l border-line text-[0.95rem]">${TOC.map(
    (t, i) =>
      `<li><a href="#" class="-ml-px block border-l-2 py-1.5 pl-4 ${i === 0 ? "border-cyan-dim font-semibold text-ink" : "border-transparent text-mute hover:border-line hover:text-ink"}">${t}</a></li>`,
  ).join("")}</ol>`;
}
function firstSection() {
  return `<section class="pt-8 pb-12">
    <h2 class="font-display font-bold text-2xl sm:text-[1.9rem] tracking-tight">Weather on the mountain</h2>
    <p class="mt-2 max-w-3xl text-mute leading-relaxed">Five forecasts worked out for three elevations. The line is the middle forecast. The shaded band runs from the lowest to the highest model, so a wide band means the models disagree.</p>
    <div class="mt-6 grid h-48 place-items-center rounded-xl border border-line bg-sheet text-sm text-mute">The page goes on as it does today</div>
  </section>`;
}
// sidebarTop: anything a variant puts above "On this page" on desktop
function pageBody(sidebarTop = "") {
  return `<div class="mx-auto max-w-[78rem] px-5 sm:px-8">
    <div class="lg:grid lg:grid-cols-[13rem_1fr] lg:gap-14">
      <nav class="hidden lg:block" aria-label="On this page"><div class="pt-8">${sidebarTop}<p class="text-sm font-semibold text-mute">On this page</p>${tocList()}</div></nav>
      <main class="min-w-0">${firstSection()}</main>
    </div>
    ${footer()}
  </div>`;
}

const TAB_ICON = {
  mountain: `<path d="M2.5 19.5 9 8l3.2 5.2L14.5 10l7 9.5Z"/><path d="m7 11.6 2 1.4 1.6-1.6"/>`,
  fc: `<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 9.5h17M8 3v4M16 3v4M7.5 13h2M11 13h2M14.5 13h2M7.5 16.5h2M11 16.5h2"/>`,
  season: `<path d="M9 3.5h6v17H9Z"/><path d="M9 7.5h3M9 11.5h3M9 15.5h3"/>`,
  fx: `<path d="M4 5.5h16v10H10l-4.5 3.5v-3.5H4Z"/><path d="M8 9.5h8M8 12.5h5"/>`,
  more: `<circle cx="6" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="18" cy="12" r="1.3"/>`,
  // two peaks with a turn arrow: switch mountain
  peaks: `<path d="M2.5 19.5 8 10l3 5"/><path d="M8.5 19.5 14.5 8.5l7 11Z"/><path d="M3.5 6.5a5 5 0 0 1 8-1.5M11.5 2.8V5h-2.3"/>`,
};
const TAB =
  "relative flex h-16 w-full flex-col items-center justify-center gap-1 text-[0.7rem] font-medium text-mute hover:text-ink before:absolute before:inset-x-3 before:top-0 before:h-[3px] before:rounded-b-full aria-[current]:text-cyan-dim aria-[current]:font-semibold aria-[current]:before:bg-cyan-dim";
const icon = (k) =>
  `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${TAB_ICON[k]}</svg>`;
// tabs: [{ key, label, current?, button?, id? }]
function bottomTabs(tabs) {
  const items = tabs ?? [
    { key: "mountain", label: "Mountain", current: true },
    { key: "fc", label: "7-day" },
    { key: "season", label: "Depth" },
    { key: "fx", label: "Forecasters" },
    { key: "more", label: "More", button: true },
  ];
  return `<nav class="sticky bottom-0 z-30 border-t border-line bg-sheet/95 backdrop-blur lg:hidden" aria-label="Sections">
    <ul class="mx-auto grid max-w-xl grid-cols-5">${items
      .map((t) =>
        t.button
          ? `<li><button type="button" ${t.id ? `id="${t.id}"` : ""} class="${TAB}">${icon(t.key)}<span>${t.label}</span></button></li>`
          : `<li><a href="#" class="${TAB}" ${t.current ? `aria-current="location"` : ""}>${icon(t.key)}<span>${t.label}</span></a></li>`,
      )
      .join("")}</ul>
  </nav>`;
}

function footer() {
  return `<footer class="mt-6 border-t border-line py-8 text-sm text-mute">
    <p class="max-w-3xl leading-relaxed">Data: NOAA and the National Weather Service (GFS, HRRR, api.weather.gov, NOHRSC), USDA NRCS SNOTEL, USDA Forest Service, ECMWF; mountain profile: U.S. Geological Survey 3DEP; satellite view: Copernicus Sentinel-2. Not affiliated with or endorsed by any of them. Not an official forecast.</p>
    <p class="mt-4">© 2026<span class="ml-4">Website by <a class="underline underline-offset-3 hover:text-ink" href="https://nodecreek.com" target="_blank" rel="noopener">NodeCreek</a></span></p>
  </footer>`;
}

// The mockup's own frame, not part of the design

function screenLabel(text) {
  return `<div class="bg-slate-800 px-5 py-2.5 font-sans text-sm text-white sm:px-8">${text}</div>`;
}

// Fill each [data-fill="name"] slot from the variant's own renderers, then the site name
function fillSlots(renderers) {
  document.querySelectorAll("[data-fill]").forEach((el) => {
    el.innerHTML = renderers[el.dataset.fill]();
  });
  document.querySelectorAll("[data-site-name]").forEach((el) => (el.textContent = SITE_NAME));
}
