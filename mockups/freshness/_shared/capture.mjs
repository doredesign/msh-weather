// Saves the live Marble Mountain page, as it renders today, for the freshness
// mockups: the rendered body at phone, iPad and desktop widths (the charts lay
// themselves out for the width they are drawn at, so one copy will not do),
// the site's built stylesheet, and the satellite still. The 3D view's ground
// is refused so the still stays in place, as the page shows it before the 3D
// view starts. Read only: it only loads the public page.
//
//   node /Users/peter/personal/msh-weather/mockups/freshness/_shared/capture.mjs

import { writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire("/Users/peter/work/projects/nodecreek.com/package.json")(
  "playwright",
);

const SITE = "https://msh-weather.nodecreek.com/";
const WIDTHS = [390, 820, 1280];
const here = dirname(fileURLToPath(import.meta.url));
const stamp = () => new Date().toISOString().slice(11, 19);

const browser = await chromium.launch({ channel: "chrome" });
const snapshots = {};
let cssUrl = null;
let imageUrl = null;
for (const width of WIDTHS) {
  console.log(`${stamp()} loading the page at ${width} px`);
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  await page.route("**/terrain/**", (route) => route.abort());
  await page.goto(SITE, { waitUntil: "networkidle" });
  await page.waitForTimeout(2500);
  const saved = await page.evaluate(() => {
    for (const node of document.querySelectorAll("script")) node.remove();
    // The give or take panel in the season line is a div inside a <p>, which
    // the page builds through the DOM; written out as HTML, the parser would
    // close the <p> there and break the line. It is closed, so it moves after.
    for (const panel of document.querySelectorAll("p [popover]")) {
      panel.closest("p").after(panel);
    }
    document.getElementById("mountain-3d")?.replaceChildren();
    document.getElementById("satellite")?.removeAttribute("data-mountain3d");
    const image = document.getElementById("satellite-image");
    const imageSrc = image.src;
    image.setAttribute("src", "_shared/satellite.webp");
    image.removeAttribute("style");
    image.setAttribute("loading", "eager");
    return {
      html: document.body.innerHTML,
      bodyClass: document.body.className,
      htmlClass: document.documentElement.className,
      css: [...document.querySelectorAll('link[rel="stylesheet"]')]
        .map((link) => link.href)
        .find((href) => href.includes("/_astro/")),
      imageSrc,
    };
  });
  snapshots[width] = { html: saved.html, bodyClass: saved.bodyClass, htmlClass: saved.htmlClass };
  cssUrl = saved.css;
  imageUrl = saved.imageSrc;
  await page.close();
}
await browser.close();

const savedOn = new Date().toISOString();
await writeFile(
  join(here, "snapshots.js"),
  `// Saved by capture.mjs from ${SITE} on ${savedOn}. Do not edit by hand.\nwindow.PAGE_SNAPSHOTS = ${JSON.stringify(snapshots)};\n`,
);
console.log(`${stamp()} saved ${WIDTHS.length} widths`);
for (const [url, file] of [
  [cssUrl, "site.css"],
  [imageUrl, "satellite.webp"],
]) {
  const response = await fetch(url, { headers: { "User-Agent": "msh-weather-mockups" } });
  if (!response.ok) throw new Error(`Fetching ${url}: HTTP ${response.status}`);
  await writeFile(join(here, file), Buffer.from(await response.arrayBuffer()));
  console.log(`${stamp()} saved ${file} from ${url}`);
}
