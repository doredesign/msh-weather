// @ts-check

// GATE FILE. The rules below are most of what stops an agent from quietly
// growing a 600 line module, making a red suite green by weakening it, or
// reaching around a boundary. Each individual diff looks reasonable while that
// happens, which is the whole reason the ceilings are mechanical rather than
// left to review.
//
// The pressure to loosen a rule arrives at the exact moment it is doing its
// job: a check is failing, the deadline is real, and the loosening looks
// defensible in isolation. It usually is, in isolation. That is the trap.
//
// Writes here are blocked by a PreToolUse hook in .claude/settings.json.
// Changing a rule is allowed. Changing one to make an error go away is not.
// Say what you were about to change and why, and let Peter decide.

import js from "@eslint/js";
import vitest from "@vitest/eslint-plugin";
import astro from "eslint-plugin-astro";
import { defineConfig, globalIgnores } from "eslint/config";
import importSort from "eslint-plugin-simple-import-sort";
import unusedImports from "eslint-plugin-unused-imports";
import tseslint from "typescript-eslint";

// ---------------------------------------------------------------------
// The pure core. src/lib computes: the estimate, the verdicts, the chart
// geometry, the formatting. It is handed its data and its clock and reaches
// for no browser, no Astro, and none of the layers above it, so every
// function in it can be called in a test with no setup.
// ---------------------------------------------------------------------
const PURE_DIRECTORIES = ["src/lib"];
const PURE_FORBIDDEN_MODULES = [
  "**/client/**",
  "**/pages/**",
  "**/components/**",
  "**/layouts/**",
  "**/scripts/**",
];
const PURE_FORBIDDEN_PACKAGES = ["astro", "astro:content", "astro:assets", "astro/config"];
const PURE_BOUNDARY_MESSAGE =
  "src/lib is pure: it computes over what it is handed and reaches for no " +
  "browser, framework or page. Pass the value in from the page or the " +
  "browser script instead. See docs/Architecture.md.";

// ---------------------------------------------------------------------
// The browser boundary. src/client is shipped to every visitor, so it may
// import only src/lib and its own files.
// ---------------------------------------------------------------------
const CLIENT_FORBIDDEN_MODULES = [
  "**/pages/**",
  "**/components/**",
  "**/layouts/**",
  "**/scripts/**",
];
const CLIENT_BOUNDARY_MESSAGE =
  "src/client may import only src/lib and its own files. Pages, components " +
  "and the scripts are build time code, and importing them would ship them to " +
  "the browser. Move what the browser needs into src/lib.";

// ---------------------------------------------------------------------
// The escaping boundary. Text on this page comes from other people's sites
// (forecasters' notes, park reports) by way of a model's summary, so it is
// untrusted. It reaches the page only as text: Astro's {expressions} and
// textContent escape it. Everything that writes markup from a string is
// refused, here and in .astro files (astro/no-set-html-directive below).
// ---------------------------------------------------------------------
const MARKUP_FROM_STRING_MESSAGE =
  "This writes markup from a string, which would let text from another site " +
  "become page code. Build elements with document.createElement and set " +
  "textContent, or render with Astro's {expressions}, which escape.";
const NO_MARKUP_FROM_STRING = [
  {
    selector:
      "AssignmentExpression > MemberExpression.left[property.name=/^(innerHTML|outerHTML)$/]",
    message: MARKUP_FROM_STRING_MESSAGE,
  },
  {
    selector: "CallExpression[callee.property.name=/^(insertAdjacentHTML|write|writeln)$/]",
    message: MARKUP_FROM_STRING_MESSAGE,
  },
  {
    selector: "CallExpression[callee.property.name='createContextualFragment']",
    message: MARKUP_FROM_STRING_MESSAGE,
  },
];

const typescriptWithin = (directory) => `${directory}/**/*.{ts,mts,cts}`;
const restrictPackages = (packages, message) =>
  packages.map((name) => ({ name, message, allowTypeImports: true }));

// Repeated in every block that sets no-restricted-syntax, because a later
// block's options replace an earlier block's rather than adding to them.
const NO_ENUMS = {
  selector: "TSEnumDeclaration",
  message: "Use a const object with `as const` or a union type instead of enum.",
};

// The ceilings and hygiene rules, shared by TypeScript files and .astro files.
const CEILINGS_AND_HYGIENE = {
  // --- Complexity ceilings. These are the numbers to tune. ------------
  "max-lines": ["error", { max: 300, skipBlankLines: true, skipComments: true }],
  "max-lines-per-function": ["error", { max: 60, skipBlankLines: true, skipComments: true }],
  complexity: ["error", { max: 10 }],
  "max-depth": ["error", 3],
  "max-params": ["error", 4],
  "max-nested-callbacks": ["error", 3],

  // --- Fail loudly. No silent coping. ---------------------------------
  "no-empty": ["error", { allowEmptyCatch: false }],
  "no-useless-catch": "error",

  // --- Repo hygiene ----------------------------------------------------
  "no-console": ["error", { allow: ["warn", "error"] }],
  "no-warning-comments": [
    "error",
    { terms: ["todo", "fixme", "xxx", "hack"], location: "anywhere" },
  ],
  "no-restricted-syntax": ["error", NO_ENUMS, ...NO_MARKUP_FROM_STRING],
  eqeqeq: ["error", "always", { null: "ignore" }],
  "prefer-const": "error",
  "no-param-reassign": ["error", { props: true }],
};

export default defineConfig(
  globalIgnores([
    "dist/",
    "coverage/",
    "node_modules/",
    "e2e/.results/",
    // Generated by Astro and by wrangler.
    ".astro/",
    ".wrangler/",
    // The Python pipeline's virtual environment: its packages ship their own
    // JavaScript (basedpyright, coverage's HTML report). Not this project's.
    "pipeline/.venv/",
    "**/*.d.ts",
    // The old page as exported, and throwaway design mockups: not this
    // project's code, kept for reference only.
    "reference/",
    "mockups/",
    // Standalone helper scripts run by hand (screenshots), not app code.
    "scripts/",
  ]),

  // Code lives under src, and the browser tests under e2e. Typed linting is
  // scoped to them deliberately: the project root holds config only, and a
  // .ts file appearing there is a mistake worth noticing.
  {
    files: ["src/**/*.{ts,mts,cts}", "e2e/**/*.ts"],
    extends: [
      js.configs.recommended,
      // strictTypeChecked is the whole point. It will complain a lot at first.
      // That is the tool doing the job you would otherwise do in review.
      tseslint.configs.strictTypeChecked,
      tseslint.configs.stylisticTypeChecked,
    ],
    languageOptions: {
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    plugins: { "simple-import-sort": importSort, "unused-imports": unusedImports },
    rules: {
      // --- Type discipline ---------------------------------------------
      // Assertions only at real external boundaries, and never on object literals.
      "@typescript-eslint/consistent-type-assertions": [
        "error",
        { assertionStyle: "as", objectLiteralTypeAssertions: "never" },
      ],
      // ts-expect-error with a real explanation. ts-ignore never.
      "@typescript-eslint/ban-ts-comment": [
        "error",
        {
          "ts-expect-error": "allow-with-description",
          "ts-ignore": true,
          "ts-nocheck": true,
          minimumDescriptionLength: 10,
        },
      ],
      // Adding a union variant becomes a compile error instead of a silent bug.
      "@typescript-eslint/switch-exhaustiveness-check": [
        "error",
        { considerDefaultExhaustiveForUnions: true },
      ],
      // The single highest value rule for agent written async code.
      "@typescript-eslint/no-floating-promises": "error",
      "@typescript-eslint/no-misused-promises": "error",
      "@typescript-eslint/require-await": "error",
      "@typescript-eslint/return-await": ["error", "always"],

      // --- Naming: shape, not meaning. Meaning stays in CLAUDE.md. -------
      "@typescript-eslint/naming-convention": [
        "error",
        {
          // Booleans read as assertions.
          selector: ["variable", "parameter", "classProperty", "typeProperty"],
          types: ["boolean"],
          format: ["PascalCase"],
          prefix: ["is", "has", "should", "can", "did", "will", "was", "are"],
        },
        {
          // No single letters or two letter abbreviations, with an escape
          // hatch for conventional loop and coordinate names.
          selector: ["variable", "parameter"],
          format: ["camelCase", "UPPER_CASE", "PascalCase"],
          leadingUnderscore: "allow",
          filter: { regex: "^(_|i|j|k|x|y|z|dx|dy|id|to|of|on|at|in|ft)$", match: false },
          custom: { regex: "^.{3,}$", match: true },
        },
        { selector: "typeLike", format: ["PascalCase"] },
        { selector: "enumMember", format: ["PascalCase"] },
      ],

      ...CEILINGS_AND_HYGIENE,
      "@typescript-eslint/only-throw-error": "error",
      "@typescript-eslint/prefer-promise-reject-errors": "error",
      // Flags fallbacks and guards for states the types say cannot happen.
      // This is the rule that catches defensive fallback drift.
      "@typescript-eslint/no-unnecessary-condition": "error",
      "unused-imports/no-unused-imports": "error",
      "simple-import-sort/imports": "error",
      "simple-import-sort/exports": "error",
    },
  },

  // The site and the browser tests are each checked against their own
  // TypeScript project, and the type aware linter has to be pointed at the
  // same project or it cannot resolve these files at all.
  {
    files: ["src/client/**/*.ts"],
    languageOptions: {
      parserOptions: {
        projectService: false,
        project: ["./tsconfig.site.json"],
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },
  {
    files: ["e2e/**/*.ts"],
    languageOptions: {
      parserOptions: {
        projectService: false,
        project: ["./e2e/tsconfig.e2e.json"],
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },

  // -------------------------------------------------------------------
  // Astro files: Astro's recommended rules, the same ceilings and hygiene,
  // and no set:html, the directive that switches escaping off. Linted without
  // type information: Astro's parser and the typed rules do not agree on a
  // project for the frontmatter. `astro check` (npm run typecheck) is what
  // type checks them.
  // -------------------------------------------------------------------
  ...astro.configs["flat/recommended"],
  {
    files: ["**/*.astro"],
    languageOptions: { parserOptions: { parser: tseslint.parser } },
    rules: {
      ...CEILINGS_AND_HYGIENE,
      "astro/no-set-html-directive": "error",
      "astro/no-unsafe-inline-scripts": "error",
    },
  },

  // -------------------------------------------------------------------
  // Import boundaries, enforced rather than remembered. Type only imports
  // are allowed through: a type carries no code into a bundle. The file sets
  // of these blocks are disjoint on purpose: a later block's options for the
  // same rule replace an earlier block's.
  // -------------------------------------------------------------------
  {
    files: PURE_DIRECTORIES.map(typescriptWithin),
    rules: {
      "@typescript-eslint/no-restricted-imports": [
        "error",
        {
          paths: restrictPackages(PURE_FORBIDDEN_PACKAGES, PURE_BOUNDARY_MESSAGE),
          patterns: [{ group: PURE_FORBIDDEN_MODULES, message: PURE_BOUNDARY_MESSAGE }],
        },
      ],
    },
  },
  {
    files: [typescriptWithin("src/client")],
    rules: {
      "@typescript-eslint/no-restricted-imports": [
        "error",
        {
          patterns: [{ group: CLIENT_FORBIDDEN_MODULES, message: CLIENT_BOUNDARY_MESSAGE }],
        },
      ],
    },
  },

  // -------------------------------------------------------------------
  // Tests. This block is what stops an agent making a red suite green by
  // weakening it.
  // -------------------------------------------------------------------
  {
    files: ["src/**/*.{test,spec}.ts", "src/**/testing/**/*.ts"],
    plugins: { vitest },
    rules: {
      ...vitest.configs.recommended.rules,
      "vitest/expect-expect": "error", // no assertion proves nothing
      "vitest/no-disabled-tests": "error", // skip and todo hide failing tests
      "vitest/no-focused-tests": "error", // .only stops the rest of the suite
      "vitest/no-commented-out-tests": "error", // a deleted test with extra steps
      "vitest/no-conditional-expect": "error", // an assertion that may never run
      "vitest/no-conditional-in-test": "error",
      "vitest/no-identical-title": "error",
      "vitest/valid-expect": "error",
      "vitest/no-standalone-expect": "error",

      // Tests may be long and repetitive. Clarity beats DRY here.
      "max-lines": "off",
      "max-lines-per-function": "off",
      "max-nested-callbacks": "off",
      // Fixtures legitimately need assertions the types cannot prove.
      "@typescript-eslint/no-non-null-assertion": "off",
      "@typescript-eslint/no-unsafe-assignment": "off",
    },
  },

  // The real browser tests. Playwright's own config refuses `.only` and
  // retries; the length ceilings are lifted for the same reason as above.
  {
    files: ["e2e/**/*.spec.ts"],
    rules: {
      "max-lines": "off",
      "max-lines-per-function": "off",
      "max-nested-callbacks": "off",
    },
  },

  // Root config and script files: outside the TS project on purpose, so they
  // get the recommended rules without the typed ones.
  {
    files: ["**/*.{js,mjs,cjs}"],
    extends: [js.configs.recommended],
    rules: { "no-console": "off" },
  },
  // The hook scripts run under Node and name the globals they use.
  {
    files: [".claude/hooks/**/*.mjs"],
    languageOptions: { globals: { process: "readonly" } },
  },
  // Root config files written in TypeScript need the TS parser (a type only
  // import is otherwise a syntax error), but not typed rules.
  {
    files: ["*.config.{ts,mts}"],
    extends: [js.configs.recommended, tseslint.configs.disableTypeChecked],
    languageOptions: { parser: tseslint.parser },
    rules: { "no-console": "off" },
  },

  // The command line scripts report to a terminal, which is their output.
  // This states where they run, not a relaxation: everything else still holds.
  {
    files: [typescriptWithin("src/scripts")],
    rules: { "no-console": "off" },
  },
);
