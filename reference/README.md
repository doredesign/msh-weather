# The old page, as of 2026-12-02

The Claude artifact "Mt. St. Helens Weather & Snow" (its page, data and the Python scripts its refresh ran), exported 2026-12-03. Plan 01 ports it; its acceptance bar is matching what this page shows. Read only: never edited, never imported.

One change from the export: the NWAC mountain weather summary was removed from `forecasters.json` and from the `forecasters` field of `forecast.json`, because NWAC's terms forbid scraping its forecast and this repo is public (ADR-0002).

To view it, serve this folder (its charts fetch their JSON):

```zsh
cd /Users/peter/personal/msh-weather/reference/artifact-2026-12-02 && python3 -m http.server 8731 --bind 127.0.0.1
```

and open http://127.0.0.1:8731/index.html.
