// Builds the plan 02 decision 3 variants from the chosen look
// (../look-3/1-two-numbers.html, ADR-0006). Each variant is that page with the
// satellite view (../satellite-test/render.png, from scripts/satellite-test.py)
// placed somewhere else. Run: node mockups/satellite-view/build.mjs
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const base = readFileSync(join(here, "../look-3/1-two-numbers.html"), "utf8")
  // the look's own relative paths, from this folder
  .replaceAll('src="../look/_shared/data.js"', 'src="../look/_shared/data.js"')
  .replaceAll('src="_shared/msh-skyline.js"', 'src="../look-3/_shared/msh-skyline.js"');

// From mockups/satellite-test/summary.json (2026-12-03): the Dec 2 pass covers 90%
// of the area; what it missed comes from November passes, mostly the lower slopes.
const AGE_LINE = "From the Dec 2 satellite pass. Some lower slopes are from November, the last time they were clear.";
const CREDIT_LINE = "Contains modified Copernicus Sentinel data 2026. Elevation: U.S. Geological Survey 3DEP.";
const IMG_ALT = "Mount St. Helens from the south-southeast, from the latest clear satellite images";
const IMG = "../satellite-test/render.png";

function swap(html, from, to) {
  const count = html.split(from).length - 1;
  if (count !== 1) throw new Error(`expected one match, found ${count}: ${from.slice(0, 80)}`);
  return html.replace(from, () => to);
}

// Every variant credits Sentinel in the footer's data line too.
function withFooterCredit(html) {
  return swap(
    html,
    "Mountain profile from USGS 3DEP elevation data.",
    "Mountain profile from USGS 3DEP elevation data. Satellite view: contains modified Copernicus Sentinel data 2026.",
  );
}

const SKYLINE_SVG = `<svg
        id="skyline"
        viewBox="0 0 1000 116"
        class="mt-6 sm:mt-4 -mb-px block w-full h-[max(5.5rem,11.6vw)]"
        preserveAspectRatio="xMidYMax slice"
        aria-hidden="true"
        focusable="false"
      ></svg>`;

// The photo as the header's mountain: same place as the drawing, bottom fading
// into the page's snow so the page still rises out of the mountain. Phones crop
// the sides rather than shrink the cone.
const HEADER_PHOTO = `<div class="relative mt-6 sm:mt-4">
        <img
          src="${IMG}"
          alt="${IMG_ALT}"
          width="1600"
          height="434"
          class="block w-full h-[max(11rem,27.125vw)] object-cover object-bottom"
        />
        <div class="pointer-events-none absolute inset-x-0 bottom-0 h-[45%] bg-[linear-gradient(to_bottom,transparent,var(--color-snow)_55%)]"></div>
      </div>`;

// A panel in the look's own pieces: the header's alpenglow sky, the photo, the
// ground fading into the sheet, then the age line and credit.
function panel({ caption }) {
  return `<figure class="mt-6 overflow-hidden rounded-xl border border-line bg-sheet">
                <div class="relative bg-[linear-gradient(180deg,#1C1842_0%,#2D2670_40%,#5A3A8C_76%,#B4628E_91%,#F3B2A8_100%)]">
                  <img
                    src="${IMG}"
                    alt="${IMG_ALT}"
                    width="1600"
                    height="434"
                    class="block w-full h-52 sm:h-auto object-cover object-bottom"
                  />
                  <div class="pointer-events-none absolute inset-x-0 bottom-0 h-[45%] bg-[linear-gradient(to_bottom,transparent,var(--color-sheet)_55%)]"></div>
                </div>
                <figcaption class="relative -mt-7 px-4 pb-4 sm:px-6 sm:pb-5 xl:-mt-12">
                  ${caption ? `<p class="leading-relaxed">${caption}</p>` : ""}
                  <p class="${caption ? "mt-1 " : ""}text-sm text-mute leading-relaxed">${AGE_LINE}</p>
                  <p class="mt-1 text-xs text-mute leading-snug">${CREDIT_LINE}</p>
                </figcaption>
              </figure>`;
}

const variants = [];

// 1. The header's mountain is the photo.
{
  let html = withFooterCredit(base);
  html = swap(
    html,
    SKYLINE_SVG,
    HEADER_PHOTO,
  );
  html = swap(
    html,
    "<!-- HEADER:END -->",
    `<!-- HEADER:END -->
    <div class="mx-auto max-w-[78rem] px-5 sm:px-8 relative -mt-6 lg:-mt-14">
      <p class="text-sm text-mute leading-snug">${AGE_LINE}</p>
      <p class="mt-0.5 text-xs text-mute leading-snug">${CREDIT_LINE}</p>
    </div>`,
  );
  html = swap(html, "drawSkyline();\n", "");
  variants.push(["1-header-photo.html", "Header photo", "The photo replaces the drawn mountain in the header; the age line and credit sit just under it", html]);
}

// 2. The header keeps the drawing; a switch shows the photo instead.
{
  let html = withFooterCredit(base);
  html = swap(
    html,
    SKYLINE_SVG,
    `<div class="mx-auto max-w-[78rem] px-5 sm:px-8 flex justify-end pt-6">
        <button
          type="button"
          id="sat-switch"
          aria-pressed="false"
          class="rounded-full bg-white/10 px-3.5 py-1.5 text-sm text-white/85 ring-1 ring-white/15 hover:text-white aria-pressed:bg-white aria-pressed:text-night"
        >
          Satellite view
        </button>
      </div>
      ${SKYLINE_SVG.replace('class="mt-6 sm:mt-4 ', 'class="mt-2 ')}
      <div id="sat-photo" hidden>${HEADER_PHOTO.replace('class="relative mt-6 sm:mt-4"', 'class="relative mt-2"')}</div>`,
  );
  html = swap(
    html,
    "<!-- HEADER:END -->",
    `<!-- HEADER:END -->
    <div id="sat-note" hidden class="mx-auto max-w-[78rem] px-5 sm:px-8 relative -mt-6 lg:-mt-14">
      <p class="text-sm text-mute leading-snug">${AGE_LINE}</p>
      <p class="mt-0.5 text-xs text-mute leading-snug">${CREDIT_LINE}</p>
    </div>`,
  );
  html = swap(
    html,
    "drawSkyline();\n",
    `drawSkyline();
      // the switch swaps the drawing for the photo and back
      $("sat-switch").addEventListener("click", (e) => {
        const on = e.currentTarget.getAttribute("aria-pressed") !== "true";
        e.currentTarget.setAttribute("aria-pressed", String(on));
        // the svg's own block class would beat the hidden attribute
        $("skyline").style.display = on ? "none" : "";
        $("sat-photo").hidden = !on;
        $("sat-note").hidden = !on;
      });
      if (new URLSearchParams(location.search).has("photo")) $("sat-switch").click();
`,
  );
  variants.push(["2-header-switch.html", "Header switch", "The header keeps the drawing; a Satellite view button swaps in the photo (add ?photo to the address to see it on)", html]);
}

// 3. A section of its own, after snow depth this season in winter.
{
  let html = withFooterCredit(base);
  html = swap(
    html,
    `<section
              data-sec="fx"`,
    `<section
              data-sec="sat"
              data-title="Satellite view"
              data-chip="Satellite view"
              data-tab="Satellite"
              aria-labelledby="h-sat"
              class="scroll-mt-16 lg:scroll-mt-6 py-12 border-t border-line"
            >
              <h2
                id="h-sat"
                class="font-display font-bold text-2xl sm:text-[1.9rem] tracking-tight"
              >
                Satellite view
              </h2>
              <p class="mt-2 max-w-3xl text-mute leading-relaxed">
                Where the snow lies, from recent satellite images with the clouds
                taken out, laid over the real terrain and seen from past Marble
                Mountain Sno-Park.
              </p>
              ${panel({ caption: "" })}
            </section>

            <section
              data-sec="fx"`,
  );
  html = swap(
    html,
    'PARKS: "parks", MORE: "more" };',
    'PARKS: "parks", MORE: "more", SAT: "sat" };',
  );
  html = swap(
    html,
    "[MODE.WINTER]: [SEC.MOUNTAIN, SEC.FC, SEC.SEASON, SEC.FX, SEC.REPORTS, SEC.MORE],",
    "[MODE.WINTER]: [SEC.MOUNTAIN, SEC.FC, SEC.SEASON, SEC.SAT, SEC.FX, SEC.REPORTS, SEC.MORE],",
  );
  html = swap(
    html,
    "[MODE.CLIMB]: [SEC.MOUNTAIN, SEC.FX, SEC.REPORTS, SEC.PARKS, SEC.MORE],",
    "[MODE.CLIMB]: [SEC.MOUNTAIN, SEC.SAT, SEC.FX, SEC.REPORTS, SEC.PARKS, SEC.MORE],",
  );
  html = swap(
    html,
    "const TAB_ICON = {",
    `const TAB_ICON = {
  [SEC.SAT]: \`<rect x="3.5" y="5" width="17" height="14" rx="2"/><path d="m6 16 4.5-5.5 3 3.5 1.5-1.5L18 16"/>\`,`,
  );
  variants.push(["3-own-section.html", "Own section", "A Satellite view section after snow depth this season, with its own tab on phones", html]);
}

// 4. Inside weather on the mountain: the elevation picker drawn on the photo.
{
  let html = withFooterCredit(base);
  // The render and the skyline share the viewpoint and the 32 degrees across, so
  // render pixels are skyline units times 1.6, and the render's top ground row
  // (140, after its sky rows) is the skyline's highest point.
  html = swap(
    html,
    `<path d="\${S.d}" fill="url(#gfill)"/>`,
    `<rect x="0" y="\${-padTop / s}" width="1000" height="\${vh + padTop / s}" fill="#e4f1f6"/>
      <clipPath id="sclip"><path d="\${S.d}"/></clipPath>
      <image href="${IMG}" x="0" y="\${skyTop - 140 / 1.6}" width="1000" height="\${434 / 1.6}" clip-path="url(#sclip)" preserveAspectRatio="none"/>
      <rect x="0" y="\${vh - 50}" width="1000" height="50" fill="url(#gfade)"/>`,
  );
  html = swap(
    html,
    `<stop offset="1" stop-color="#d3e2ea"/></linearGradient>`,
    `<stop offset="1" stop-color="#d3e2ea"/></linearGradient>
      <linearGradient id="gfade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0"/><stop offset="0.55" stop-color="#ffffff"/></linearGradient>`,
  );
  html = swap(
    html,
    "const padTop = 18;",
    `const padTop = 18;
  const skyTop = Math.min(...S.d.match(/,[\\d.]+/g).map((v) => Number(v.slice(1))));`,
  );
  // labels over a photo need a halo to read on dark forest
  html = swap(
    html,
    `font-size="\${fs}" fill="\${on ? "#0d1b2a" : "#33475a"}"`,
    `font-size="\${fs}" fill="\${on ? "#0d1b2a" : "#33475a"}" stroke="#ffffff" stroke-width="3.5" stroke-linejoin="round" paint-order="stroke"`,
  );
  html = swap(
    html,
    `Mount St. Helens from the south-southeast, from USGS
                    elevation data in true proportion, with each forecast level
                    where it is on the mountain. Tap a level to see its
                    forecast.`,
    `Mount St. Helens from the south-southeast as the latest clear
                    satellite images show it, laid over USGS elevation data, with
                    each forecast level where it is on the mountain. Tap a level
                    to see its forecast. ${AGE_LINE}
                    <span class="block mt-1">${CREDIT_LINE}</span>`,
  );
  variants.push(["4-in-elevation-picker.html", "In the elevation picker", "Weather on the mountain's picker draws its level markers on the photo instead of the plain drawing", html]);
}

// 5. At the top of snow depth this season.
{
  let html = withFooterCredit(base);
  // after the section's lead sentence, above the season chart
  const lead = `id="season-sub"
              ></p>`;
  html = swap(
    html,
    lead,
    `${lead}
              ${panel({ caption: "Where the snow lies now, from the latest clear satellite images." })}`,
  );
  variants.push(["5-in-snow-depth.html", "In snow depth", "The photo opens the snow depth section, above the season chart", html]);
}

for (const [file, , , html] of variants) writeFileSync(join(here, file), html);

const rows = variants
  .map(
    ([file, name, line], i) => `        <tr>
          <td>${i + 1}</td>
          <td><a href="${file}">${name}</a></td>
          <td>${line}</td>
        </tr>`,
  )
  .join("\n");
writeFileSync(
  join(here, "index.html"),
  `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Mt. St. Helens weather: where the satellite view goes</title>
    <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
  </head>
  <body class="bg-white p-6 font-sans text-slate-900 sm:p-10">
    <h1 class="mb-2 text-2xl font-semibold">Where the satellite view goes</h1>
    <p class="mb-6 max-w-prose text-slate-600">
      Plan 02, decision 3. The same page in the chosen look, with the stage A satellite view placed five ways.
      The image is the Dec 3 test render. <a class="text-sky-700 underline" href="../satellite-test/index.html">Stage A test</a>,
      <a class="text-sky-700 underline" href="../look-3/1-two-numbers.html">the page today</a>.
    </p>
    <table class="w-full max-w-4xl border-collapse text-left">
      <thead>
        <tr class="border-b border-slate-300">
          <th class="py-2 pr-4">#</th>
          <th class="py-2 pr-4">Variant</th>
          <th class="py-2">Where it goes</th>
        </tr>
      </thead>
      <tbody
        class="[&_a]:text-sky-700 [&_a]:underline [&_td]:py-2 [&_td]:pr-4 [&_tr]:border-b [&_tr]:border-slate-200"
      >
${rows}
      </tbody>
    </table>
  </body>
</html>
`,
);
console.log(`wrote ${variants.length} variants and index.html`);
