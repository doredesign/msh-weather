# Mt. St. Helens Weather & Snow

Snow at the Marble Mountain and Lone Butte sno-parks and weather on Mount St. Helens, refreshed twice a day. Live at https://msh-weather.nodecreek.com once plan 01 ships; until then the page is the Claude artifact saved in `reference/artifact-2026-12-02/`.

## Folders

| Folder                   | Holds                                                                       |
| ------------------------ | --------------------------------------------------------------------------- |
| `src/`                   | The Astro site (Tailwind) and the project record's command                  |
| `pipeline/`              | The Python refresh scripts (arrives with plan 01)                           |
| `state/`                 | Files the refresh commits back each run (arrives with plan 01)              |
| `docs/`                  | `Architecture.md`, `Data-sources.md`, and the project record in `docs/hub/` |
| `plans/`                 | Numbered plans and their table                                              |
| `mockups/`               | Plain HTML design rounds; `mockups/look/index.html` lists the look variants |
| `reference/`             | The old page, its data and its scripts as of 2026-12-02. Read only          |
| `e2e/`                   | Real browser tests (Playwright)                                             |
| `scripts/screenshot.mjs` | Headless phone, iPad and desktop screenshots of any page or file            |

## Run it locally

```zsh
cd /Users/peter/personal/msh-weather && npm install
cd /Users/peter/personal/msh-weather && npm run dev
```

The page fetches this run's JSON from `public/data/`. Until the refresh job exists, copy the old page's saved data there first (`climo.json` is already committed):

```zsh
cd /Users/peter/personal/msh-weather && node scripts/copy-reference-data.mjs
```

Then open the URL Astro prints. Add `?today=YYYY-MM-DD` to see the page as it would read on another date (the Climbers Bivouac callout shows for 14 days after the Forest Service's date), and `#climbing` for the climbing-season order. To look at the old page, serve its folder (its charts fetch their JSON, so `file://` won't do):

```zsh
cd /Users/peter/personal/msh-weather/reference/artifact-2026-12-02 && python3 -m http.server 8731 --bind 127.0.0.1
```

and open http://127.0.0.1:8731/index.html.

## Checks

```zsh
cd /Users/peter/personal/msh-weather && npm run verify
cd /Users/peter/personal/msh-weather && npx playwright test
cd /Users/peter/personal/msh-weather && npm run deploy:check
```

`verify` chains typecheck, lint and tests. The browser tests run at phone width, iPad (WebKit) and desktop. `deploy:check` builds and runs `wrangler deploy --dry-run`.

## Deploy (Peter runs this)

```zsh
cd /Users/peter/personal/msh-weather && npm run deploy
```

`wrangler.jsonc` pins `account_id` to the Cloudflare account that holds the nodecreek.com zone, so the deploy can't land in another account, and serves the Worker on the custom domain `msh-weather.nodecreek.com`.

## The project record

`npm run hub -- lint` checks the records in `docs/hub/`; `npm run hub -- q questions --status open` lists open questions.
