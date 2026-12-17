// The written sections: the NWS discussion in its own words, AI summaries of
// forecasters and reports (labeled, with source and date), the SNOTEL table,
// and the climbing-season sno-park line. Every fetched or AI-written string is
// set as text.

import type { NotesPart } from "../lib/dataShapes";
import { formatInches } from "../lib/format";
import type { DiscussionText, NoteCard } from "../lib/pageText";
import {
  forecasterNotes,
  parkOneLine,
  parksLineMark,
  reportCards,
  REPORTS_EMPTY_LINE,
  reportsChecked,
  stationRows,
  stationsPeek,
} from "../lib/pageText";
import { AI_SUMMARY_LABEL } from "../lib/settings";
import { byId, byIdOf, externalLink, LINK_CLASS, make, replaceChildren } from "./dom";
import { MARK_PLACE, markNodes } from "./estimateMarkView";
import type { EstimateState } from "./state";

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

// The NWS forecast discussion's card: its words, or why there are none.
export function renderDiscussion(discussion: DiscussionText): void {
  byId("afd-issued").textContent = discussion.issued;
  byId("afd-synopsis").textContent = discussion.synopsis;
  replaceChildren(
    byId("afd-cascades"),
    discussion.cascades.map((paragraph) => make("p", "", [paragraph])),
  );
  // With no discussion there is nothing to open and no link to give.
  byId("afd-more").hidden = discussion.url === null;
  if (discussion.url !== null) byIdOf("afd-link", HTMLAnchorElement).href = discussion.url;
}

// The forecasters' notes, or the line saying why they are missing.
export function renderForecasterNotes(notes: NotesPart | string): void {
  replaceChildren(
    byId("fnotes"),
    typeof notes === "string"
      ? [make("p", "text-mute", [notes])]
      : forecasterNotes(notes).map(noteCard),
  );
}

export function renderReports(state: EstimateState, notes: NotesPart): void {
  const cards = reportCards(notes, state.estimate.parks[state.park], state.park);
  replaceChildren(
    byId("reports"),
    cards.length === 0 ? [make("p", "text-mute", [REPORTS_EMPTY_LINE])] : cards.map(noteCard),
  );
  byId("reports-checked").textContent = reportsChecked(notes);
}

export function renderStations(state: EstimateState): void {
  const rows = stationRows(state.estimate);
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

export function renderParksLine(state: EstimateState): void {
  const park = state.estimate.parks[state.park];
  const mark = parksLineMark(park);
  replaceChildren(byId("parks-line"), [
    parkOneLine(park),
    ...(mark === null ? [] : [" ", ...markNodes(mark, MARK_PLACE.PARKS)]),
  ]);
}
