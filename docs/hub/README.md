# Project record

The durable record of this project: what was decided and why, what is still open and who can answer it, what could go wrong, and what happened in each working session. It lives in the repo as Markdown with YAML frontmatter, one file per record, so it is readable, diffable, and needs no service.

Started 2026-12-03.

## The map

Every register is listed here. Nothing lives outside this list. **Tier 1** is read every working session, **Tier 2** when working in that area, **Tier 3** is reference.

| Register                     | What it is for                                                                                                               | Write when                                                               | Read when                                                                                 | Tier |
| ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------- | ---- |
| [`decisions/`](decisions/)   | One file per decision, in MADR style: context, options weighed, outcome, consequences. Ids `ADR-0001`                        | A decision is made, revisited, or superseded                             | Before building in that area, and before proposing anything that might re-decide it       | 1    |
| [`questions/`](questions/)   | One file per open question, routed to the person who can answer it. Ids `Q-0001`                                             | The moment a question occurs, and on fan out                             | At the start of a session, and before any conversation with the person who owes an answer | 1    |
| [`risks/`](risks/)           | One file per risk, blocker or dependency, with likelihood, impact and mitigation. Ids `R-0001`                               | A risk surfaces or changes, on fan out. Check for an existing file first | At reviews and before a major build step                                                  | 2    |
| [`sessions/`](sessions/)     | One file per working session: summary, hours, and the ids of what it decided, opened, closed and raised. Ids `2026-12-03-01` | At the end of every session that produced a result (Rule 4)              | Rarely browsed; read when reconstructing what happened                                    | 3    |
| [`_templates/`](_templates/) | A starting file for each register                                                                                            | When a register's fields change                                          | Before writing a new record                                                               | 3    |

The shape of the code is `docs/Architecture.md`; the sequence of work is `plans/`. Those are not registers here, and this record does not repeat them.

## Operating rules

1. **One fact, one home.** A fact is written once. If it already has a home, link to it.
2. **The record is authoritative** for decisions, questions, risks and session history. Where the code or another document disagrees with an accepted decision, the decision wins until a new one supersedes it.
3. **Accepted decisions are not edited.** Change one by writing a new decision that supersedes it: the new file sets `supersedes`, the old one gets `status: superseded` and `superseded-by`. Only those two fields of an accepted decision ever change. A **proposed** decision is one a session made on its own judgment and built on; Peter accepts or rejects it, and until he does it is what the code does.
4. **Fan out discipline.** At the end of a session that produced a result, write it out in one pass: a session file; a decision for anything decided; a question for anything unanswered, routed to who can answer it; a risk for anything that could go wrong (updating an existing one if it is already there). In the same pass, sweep the open questions the session bears on and answer or drop them, with the date and the answer. Closing answered questions is part of the session, not a later cleanup.
5. **Use the templates and keep the frontmatter valid.** `npm run hub -- lint` checks every record: required fields, allowed values, id patterns, file names, unique ids, and that answered questions carry their answer. A hook runs it on every write under `docs/hub/`.
6. **Query rather than scan.** `npm run hub -- q questions --status open --ask peter`, `npm run hub -- q decisions --topics hosting`.
7. **No secrets in the record.** API keys, tokens and account credentials never land here. Account ids that are not secret (a Cloudflare account id) may.

## Fields

The allowed values live in `src/scripts/hub/hubSchema.ts`, the one home of the record's enums.

- **Decision:** `id`, `title`, `status` (proposed, accepted, superseded, rejected), `date`, `decision-makers`, `topics`, optional `supersedes` and `superseded-by`.
- **Question:** `id`, `title`, `status` (open, answered, dropped), `ask` (who can answer), `raised`, `topics`, and once answered, `answered` (the date) and `answer`.
- **Risk:** `id`, `title`, `status` (open, mitigating, realized, closed), `likelihood` and `impact` (low, medium, high), `topics`, `mitigation`.
- **Session:** `id`, `date`, `summary`, optional `hours`, and the lists `decisions`, `questions-opened`, `questions-closed`, `risks`.

Topics in use: `architecture`, `hosting`, `pipeline`, `data-sources`, `licensing`, `estimate`, `forecast`, `notes`, `ui`, `testing`, `security`, `process`.

## Vocabulary

Use these words exactly, in code and in prose.

- **Sno-park:** one of the two Washington State Parks winter parking lots the page reports on, Marble Mountain (2,700 ft) and Lone Butte (3,160 ft). Never a resort, a lot alone, or a trailhead.
- **Estimate:** the snow depth the page shows at a sno-park, worked out one of two ways (ADR-0023): the newest usable **reported depth**, carried forward by how much the formula moved since its date, or, with none, the **formula estimate** from nearby SNOTEL stations by a fitted formula. Either way it carries the formula's **typical error**. There is no gauge at either sno-park, so the page never calls it a measurement. How each one was worked out is its **basis**.
- **Reported depth:** a snow depth at a sno-park that a person on the ground wrote into a page (the Forest Service's sno-park pages, the Mount St. Helens Institute's conditions report), with its date, read by a fixed pattern and never by Claude. Not a measurement by us; Q-0020 asks how the Forest Service gets its number.
- **Inches on the page:** digits and "in", everywhere: readouts, charts, sentences ("6 in", "give or take 8 in", "2 in new snow"). Never an inch mark (`"`), and never "inches" after a number; the word is spelled out only without one ("about an inch for each inch of rain"). A change is "up 9 in" or "down 1.6 in", never "9 in more" or "1.6 in less". A source's own wording of a depth is never quoted on the page: the page gives the number read from it and links the source (Peter, 2026-12-16).
- **Verdict:** the plain word an estimate earns from fixed thresholds: good, fair, thin, or not enough snow. The thresholds have one home in the code.
- **Projection:** the rough path of the estimate through the next seven days, from the forecast snow, melt and rain. Its **projection range** runs from the lowest to the highest model.
- **SNOTEL station:** an NRCS automated snow site whose readings feed the estimate or give context. Called a station, never a sensor or a gauge.
- **Model run:** one issue of a weather model (GFS, HRRR, ECMWF IFS, ECMWF AIFS) or of the NWS gridpoint forecast, named by its start time. The **middle forecast** is the median across them; the **range** runs from the lowest to the highest.
- **Level:** one of the elevations the mountain forecast is worked out for: summit, mid-mountain and base.
- **Forecaster note:** a short summary, in its own words, of what a human forecaster (NWS, Cliff Mass) wrote, with the source's name, date and link, labeled as written by AI. NWAC is linked, never summarized (ADR-0002). A **report** is the same for written conditions from the Mount St. Helens Institute and WA State Parks.
- **Season view:** the page's order for the time of year: **winter** leads with the sno-parks, **climbing season** with Climbers Bivouac access and summit weather.
- **Refresh:** one twice daily run that fetches every source, recomputes the estimate and forecast, and publishes the data.

## People

- **peter:** Peter Dore. Builder, owner and operator. Decides everything; answers every question unless routed elsewhere.
- **claude:** a Claude Code session. Builds, and records what it decided on its own judgment as proposed decisions for Peter.
