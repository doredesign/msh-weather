// The site's build. Astro renders every page to static HTML in dist/, which
// the Worker serves as static assets (wrangler.jsonc). Tailwind CSS runs as a
// Vite plugin: every page is styled with it, and there is no other stylesheet
// pipeline.

import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://msh-weather.nodecreek.com",
  output: "static",
  outDir: "./dist",
  // Fewer requests for a one page site, and no inline style for a future
  // Content-Security-Policy to argue with: Astro links its CSS as a file.
  build: { inlineStylesheets: "never" },
  vite: { plugins: [tailwindcss()] },
});
