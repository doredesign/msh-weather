// Saying when (plan 11, stage F; layout 4, "with the satellite line"). With
// every part fresh the page shows the one line it always has ("Refreshed Dec
// 17, 5:09 AM") and nothing else. A part older than the newest by more than
// PART_STALE_AFTER_MS was held back by the refresh: the header line names it,
// the words atop the page's sections say which part is older and why, and each
// section it feeds carries a quiet "Not updated since" tag. Nothing more, and
// only while it is true.

import { PART_STALE_AFTER_MS } from "./dataParts";
import { formatMoment, listJoin, MOMENT_STYLE } from "./format";
import type { PagePartId, UnreadPart } from "./pageParts";
import { newestTime, PAGE_PART, PAGE_PART_IDS, PART_PROBLEM } from "./pageParts";
import { refreshedText } from "./pageText";
import type { Section } from "./seasonView";
import { SECTION } from "./seasonView";
import { pacificDate, pacificHour } from "./sunAndClock";

// What each part is called on the page: short in the header line, in full in
// the words atop the page's sections.
const PART_WORDS: Record<PagePartId, { short: string; full: string }> = {
  [PAGE_PART.ESTIMATE]: { short: "snow depths", full: "snow depths" },
  [PAGE_PART.FORECAST]: { short: "forecast", full: "forecast" },
  [PAGE_PART.NOTES]: { short: "reports", full: "forecasters and reports" },
  [PAGE_PART.BIVOUAC]: { short: "Bivouac status", full: "Climbers Bivouac status" },
  [PAGE_PART.STATIONS]: { short: "station readings", full: "station readings" },
};

// The attribute on each section heading's tag (src/components/SectionTitle.astro).
export const STAMP_ATTRIBUTE = "data-stamp";

// The parts whose age each section's tag says. The Bivouac status dates
// itself where it shows ("Checked Dec 16"), so it tags no section.
export const SECTION_STAMP_PARTS: Record<Section, readonly PagePartId[]> = {
  [SECTION.MOUNTAIN]: [PAGE_PART.FORECAST],
  [SECTION.SEVEN_DAY]: [PAGE_PART.ESTIMATE, PAGE_PART.FORECAST],
  [SECTION.SNOW_DEPTH]: [PAGE_PART.ESTIMATE],
  [SECTION.STATIONS]: [PAGE_PART.STATIONS],
  [SECTION.FORECASTERS]: [PAGE_PART.NOTES],
  [SECTION.REPORTS]: [PAGE_PART.NOTES],
  [SECTION.PARKS]: [],
  [SECTION.MORE]: [PAGE_PART.ESTIMATE],
};

// The parts each section cannot draw without; it shows a line in their place.
// The forecasters' section draws the discussion and the notes on their own,
// and the stations section draws the sno-parks' estimates only when it has them.
export const SECTION_NEEDS: Record<Section, readonly PagePartId[]> = {
  [SECTION.MOUNTAIN]: [PAGE_PART.FORECAST],
  [SECTION.SEVEN_DAY]: [PAGE_PART.ESTIMATE, PAGE_PART.FORECAST],
  [SECTION.SNOW_DEPTH]: [PAGE_PART.ESTIMATE],
  [SECTION.STATIONS]: [PAGE_PART.STATIONS],
  [SECTION.FORECASTERS]: [],
  [SECTION.REPORTS]: [PAGE_PART.NOTES, PAGE_PART.ESTIMATE],
  [SECTION.PARKS]: [PAGE_PART.ESTIMATE],
  [SECTION.MORE]: [PAGE_PART.ESTIMATE],
};

export interface HeldPart {
  part: PagePartId;
  refreshedUtc: string;
}

export interface Freshness {
  // When the newest part was refreshed: the page's "Refreshed" time.
  newestUtc: string;
  // Each part held back, in the page's fixed order.
  held: readonly HeldPart[];
}

const ageMs = (from: string, to: string): number => Date.parse(to) - Date.parse(from);

// The Bivouac status comes from the same forecast.json as the forecast, so
// held back with it (the same time) it is the forecast held back, and the page
// names the forecast alone. Held back on its own, it is named.
function isHeldWithForecast(held: HeldPart, all: readonly HeldPart[]): boolean {
  return (
    held.part === PAGE_PART.BIVOUAC &&
    all.some(
      (other) => other.part === PAGE_PART.FORECAST && other.refreshedUtc === held.refreshedUtc,
    )
  );
}

// Which parts were held back, from when each part that was read was
// refreshed; null when no part was read at all.
export function partFreshness(times: Partial<Record<PagePartId, string>>): Freshness | null {
  const newestUtc = newestTime(Object.values(times));
  if (newestUtc === null) return null;
  const held = PAGE_PART_IDS.flatMap((part) => {
    const refreshedUtc = times[part];
    if (refreshedUtc === undefined || ageMs(refreshedUtc, newestUtc) <= PART_STALE_AFTER_MS) {
      return [];
    }
    return [{ part, refreshedUtc }];
  });
  return { newestUtc, held: held.filter((part) => !isHeldWithForecast(part, held)) };
}

const capitalized = (text: string): string => `${text.charAt(0).toUpperCase()}${text.slice(1)}`;
const day = (moment: string): string => formatMoment(moment, MOMENT_STYLE.CHECKED);
const moment = (time: string): string => formatMoment(time, MOMENT_STYLE.REFRESHED);

// "Forecast and reports not updated since Dec 16", or with more than one day,
// "Forecast not updated since Dec 16, reports since Dec 15".
function heldByDay(held: readonly HeldPart[]): string {
  const days = new Map<string, string[]>();
  for (const { part, refreshedUtc } of held) {
    const names = days.get(day(refreshedUtc)) ?? [];
    days.set(day(refreshedUtc), [...names, PART_WORDS[part].short]);
  }
  const [first, ...rest] = [...days].map(([since, names]) => `${listJoin(names)} since ${since}`);
  const lead = capitalized((first ?? "").replace(" since ", " not updated since "));
  return rest.length === 0 ? lead : `${lead}, ${listJoin(rest)}`;
}

// The header's one line: as today when every part is fresh.
export function freshLine(freshness: Freshness | null, now: Date): string {
  if (freshness === null) return "";
  const refreshed = refreshedText(freshness.newestUtc, now);
  if (freshness.held.length === 0) return refreshed;
  return `${refreshed}. ${heldByDay(freshness.held)}.`;
}

const NOON = 12;
const EVENING = 18;

// "this morning", "this afternoon" or "this evening" when the moment falls on
// today's Pacific date; null otherwise.
function todayWords(time: string, now: Date): string | null {
  const at = Date.parse(time);
  if (pacificDate(at) !== pacificDate(now.getTime())) return null;
  const hour = pacificHour(at);
  if (hour < NOON) return "this morning";
  return hour < EVENING ? "this afternoon" : "this evening";
}

// The words atop the page's sections, after the picture's caption: which part
// is older, since when, and why. Null while every part is fresh.
export function heldNote(freshness: Freshness | null, now: Date): string | null {
  if (freshness === null) return null;
  const [first, ...rest] = freshness.held;
  if (first === undefined) return null;
  const since = (held: HeldPart): string =>
    `${PART_WORDS[held.part].full} since ${moment(held.refreshedUtc)}`;
  const others = rest.map((held, index) =>
    index === rest.length - 1 ? `, and ${since(held)}` : `, ${since(held)}`,
  );
  const lead = `${capitalized(since(first).replace(" since ", " not updated since "))}${others.join("")}`;
  const today = todayWords(freshness.newestUtc, now);
  const why =
    rest.length > 0
      ? "the latest updates didn't come through"
      : `${today === null ? "the latest" : `${today}'s`} update didn't come through`;
  const when = today ?? moment(freshness.newestUtc);
  const isEstimateHeld = freshness.held.some((held) => held.part === PAGE_PART.ESTIMATE);
  const tail = isEstimateHeld
    ? `Everything else is from ${when}.`
    : `Snow depths${rest.length === 0 ? " and everything else" : ""} are from ${when}.`;
  return `${lead}: ${why}. ${tail}`;
}

// The quiet tag beside a section's heading while a part it shows is held
// back: the newest of their times, so the words are true of each.
export function sectionStamp(freshness: Freshness | null, section: Section): string | null {
  if (freshness === null) return null;
  const parts = SECTION_STAMP_PARTS[section];
  const times = freshness.held
    .filter((held) => parts.includes(held.part))
    .map((held) => held.refreshedUtc);
  const since = newestTime(times);
  return since === null ? null : `Not updated since ${moment(since)}`;
}

// Decision 7: the projection is built from the estimate and the forecast's
// ranges, so it takes the older of the two times, and says so when the
// forecast it used was held back ("from Dec 16, 3:08 PM"). Null otherwise.
export function projectionFrom(estimate: {
  refreshed_utc: string;
  forecast_refreshed_utc: string;
}): string | null {
  const { refreshed_utc: estimateUtc, forecast_refreshed_utc: forecastUtc } = estimate;
  if (Math.abs(ageMs(forecastUtc, estimateUtc)) <= PART_STALE_AFTER_MS) return null;
  const older = Date.parse(forecastUtc) < Date.parse(estimateUtc) ? forecastUtc : estimateUtc;
  return `from ${moment(older)}`;
}

// What a section says in place of what it could not draw.
export function problemLine(unread: UnreadPart): string {
  switch (unread.problem) {
    case PART_PROBLEM.MISSING:
      return "Couldn't load this section's data. Try reloading the page.";
    case PART_PROBLEM.UNREADABLE:
      return "This section's data is newer than this page. Reload the page to see it.";
    case PART_PROBLEM.TOO_OLD:
      return `The forecast hasn't updated since ${moment(unread.refreshedUtc)}. A forecast that old would mislead, so it's hidden until an update comes through.`;
  }
}
