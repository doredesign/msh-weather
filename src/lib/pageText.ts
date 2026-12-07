export const ESTIMATED_PAST_LEAD = "Estimated depth";
export const MEASURED_PAST_LEAD = "Measured depth";

// The sentences and rows around the charts, worked out from this run's data.
// Fetched and AI-written text passes through as text; the page escapes it.

import { stationDepthNow } from "./baseSnow";
import type { ForecastData, ParkData, SiteData, StationData, WrittenNote } from "./dataShapes";
import { keyed, lastOf, parkNotes } from "./dataShapes";
import {
  baseNoun,
  DATE_STYLE,
  formatDate,
  formatInches,
  formatMoment,
  formatNumber,
  hoursSince,
  MOMENT_STYLE,
  shortParkName,
} from "./format";
import type { PageLinkConfig } from "./mountainConfigShape";
import type { PageMountain } from "./pageMountain";
import {
  DATA_DIRECTORY,
  NEAR_GROUND_WIND_BELOW_FT,
  NRCS_REPORT_QUERY,
  NRCS_REPORT_URL,
  NWAC_HOST,
  RUN_MODELS,
  SKIABLE_DEPTH_IN,
  SNO_PARK_SUFFIX,
  STALE_AFTER_HOURS,
  VERDICT_THRESHOLD_IN,
} from "./settings";

// A mountain's published file, at data/<id>/<file> under the site's base
// (plan 08, B3), the same path as its key in the bucket.
// "18 past seasons": the count the snow depth chart's key and sentence name.
export function pastSeasonsText(count: number): string {
  return `${String(count)} past seasons`;
}

export function dataUrl(baseUrl: string, mountainId: string, file: string): string {
  const base = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
  return `${base}${DATA_DIRECTORY}${mountainId}/${file}`;
}

export function parkShortName(park: ParkData): string {
  return shortParkName(park.name, SNO_PARK_SUFFIX);
}

export function refreshedText(generatedUtc: string, now: Date): string {
  const when = formatMoment(generatedUtc, MOMENT_STYLE.REFRESHED);
  const isStale = hoursSince(generatedUtc, now) > STALE_AFTER_HOURS;
  return `Refreshed ${when}${isStale ? " (more than a day old)" : ""}`;
}

export function snowDepthIntro(park: ParkData, pastSeasons: number): string {
  return `Estimated depth at ${park.name} now: ${formatInches(park.now)} in, give or take ${String(park.err)} in. The chart runs from October 1, with a rough projection through the 7-day forecast and what the same dates looked like in ${String(pastSeasons)} past seasons. To see what a SNOTEL station measured, pick it under Show.`;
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
  return `The big number is the middle of five forecasts for the ${baseNoun(park.name)} (${formatNumber(park.elev)} ft); the bar runs from the lowest to the highest. Precipitation, temperatures, chance and snow level are from the NWS forecast issued ${issued} (grid cell at ${grid} ft).`;
}

export function stationReportUrl(triplet: string): string {
  return `${NRCS_REPORT_URL}${triplet}${NRCS_REPORT_QUERY}`;
}

export interface StationRow {
  key: string;
  name: string;
  url: string;
  elevation: string;
  depth: number | null;
  change: string;
  use: string;
}

function weekChange(series: StationData["series"], depth: number | null): string {
  const weekAgo = series.length > 7 ? series[series.length - 8]?.[1] : undefined;
  if (depth === null || weekAgo === undefined) return "–";
  const change = depth - weekAgo;
  return `${change > 0 ? "+" : ""}${String(Math.round(change))} in`;
}

export function stationRows(data: SiteData, mountain: PageMountain): StationRow[] {
  return mountain.stations.map(({ key, use }) => {
    const station = keyed(data.stations, key, "data.json stations");
    const depth = stationDepthNow(station);
    return {
      key,
      name: station.name,
      url: stationReportUrl(station.triplet),
      elevation: `${formatNumber(station.elev)} ft`,
      depth,
      change: weekChange(station.series, depth),
      use,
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
export function forecasterNotes(forecast: ForecastData): NoteCard[] {
  return forecast.forecasters.items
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
export function reportCards(data: SiteData, park: string): NoteCard[] {
  const name = keyed(data.parks, park, "data.json parks").name;
  return parkNotes(data, park).map((note) => noteCard(note, name, DATE_STYLE.FULL));
}

// The links worth checking on a sno-park's page: its own and the general ones.
export function sourcesFor(links: readonly PageLinkConfig[], park: string): PageLinkConfig[] {
  return links.filter((source) => source.park === null || source.park === park);
}

// Empty until a refresh has read the written sources.
export function reportsChecked(data: SiteData): string {
  const checked = data.notes.checked_utc;
  if (checked === undefined) return "";
  return `Reports checked ${formatMoment(checked, MOMENT_STYLE.REFRESHED)}.`;
}

export function discussionIssued(forecast: ForecastData): string {
  return `Forecast discussion, ${formatMoment(forecast.afd.issued, MOMENT_STYLE.DISCUSSION)}. In their words.`;
}

export function modelRunsLead(forecast: ForecastData): string {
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
export function parkOneLine(park: ParkData): string {
  const name = parkShortName(park);
  if ((park.now ?? 0) < 0.5) {
    const snowDays = park.series.filter(([, inches]) => inches >= 1).map(([date]) => date);
    if (snowDays.length === 0) return `No snow at ${name} this season.`;
    return `No snow at ${name} since ${formatDate(lastOf(snowDays, "snow day"), DATE_STYLE.LONG)}.`;
  }
  return `Snow at ${name}: about ${formatInches(park.now)} in.`;
}

// `place` is the sno-park's short name, or the station standing in for it.
export function pastPeek(enough: number, count: number, date: string, place: string): string {
  return `Around ${date}, ${String(enough)} of ${String(count)} past seasons had ${String(VERDICT_THRESHOLD_IN.THIN)} in or more at ${place}`;
}

// `lead` is "Estimated depth", or "Measured depth at <station>" for a station.
export function pastIntro(
  date: string,
  summary: { count: number; skiable: number; good: number },
  lead = ESTIMATED_PAST_LEAD,
): string {
  const { count, skiable, good } = summary;
  return `${lead} around ${date} in each of ${String(count)} past seasons. At least ${String(SKIABLE_DEPTH_IN)} in: ${String(skiable)} of ${String(count)}. At least ${String(VERDICT_THRESHOLD_IN.GOOD)} in: ${String(good)} of ${String(count)}. The dashed line is ${String(SKIABLE_DEPTH_IN)} in.`;
}
