// Screenshots every freshness layout in every state at phone, iPad and desktop
// widths, full page, into ../screenshots/. Headless; no window opens.
//
//   node /Users/peter/personal/msh-weather/mockups/freshness/_shared/shoot.mjs [layout number ...]
//
// With CROPS=<folder>, also saves the header and each stamped section on their
// own, which is easier to check than a page 6,000 px tall.

import { mkdir, readdir } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const { chromium } = createRequire("/Users/peter/work/projects/nodecreek.com/package.json")(
  "playwright",
);

const here = dirname(fileURLToPath(import.meta.url));
const folder = dirname(here);
const out = join(folder, "screenshots");
const crops = process.env.CROPS;
const WIDTHS = { phone: 390, ipad: 820, desktop: 1280 };
const STATES = ["fresh", "forecast", "two"];
const CROP_SECTIONS = ["sec-mountain", "sec-fc", "sec-season", "sec-fx", "sec-reports"];
const stamp = () => new Date().toISOString().slice(11, 19);

const only = process.argv.slice(2);
const layouts = (await readdir(folder))
  .filter((name) => /^\d-.*\.html$/.test(name))
  .filter((name) => only.length === 0 || only.includes(name[0]))
  .sort();
await mkdir(out, { recursive: true });
if (crops) await mkdir(crops, { recursive: true });

const browser = await chromium.launch({ channel: "chrome" });
const total = layouts.length * STATES.length * Object.keys(WIDTHS).length;
let done = 0;
for (const file of layouts) {
  const base = file.replace(/\.html$/, "");
  for (const [device, width] of Object.entries(WIDTHS)) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    for (const state of STATES) {
      // Layout 3's summary is shown open whenever something is held back.
      const query = file.startsWith("3-") && state !== "fresh" ? "?open" : "";
      const url = `${pathToFileURL(join(folder, file)).href}${query}#${state}`;
      await page.goto("about:blank");
      await page.goto(url);
      await page.evaluate(() => {
        for (const image of document.querySelectorAll('img[loading="lazy"]')) image.loading = "eager";
        // The phone and iPad tab bar is fixed to the screen's foot; a full page
        // screenshot would paint it across the middle of the page, so it is
        // drawn at the page's end instead.
        const tabs = document.getElementById("tabs")?.parentElement;
        if (tabs) tabs.style.position = "static";
      });
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(1600); // the charts' draw-in animation
      await page.screenshot({ path: join(out, `${base}-${state}-${device}.png`), fullPage: true });
      if (crops) {
        await page.locator("header").screenshot({ path: join(crops, `${base}-${state}-${device}-header.png`) });
        for (const id of CROP_SECTIONS) {
          const head = page.locator(`#${id}`);
          const box = await head.boundingBox();
          await page.screenshot({
            path: join(crops, `${base}-${state}-${device}-${id}.png`),
            fullPage: true,
            clip: { x: 0, y: box.y, width, height: Math.min(box.height, 420) },
          });
        }
        if (device === "desktop") {
          await page.screenshot({
            path: join(crops, `${base}-${state}-${device}-menu.png`),
            fullPage: true,
            clip: { x: 0, y: 640, width: 420, height: 420 },
          });
        }
      }
      done += 1;
      console.log(`${stamp()} ${done}/${total} ${base} ${state} ${device}`);
    }
    await page.close();
  }
}
await browser.close();
