// GATE FILE. Two things live here that are worth guarding. The coverage
// thresholds, where a number lowered to make a run pass is indistinguishable
// afterwards from a number that was always met, and test discovery, where
// narrowing the include glob makes a whole directory of tests stop running
// while the suite still reports green.
//
// Both failures are silent. That is why they are guarded rather than trusted.
//
// One project, `node`, for everything under src: the pure logic in src/lib,
// the browser scripts' logic in src/client, and the scripts. The site has no
// server and no database, so there is no Workers project. The real browser
// tests are Playwright's (e2e/) and sit outside this suite.
//
// Writes here are blocked by a PreToolUse hook in .claude/settings.json. Say
// what you were about to change and why, and let Peter decide.

import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    projects: [
      {
        test: {
          name: "node",
          globals: false,
          environment: "node",
          include: ["src/**/*.{test,spec}.ts"],
          exclude: ["node_modules/**"],
        },
      },
    ],
    coverage: {
      provider: "v8",
      reporter: ["text", "html"],
      include: ["src/**/*.ts"],
      exclude: [
        "src/**/*.{test,spec}.ts",
        "src/**/*.d.ts",
        "src/**/testing/**",
        // Entry points: no logic of their own.
        "src/scripts/hub/hubCommand.ts",
        // Browser wiring (DOM only; its logic lives in src/lib): covered by e2e/.
        "src/client/**",
      ],
      thresholds: {
        lines: 80,
        functions: 80,
        branches: 75,
        statements: 80,
      },
    },
  },
});
