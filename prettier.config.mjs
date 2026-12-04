// GATE FILE, and the mildest of the set: formatting only, so nothing here can
// hide a bug. It is guarded because a formatting change rewrites every file it
// touches, which buries the real diff, and because this config keeps Peter's
// editor and the agent's writes producing identical output.
//
// A .mjs file rather than .prettierrc.json only so it can carry this comment.
//
// Two plugins: Astro's, so .astro files are formatted at all, and Tailwind's,
// which sorts class lists into one canonical order, so the same utilities
// never appear in two orders and a diff shows only real style changes. The
// Tailwind plugin must come last.
//
// Writes here are blocked by a PreToolUse hook in .claude/settings.json. Say
// what you were about to change and why, and let Peter decide.

/** @type {import("prettier").Config} */
export default {
  semi: true,
  singleQuote: false,
  trailingComma: "all",
  printWidth: 100,
  tabWidth: 2,
  plugins: ["prettier-plugin-astro", "prettier-plugin-tailwindcss"],
  overrides: [{ files: "*.astro", options: { parser: "astro" } }],
};
