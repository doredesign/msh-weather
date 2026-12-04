// The written sections: the NWS discussion in its own words, AI summaries of
// forecasters and reports (labeled, with source and date), the SNOTEL table,
// the climbing-season sno-park line, and the sno-park switches. Every fetched
// or AI-written string is set as text.

import { formatInches } from "../lib/format";
import type { NoteCard } from "../lib/pageText";
import {
  discussionIssued,
  forecasterNotes,
  parkShortName,
  parksOneLine,
  reportCards,
  reportsChecked,
  stationRows,
  stationsPeek,
} from "../lib/pageText";
import { AI_SUMMARY_LABEL, PARK_KEYS } from "../lib/settings";
import { byId, byIdOf, externalLink, LINK_CLASS, make, replaceChildren, setPressed } from "./dom";
import type { PageActions, PageState } from "./state";

const PARK_ATTRIBUTE = "data-pk";
const PILL =
  "rounded-full px-3.5 py-1.5 whitespace-nowrap text-mute hover:text-ink aria-pressed:bg-ink aria-pressed:text-white";

function noteCard(note: NoteCard): HTMLElement {
  return make("figure", "rounded-xl border border-line bg-sheet p-5", [
    make("p", "font-display text-lg font-bold", [note.heading]),
    make("blockquote", "mt-2 leading-relaxed", [note.text]),
    make("figcaption", "mt-3 text-sm text-mute", [
      make("span", "font-medium text-ink", [AI_SUMMARY_LABEL]),
      " ",
      externalLink(note.url, note.source, LINK_CLASS),
      `, ${note.when}`,
    ]),
  ]);
}

export function renderForecasters(state: PageState): void {
  const forecast = state.page.forecast;
  byId("afd-issued").textContent = discussionIssued(forecast);
  byId("afd-synopsis").textContent = forecast.afd.synopsis;
  replaceChildren(
    byId("afd-cascades"),
    forecast.afd.cascades.map((paragraph) => make("p", "", [paragraph])),
  );
  byIdOf("afd-link", HTMLAnchorElement).href = forecast.afd.url;
  replaceChildren(byId("fnotes"), forecasterNotes(forecast).map(noteCard));
}

export function renderReports(state: PageState): void {
  const cards = reportCards(state.page.data);
  replaceChildren(
    byId("reports"),
    cards.length === 0
      ? [make("p", "text-mute", ["No written reports collected for the sno-parks yet."])]
      : cards.map(noteCard),
  );
  byId("reports-checked").textContent = reportsChecked(state.page.data);
}

export function renderStations(state: PageState): void {
  const rows = stationRows(state.page.data);
  byId("st-peek").textContent = stationsPeek(rows);
  replaceChildren(
    byId("stations"),
    rows.map((row) =>
      make("tr", "border-b border-line last:border-0", [
        make("td", "py-2.5 pr-4", [externalLink(row.url, row.name, LINK_CLASS)]),
        make("td", "py-2.5 pr-4 text-right tabular-nums", [row.elevation]),
        make(
          "td",
          `py-2.5 pr-4 text-right tabular-nums ${(row.depth ?? 0) >= 1 ? "font-semibold text-cyan-dim" : ""}`,
          [`${formatInches(row.depth)} in`],
        ),
        make("td", "py-2.5 pr-4 text-right tabular-nums", [row.change]),
        make("td", "py-2.5 text-mute", [row.use]),
      ]),
    ),
  );
}

export function renderParksLine(state: PageState): void {
  byId("parks-line").textContent = parksOneLine(state.page.data);
}

export function renderParkToggles(state: PageState, actions: PageActions): void {
  for (const box of document.querySelectorAll("[data-park-toggle]")) {
    replaceChildren(
      box,
      PARK_KEYS.map((key) => {
        const button = make("button", PILL, [parkShortName(state.page.data.parks[key])]);
        button.type = "button";
        button.setAttribute(PARK_ATTRIBUTE, key);
        setPressed(button, key === state.park);
        button.addEventListener("click", () => {
          actions.pickPark(key);
        });
        return button;
      }),
    );
  }
}
