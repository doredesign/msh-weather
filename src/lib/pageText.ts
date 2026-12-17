// The sentences and rows around the charts, worked out from this run's data.
// Fetched and AI-written text passes through as text; the page escapes it.

import type { EstimatePart, ForecastPart, NotesPart, ParkData, WrittenNote } from "./dataShapes";
import { lastOf } from "./dataShapes";
import type { EstimateMark } from "./estimateBasis";
import { estimateMark } from "./estimateBasis";
import {
  DATE_STYLE,
  formatDate,
  formatInches,
  formatMoment,
  formatNumber,
  hoursSince,
  MOMENT_STYLE,
  shortParkName,
} from "./format";
import type { ParkKey, SourceLink, StationKey } from "./settings";
import {
  DATA_DIRECTORY,
  NEAR_GROUND_WIND_BELOW_FT,
  NRCS_REPORT_QUERY,
  NRCS_REPORT_URL,
  NWAC_HOST,
  OTHER_SOURCES,
  RUN_MODELS,
  SKIABLE_DEPTH_IN,
  SNO_PARK_SUFFIX,
  STALE_AFTER_HOURS,
  STATION_ORDER,
  STATION_USE,
  VERDICT_THRESHOLD_IN,
} from "./settings";

export function dataUrl(baseUrl: string, file: string): string {
  const base = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
  return `${base}${DATA_DIRECTORY}${file}`;
}

export function parkShortName(park: ParkData): string {
  return shortParkName(park.name, SNO_PARK_SUFFIX);
}

export function refreshedText(generatedUtc: string, now: Date): string {
  const when = formatMoment(generatedUtc, MOMENT_STYLE.REFRESHED);
  const isStale = hoursSince(generatedUtc, now) > STALE_AFTER_HOURS;
  return `Refreshed ${when}${isStale ? " (more than a day old)" : ""}`;
}

// The snow depth chart's opening words, cut around "give or take 8 in", which
// becomes the mark on how the estimate was worked out when the data has one.
export interface SnowDepthIntro {
  before: string;
  giveOrTake: string;
  after: string;
}

// With no reading at the stations behind the formula there is no estimate
// and no give or take (err is null), and the words say why.
// projectionFrom says when the projection is from when the forecast it used
// was held back ("from Dec 16, 3:08 PM", freshness.ts), and is null otherwise.
export function snowDepthIntro(
  park: ParkData,
  pastSeasons: number,
  projectionFrom: string | null,
): SnowDepthIntro {
  const projection = `a rough projection through the 7-day forecast${projectionFrom === null ? "" : ` (${projectionFrom})`}`;
  return {
    ...(park.err === null
      ? {
          before: `No estimate at ${park.name} now: the SNOTEL stations it is worked out from have no recent reading`,
          giveOrTake: "",
        }
      : {
          before: `Estimated depth at ${park.name} now: ${formatInches(park.now)} in, `,
          giveOrTake: `give or take ${String(park.err)} in`,
        }),
    after: `. The chart runs from October 1, with ${projection} and what the same dates looked like in ${String(pastSeasons)} past seasons. To see what a SNOTEL station measured, pick it under Show.`,
  };
}

export function stationDepthIntro(title: string, elev: number, pastSeasons: number): string {
  return `Measured at ${title} (${formatNumber(elev)} ft) since October 1, with a rough projection through the 7-day forecast at the station and what it recorded on the same dates in ${String(pastSeasons)} past seasons.`;
}
export const STATION_READINGS_LINK = "The station's readings at NRCS";

export function calibrationCaption(park: ParkData, reports: number): string {
  return `${String(reports)} Forest Service reports at ${parkShortName(park)}, each against the estimate for that day. On the dashed line the two agree. The reports were to the nearest foot or so, which limits how close any estimate can get.`;
}

export function sevenDayIntro(park: ParkData): string {
  const issued =
    park.forecast.updated === null
      ? "–"
      : formatMoment(park.forecast.updated, MOMENT_STYLE.WEEKDAY_TIME);
  const grid = park.forecast.grid_elev_ft === null ? "?" : formatNumber(park.forecast.grid_elev_ft);
  return `The big number is the middle of five forecasts for the sno-park (${formatNumber(park.elev)} ft); the bar runs from the lowest to the highest. Precipitation, temperatures, chance and snow level are from the NWS forecast issued ${issued} (grid cell at ${grid} ft).`;
}

export function stationReportUrl(triplet: string): string {
  return `${NRCS_REPORT_URL}${triplet}${NRCS_REPORT_QUERY}`;
}

export interface StationRow {
  key: StationKey;
  name: string;
  url: string;
  elevation: string;
  depth: number | null;
  change: string;
  use: string;
}

function weekChange(
  series: EstimatePart["stations"][StationKey]["series"],
  depth: number | null,
): string {
  const weekAgo = series.length > 7 ? series[series.length - 8]?.[1] : undefined;
  if (depth === null || weekAgo === undefined) return "–";
  const change = depth - weekAgo;
  return `${change > 0 ? "+" : ""}${String(Math.round(change))} in`;
}

export function stationRows(estimate: EstimatePart): StationRow[] {
  return STATION_ORDER.map((key) => {
    const station = estimate.stations[key];
    const depth = station.latest?.depth ?? station.series.at(-1)?.[1] ?? null;
    return {
      key,
      name: station.name,
      url: stationReportUrl(station.triplet),
      elevation: `${formatNumber(station.elev)} ft`,
      depth,
      change: weekChange(station.series, depth),
      use: STATION_USE[key],
    };
  });
}

export function stationsPeek(rows: readonly StationRow[]): string {
  const deepest = [...rows].sort((first, second) => (second.depth ?? 0) - (first.depth ?? 0))[0];
  if (deepest === undefined) return "";
  return `${String(rows.length)} stations; the deepest is ${deepest.name} with ${formatInches(deepest.depth)} in`;
}

export interface NoteCard {
  heading: string;
  text: string;
  source: string;
  url: string;
  when: string;
}

// NWAC is linked only (ADR-0002), so a note from it is never shown.
export function forecasterNotes(notes: NotesPart): NoteCard[] {
  return notes.forecasters.items
    .filter((note) => !note.url.startsWith(NWAC_HOST))
    .map((note) =>
      noteCard(note, (note.who ?? note.source).split(",")[0] ?? note.source, DATE_STYLE.SHORT),
    );
}

function noteCard(note: WrittenNote, heading: string, style: Intl.DateTimeFormatOptions): NoteCard {
  return {
    heading,
    text: note.text,
    source: note.source,
    url: note.url,
    when: formatDate(note.date, style),
  };
}

// The written reports for one sno-park, each titled with its name.
export function reportCards(notes: NotesPart, park: ParkData, key: ParkKey): NoteCard[] {
  return notes.reports[key].map((note) => noteCard(note, park.name, DATE_STYLE.FULL));
}

// The links worth checking on a sno-park's page: its own and the general ones.
export function sourcesFor(park: ParkKey): SourceLink[] {
  return OTHER_SOURCES.filter((source) => source.park === null || source.park === park);
}

// Said in place of the report cards when there are none.
export const REPORTS_EMPTY_LINE = "No written reports collected for this sno-park yet.";

export function reportsChecked(notes: NotesPart): string {
  const checked = notes.reports.checked_utc;
  if (checked === undefined) return "Reports not checked yet.";
  return `Reports checked ${formatMoment(checked, MOMENT_STYLE.REFRESHED)}.`;
}

// The NWS forecast discussion's card: its paragraphs and link, or one line
// saying it could not be fetched this run (afd is null then), with no link.
export interface DiscussionText {
  issued: string;
  synopsis: string;
  cascades: string[];
  url: string | null;
}

// The card when the page has no forecast to read it from: the section's line.
export function discussionUnavailable(line: string): DiscussionText {
  return { issued: line, synopsis: "", cascades: [], url: null };
}

export function discussionText(forecast: ForecastPart): DiscussionText {
  const afd = forecast.afd;
  if (afd === null) {
    return {
      issued:
        "Couldn't fetch the forecast discussion with this refresh. The next refresh tries again.",
      synopsis: "",
      cascades: [],
      url: null,
    };
  }
  return {
    issued: `Forecast discussion, ${formatMoment(afd.issued, MOMENT_STYLE.DISCUSSION)}. In their words.`,
    synopsis: afd.synopsis,
    cascades: afd.cascades,
    url: afd.url,
  };
}

export function modelRunsLead(forecast: ForecastPart): string {
  const runs = RUN_MODELS.flatMap((model) => {
    const run = forecast.runs[model];
    return run === undefined
      ? []
      : [`${forecast.labels[model]} ${formatMoment(run, MOMENT_STYLE.WEEKDAY_HOUR)}`];
  });
  return `Model runs: ${runs.join(", ")}, Pacific time. HRRR covers the first 2 days; the chart stops where fewer than two models remain, about 6 days out. Below ${formatNumber(NEAR_GROUND_WIND_BELOW_FT)} ft the wind is near-ground wind, what you'd feel at the trailhead; higher up it's the free-air wind on exposed ridges. Compare with `;
}
export const MODEL_RUNS_TAIL = ", which is built on the GFS model included here.";

// Climbing season: the sno-park in one line.
// Below this the sno-parks line says there is no snow rather than a depth.
const NO_SNOW_BELOW_IN = 0.5;
const hasSnow = (park: ParkData): boolean => (park.now ?? 0) >= NO_SNOW_BELOW_IN;

export function parkOneLine(park: ParkData): string {
  const name = parkShortName(park);
  if (!hasSnow(park)) {
    const snowDays = park.series.filter(([, inches]) => inches >= 1).map(([date]) => date);
    if (snowDays.length === 0) return `No snow at ${name} this season.`;
    return `No snow at ${name} since ${formatDate(lastOf(snowDays, "snow day"), DATE_STYLE.LONG)}.`;
  }
  return `Snow at ${name}: about ${formatInches(park.now)} in.`;
}

// The mark goes on the sno-parks line only when the line gives a depth.
export function parksLineMark(park: ParkData): EstimateMark | null {
  return hasSnow(park) ? estimateMark(park) : null;
}

export function pastPeek(enough: number, count: number, date: string, park: ParkData): string {
  return `Around ${date}, ${String(enough)} of ${String(count)} past seasons had ${String(VERDICT_THRESHOLD_IN.THIN)} in or more at ${parkShortName(park)}`;
}

export function pastIntro(
  date: string,
  summary: { count: number; skiable: number; good: number },
): string {
  const { count, skiable, good } = summary;
  return `Estimated depth around ${date} in each of ${String(count)} past seasons. At least ${String(SKIABLE_DEPTH_IN)} in: ${String(skiable)} of ${String(count)}. At least ${String(VERDICT_THRESHOLD_IN.GOOD)} in: ${String(good)} of ${String(count)}. The dashed line is ${String(SKIABLE_DEPTH_IN)} in.`;
}
