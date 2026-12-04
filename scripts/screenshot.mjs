// Full-page screenshots of a page at phone, iPad and desktop widths, headless.
// Usage: node scripts/screenshot.mjs <url-or-file-path> <out-prefix> [light|dark]
// Writes <out-prefix>-phone.png, -ipad.png, -desktop.png. The third argument
// sets the phone's color setting the page sees (light by default).
// Playwright comes from the nodecreek.com project because its bundled
// browsers fail to launch on this Mac; installed Chrome (channel: chrome) works.
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const { chromium } = createRequire("/Users/peter/work/projects/nodecreek.com/package.json")(
  "playwright",
);
const VIEWPORTS = { phone: [390, 844], ipad: [820, 1180], desktop: [1280, 900] };
const COLOR_SCHEMES = ["light", "dark"];
const [target, prefix, colorScheme = "light"] = process.argv.slice(2);
if (!target || !prefix || !COLOR_SCHEMES.includes(colorScheme))
  throw new Error("usage: node scripts/screenshot.mjs <url-or-file> <out-prefix> [light|dark]");
const url = /^https?:/.test(target) ? target : pathToFileURL(resolve(target)).href;

const browser = await chromium.launch({ channel: "chrome" });
for (const [name, [width, height]] of Object.entries(VIEWPORTS)) {
  const page = await browser.newPage({ viewport: { width, height }, colorScheme });
  await page.goto(url, { waitUntil: "networkidle" });
  await page.evaluate(() =>
    document.querySelectorAll('img[loading="lazy"]').forEach((img) => {
      img.loading = "eager";
    }),
  );
  await page.waitForTimeout(600);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  await page.screenshot({ path: `${prefix}-${name}.png`, fullPage: true });
  console.error(
    `${new Date().toISOString()} ${name} ${width}px horizontal overflow: ${overflow}px`,
  );
  await page.close();
}
await browser.close();
