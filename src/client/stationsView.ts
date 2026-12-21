// Snow at the stations (plan 14): the marks over the relief map, the skyline
// with its stakes, the line naming the picked station, and the list of
// stations and sno-parks, highest first. Picking a station here only marks
// it; its readings open through stationsSection.ts, over the page.

import type { EstimatePart } from "../lib/dataShapes";
import type { EstimateMark } from "../lib/estimateBasis";
import { estimateMark } from "../lib/estimateBasis";
import { stationMap } from "../lib/stationMap";
import { STATION_KEY_ATTRIBUTE } from "../lib/stationMarks";
import { stationProfile } from "../lib/stationProfile";
import type { StationNow } from "../lib/stationReadings";
import type { StationRange } from "../lib/stationSettings";
import type { ParkEntry, StationEntry, StationsModel } from "../lib/stationsModel";
import { listRows, marksOf, stationOf } from "../lib/stationsModel";
import {
  changeWords,
  degrees,
  elevationAndPlace,
  feet,
  giveOrTake,
  inches,
  noDepthSince,
  stationsIntro,
  stretchNote,
} from "../lib/stationText";
import { byId, make, renderSvg, replaceChildren } from "./dom";
import { MARK_PLACE, markNodes } from "./estimateMarkView";

// What the section draws from: this run's stations, and what the reader picked.
export interface StationsView {
  model: StationsModel;
  // The estimate part, for the sno-parks' give or take; null when it could not be read.
  estimate: EstimatePart | null;
  selected: string;
  range: StationRange;
  isOpen: boolean;
}

export interface StationsActions {
  pick: (key: string) => void;
  open: (key: string) => void;
  close: () => void;
  step: (steps: -1 | 1) => void;
  pickRange: (range: StationRange) => void;
}

const PICKED = "data-picked";
const ROW_CLASS =
  "flex w-full cursor-pointer items-center gap-3 px-4 py-3 text-left hover:bg-snow data-[picked=true]:bg-ice";
const ARROW = {
  UP: "M5 1l4 5H6v3H4V6H1z",
  DOWN: "M5 9l4-5H6V1H4v3H1z",
  NEXT: "M1 1l6 6-6 6",
} as const;
const CHIP = {
  UP: "bg-ice text-cyan-dim",
  DOWN: "bg-rose-wash text-rose-dim",
  FLAT: "bg-night-shade text-mute",
} as const;

function icon(path: string, viewBox: string, className: string, isStroke: boolean): SVGElement {
  const paint = isStroke
    ? {
        fill: "none",
        stroke: "currentColor",
        "stroke-width": 1.75,
        "stroke-linecap": "round",
        "stroke-linejoin": "round",
      }
    : { fill: "currentColor" };
  return renderSvg({
    tag: "svg",
    attrs: { viewBox, class: className, "aria-hidden": "true" },
    children: [{ tag: "path", attrs: { d: path, ...paint }, children: [] }],
  });
}

function chipLook(rounded: number): string {
  if (rounded === 0) return CHIP.FLAT;
  return rounded > 0 ? CHIP.UP : CHIP.DOWN;
}

// "up 8 in" as a small chip; nothing when there is no earlier reading to compare.
export function changeChip(change: number | null): HTMLElement | null {
  const words = changeWords(change);
  if (change === null || words === null) return null;
  const rounded = Math.round(change);
  const chip = make(
    "span",
    `inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${chipLook(rounded)}`,
  );
  if (rounded !== 0)
    chip.append(icon(rounded > 0 ? ARROW.UP : ARROW.DOWN, "0 0 10 10", "size-2.5", false));
  chip.append(words);
  return chip;
}

// A row's two lines: a name and a number, then a place and what goes with the number.
function twoLines(first: Node, number: Node, second: Node, extra: Node): HTMLElement {
  return make("span", "block min-w-0 flex-1", [
    make("span", "flex items-baseline justify-between gap-3", [first, number]),
    make("span", "mt-0.5 flex items-center justify-between gap-3", [second, extra]),
  ]);
}

function depthExtra(now: StationNow): HTMLElement {
  const change = now.isDepthOld
    ? make("span", "text-xs text-rose-dim", [noDepthSince(now)])
    : changeChip(now.change24);
  return make("span", "flex shrink-0 items-center gap-2.5", [
    ...(change === null ? [] : [change]),
    make("span", "w-9 text-right text-sm text-ink-soft tabular-nums", [degrees(now.temp)]),
  ]);
}

function stationRow(entry: StationEntry, actions: StationsActions): HTMLElement {
  const now = entry.series.now;
  const button = make("button", ROW_CLASS, [
    twoLines(
      make("span", "truncate text-[0.95rem] font-semibold", [entry.name]),
      make(
        "span",
        `shrink-0 font-display text-lg font-bold tabular-nums ${now.isDepthOld ? "text-mute" : ""}`,
        [inches(now.depth)],
      ),
      make("span", "truncate text-sm text-mute", [elevationAndPlace(entry.elevFt, entry.place)]),
      depthExtra(now),
    ),
    icon(ARROW.NEXT, "0 0 8 14", "h-3.5 w-2 shrink-0 text-mute", true),
  ]);
  button.type = "button";
  button.setAttribute(STATION_KEY_ATTRIBUTE, entry.key);
  button.addEventListener("click", () => {
    actions.open(entry.key);
  });
  return button;
}

// The page's give or take chip, which opens how the estimate was worked out;
// plain words when this run's data has no such account; nothing with no error.
function parkExtra(entry: ParkEntry, mark: EstimateMark | null): (Node | string)[] {
  if (mark !== null) return markNodes(mark, MARK_PLACE.STATIONS, mark.chip, `-${entry.key}`);
  return entry.giveOrTake === null ? [] : [giveOrTake(entry.giveOrTake)];
}

// A sno-park's row: an estimate, so quieter, with the page's give or take chip.
function parkRow(entry: ParkEntry, estimate: EstimatePart | null): HTMLElement {
  const mark = estimate === null ? null : estimateMark(estimate.parks[entry.key]);
  const name = make(
    "span",
    "flex min-w-0 items-center gap-2 text-[0.95rem] font-medium text-ink-soft",
    [
      make(
        "span",
        "inline-block size-2 shrink-0 rotate-45 rounded-[2px] border-2 border-ink bg-sheet",
      ),
      make("span", "truncate", [entry.name]),
    ],
  );
  return make("div", "flex items-center gap-3 py-3 pr-9 pl-4", [
    twoLines(
      name,
      make("span", "shrink-0 font-display text-lg font-bold text-ink-soft tabular-nums", [
        inches(entry.estimate),
      ]),
      make("span", "text-sm text-mute", [`${feet(entry.elevFt)}, estimated`]),
      make("span", "shrink-0 text-sm text-mute", parkExtra(entry, mark)),
    ),
  ]);
}

export function renderStationsList(view: StationsView, actions: StationsActions): void {
  replaceChildren(
    byId("stations-list"),
    listRows(view.model).map((row) =>
      make("div", "border-b border-line last:border-b-0", [
        row.station === null ? parkRow(row.park, view.estimate) : stationRow(row.station, actions),
      ]),
    ),
  );
  byId("stations-sub").textContent = stationsIntro(view.model.stations.length, view.model.asOf);
}

// The line under the pictures, and which row is the picked one.
export function renderPicked(view: StationsView): void {
  const picked = stationOf(view.model, view.selected);
  const now = picked.series.now;
  byId("stations-picked-name").textContent = picked.name;
  byId("stations-picked-place").textContent = elevationAndPlace(picked.elevFt, picked.place);
  const depth = byId("stations-picked-depth");
  depth.textContent = inches(now.depth);
  depth.classList.toggle("text-mute", now.isDepthOld);
  for (const row of byId("stations-list").querySelectorAll(`[${STATION_KEY_ATTRIBUTE}]`)) {
    row.setAttribute(PICKED, String(row.getAttribute(STATION_KEY_ATTRIBUTE) === view.selected));
  }
}

function wirePicks(drawing: SVGElement, actions: StationsActions): void {
  for (const mark of drawing.querySelectorAll<SVGElement>(`[${STATION_KEY_ATTRIBUTE}]`)) {
    const key = mark.getAttribute(STATION_KEY_ATTRIBUTE);
    if (key === null) continue;
    mark.addEventListener("click", () => {
      actions.pick(key);
    });
    mark.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      actions.pick(key);
    });
  }
}

// Redraws a picture and puts the keyboard's focus back on the mark it was on.
function redraw(host: HTMLElement, drawing: SVGElement): void {
  const focused = host.contains(document.activeElement)
    ? (document.activeElement?.getAttribute(STATION_KEY_ATTRIBUTE) ?? null)
    : null;
  replaceChildren(host, [drawing]);
  if (focused === null) return;
  host.querySelector<SVGElement>(`[${STATION_KEY_ATTRIBUTE}="${focused}"]`)?.focus();
}

// The map's marks and the profile, at one width, so a dot sits above its stake.
export function drawStationPictures(
  view: StationsView,
  actions: StationsActions,
  width: number,
): void {
  const marks = marksOf(view.model, width, view.selected);
  const map = renderSvg(stationMap(marks));
  const profile = stationProfile(marks);
  const stakes = renderSvg(profile.node);
  wirePicks(map, actions);
  wirePicks(stakes, actions);
  redraw(byId("stations-map"), map);
  redraw(byId("stations-profile"), stakes);
  byId("stations-stretch").textContent = stretchNote(profile.stretch);
}
