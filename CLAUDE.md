# Mt. St. Helens Weather & Snow

A free public page on snow at the Marble Mountain and Lone Butte sno-parks and weather on Mount St. Helens, at `msh-weather.nodecreek.com`. Owner, builder and operator: Peter Dore. The repo is public on GitHub.

This file holds two kinds of thing: routing to the documents that carry the detail, and the rules that have to be in context on every call to work at all. It carries nothing else, because it is read every time and the things it points at are not. Do not answer a question from this file that one of the documents below answers properly.

## Start here

The project record lives in the repo, in `docs/hub/`. **`docs/hub/README.md` is its entry point:** the map of every register, the operating rules, the vocabulary, and the people. Read it at the start of a session that will decide, record, or pick up work. It is authoritative for decisions, open questions, risks, and what happened in each session.

## Read before you write

| If you are                                         | Read                                                                                                                                                       |
| -------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Changing anything structural                       | `docs/Architecture.md`, then the decisions in `docs/hub/decisions/`                                                                                        |
| Picking up a piece of work                         | `plans/README.md`, then the plan file                                                                                                                      |
| Recording a decision, question, risk or session    | `docs/hub/README.md`, then the template in `docs/hub/_templates/`                                                                                          |
| Naming anything, in code or on the page            | The Vocabulary section of `docs/hub/README.md`                                                                                                             |
| Adding, changing or crediting a data source        | `docs/Data-sources.md`                                                                                                                                     |
| Changing how the page looks                        | `mockups/look-3/1-two-numbers.html` (ADR-0006), then the Tailwind theme tokens                                                                             |
| Checking what the old page did                     | `reference/artifact-2026-12-02/` (read only, never edited)                                                                                                 |
| Writing or running a real browser test             | `e2e/README.md`                                                                                                                                            |
| Setting up, running locally, or preparing a deploy | `README.md`                                                                                                                                                |
| Changing a number, chart or rule the page shows    | `src/lib/README.md` (pure logic; `settings.ts` holds every setting)                                                                                        |
| Changing what the browser does on the page         | `src/client/README.md`                                                                                                                                     |
| Changing a section's markup                        | `src/components/README.md`, then `src/layouts/` and `src/pages/`                                                                                           |
| Changing the theme tokens                          | `src/styles/README.md`                                                                                                                                     |
| Changing what the Worker serves or its cron        | `src/lib/dataRoute.ts`, `src/lib/refreshDispatch.ts`, then `wrangler.jsonc`                                                                                |
| Changing the 3D view's ground or its routes        | `plans/03-turn-the-mountain.md`, then `scripts/mountain-setup.py --ground <id>` and `mountains/<id>/setup.json` (it writes `r2/`; see README, Ground data) |
| Changing the share image (link previews)           | `plans/07-share-image.md`, then `src/pages/share.astro` and `scripts/share-image.mjs`                                                                      |
| Changing a mountain's settings, or adding one      | `mountains/README.md`, then `plans/08-more-mountains.md`                                                                                                   |
| Changing the refresh pipeline or its schedule      | `pipeline/README.md`, then `.github/workflows/refresh.yml`                                                                                                 |
| Creating the bucket, tokens or GitHub secrets      | `docs/One-time-setup.md` (Peter runs every command in it)                                                                                                  |

Each directory under `src/` and `pipeline/` has a README of its own. A plan that lands a directory adds it to this table in the same change.

So that a session which reads nothing else is not lost: twice a day the Worker's cron starts a GitHub Actions job that fetches SNOTEL snow depths, five weather models and the National Weather Service forecast, estimates the depth at each sno-park from nearby SNOTEL stations, and has Claude summarize five written sources in a sentence or two each. **The acceptance bar is the old page (`reference/artifact-2026-12-02/`): every number and chart it showed, from the same sources, in the new look, at phone, iPad and desktop widths.** The site is Astro, styled only with Tailwind, served by one Cloudflare Worker; the pipeline is Python. Plan 01 moved it here from a Claude artifact.

## Always

- **Every data source is one we may use, and the page credits it.** `docs/Data-sources.md` records each source's license or terms, the credit it needs, and any fetch limits. A new source gets its row there before any code fetches it.
- **Formulas, not guesses.** Every number on the page comes from a rule in the pipeline over fetched data. The Claude API only summarizes written sources into prose; it never produces a number the page shows as a measurement or forecast.
- **Model output and fetched text are untrusted.** They are rendered as escaped text, never with `innerHTML` or `set:html`, and checked against a fixed shape before they are stored.
- **The API key never enters the repo.** No `.env` with a value, no example with a real key, nothing printed. It lives only in the GitHub environment secret named in plan 01.
- **Tailwind for all styling.** Theme tokens live in one `@theme` block; no hand-written CSS rules beyond it, and no `!important`.
- **Gate files change only through Peter, whatever the tool.** `eslint.config.mjs`, every `tsconfig*.json`, `vitest.config.ts`, `playwright.config.ts`, `prettier.config.mjs`, `.prettierignore`, `package.json`, `.claude/settings.json` and `.claude/hooks/`. Two hooks refuse the change, one on Write and Edit and one on Bash. Adding or removing a dependency counts. If a hook refuses you, that is the answer: say what you were about to change and why, and wait.
- **Never touch git.** Print the commands for Peter to run.
- **Never deploy, and never change anything remote.** Print the commands for Peter to run: `npx wrangler deploy`, `npm run deploy`, `wrangler secret put`, `wrangler r2 ...` against the real account, `gh secret set`, `gh variable set`, and triggering the refresh workflow. `npm run deploy:check` (build and dry run) is the session's.
- **Pushing to GitHub deploys:** no. The Worker is deployed by hand with `npx wrangler deploy`; no Workers Builds or Pages project is connected to the repo.
- **Kill any dev server you start**, then confirm with `lsof -nP -iTCP:<port> -sTCP:LISTEN`.

## Code and Design

Type checking, linting, and tests enforce most of this repo's standards mechanically. Run them and fix what they report. The rules below are the ones no tool can check. They are not optional.

- **Naming.** Name what a thing is (`parkDepthSeries`, not `data`) and functions for their effect (`fetchSnotelDepths`). Use the Vocabulary in `docs/hub/README.md` exactly: a sno-park is never a lot or a trailhead in code; an estimate is never a measurement. No `utils`, `helpers` or `services` directories.
- **No abstraction until the third real usage.** Keep logic pure: network, files and the clock are passed in from the edges.
- **Make invalid states unrepresentable**; no defensive fallbacks for impossible states; fail loudly with the operation, the source and the inputs in the error.
- **Never compare against string literals.** Named constants, at the source and the destination, even for a third party's field names.
- **Every setting has one home**: model names, station ids, elevations, thresholds, schedules and URLs are named constants in one module each, imported everywhere they are used.
- **Tests.** Every behavior change ships with tests. A bug fix starts with a failing test that shows what a reader would see go wrong. Mock only the network, files and clock. Never weaken an assertion to make a failure go away.
- **Scope.** List the files you will change before you start. Stop and propose a plan first for any change to `wrangler.jsonc`, the Worker entry, the refresh workflow, anything that touches the API key, or the estimate math in `pipeline/`. No drive by edits. Ask before adding a dependency.

### Before reporting complete

Run `npm run verify`. It chains typecheck, lint and tests and stops at the first stage that fails; report which stage you reached and what it said. After a change under `src/` that a reader can see, or under `e2e/`, also run `npx playwright test` and report both. After a change to `wrangler.jsonc`, `astro.config.mjs` or the Worker entry, also run `npm run deploy:check`. Before printing a commit command, run `node scripts/check-commit.mjs` with the same files the command adds (or `--all` for everything uncommitted, plus `--patch <file>` for each gate patch Peter has yet to apply); it runs the pre-commit hook's tasks on exactly what the commit will contain, and must report that the hook would pass. The hook itself can't be run here (it writes to git), and a check on the working tree can pass while it fails. Do not claim completion with any of them failing or unrun. Then state what changed, what you tested, what you did not, and any assumption, and fan out to the record (`docs/hub/README.md`).

## Style

- No em dashes and no double dashes anywhere: code comments, prose, and the page. Rephrase instead.
- Page copy is plain and short, in words a skier or climber uses.
- Distinguish what is recorded, what is inferred, and what is assumed.
- Never guess about a product, vendor, API, license or price. Check the source.
- `TODOs.md` at the root is Peter's. Never edit it.
