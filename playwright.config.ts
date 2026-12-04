// GATE FILE. The settings below are the real browser layer's version of the
// test integrity rules in eslint.config.mjs, and they fail just as silently
// when weakened: a retry that passes hides a failure that happens one time in
// three, `.only` left in a spec stops the rest from running while the run
// still reports green, and a narrowed testMatch stops a file running at all.
//
// Writes here are blocked by a PreToolUse hook in .claude/settings.json. Say
// what you were about to change and why, and let Peter decide.

import { defineConfig, devices } from "@playwright/test";

import { E2E_ORIGIN, E2E_PORT } from "./e2e/e2eSettings";

// The server under test is the built site served by the Worker inside the
// Workers runtime (`wrangler dev`): the same files and the same asset rules a
// deploy uploads, not Astro's dev server.
const SERVER_COMMAND = [
  "npx astro build",
  `npx wrangler dev --ip 127.0.0.1 --port ${String(E2E_PORT)}`,
].join(" && ");

export default defineConfig({
  testDir: "e2e",
  testMatch: "**/*.spec.ts",
  outputDir: "e2e/.results",
  fullyParallel: true,
  // `.only` left in a spec would stop the rest from running and still pass.
  forbidOnly: true,
  // A retry that passes hides a failure that happens one time in three.
  retries: 0,
  timeout: 30_000,
  reporter: [["list"]],
  use: {
    baseURL: E2E_ORIGIN,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  // The three widths Peter checks every screen at. Chrome is the installed
  // browser (channel "chrome"): Playwright's bundled Chromium has failed to
  // launch on this Mac. The iPad runs in WebKit, Safari's engine.
  projects: [
    {
      name: "phone",
      use: {
        ...devices["Pixel 7"],
        channel: "chrome",
        viewport: { width: 390, height: 844 },
      },
    },
    { name: "ipad", use: { ...devices["iPad (gen 7)"], viewport: { width: 820, height: 1180 } } },
    {
      name: "desktop",
      use: {
        ...devices["Desktop Chrome"],
        channel: "chrome",
        viewport: { width: 1280, height: 900 },
      },
    },
  ],
  webServer: {
    command: SERVER_COMMAND,
    url: E2E_ORIGIN,
    // Never a server somebody already has running.
    reuseExistingServer: false,
    timeout: 180_000,
    stdout: "ignore",
    stderr: "pipe",
  },
});
