// The satellite view in the header (plan 02): the check that satellite.json
// has the pipeline's shape, the line saying which passes the image is from,
// and its credit. The pipeline gives each pass's share of the ground in view;
// the words are made here.

import {
  calendarDate,
  DATE_STYLE,
  formatDate,
  formatMoment,
  hoursSince,
  listJoin,
  MOMENT_STYLE,
} from "./format";
import {
  SATELLITE_CREDIT,
  SATELLITE_FIELD,
  SATELLITE_IMAGE_FILE,
  SATELLITE_MAP_FILE,
  SATELLITE_SHARE,
  type SatelliteMapFile,
  STALE_AFTER_HOURS,
} from "./settings";

export interface SatellitePass {
  date: string;
  share: number;
}

// One width of the top-down photo the 3D view lays on the terrain (plan 03).
export interface SatelliteMap {
  image: SatelliteMapFile;
  width: number;
  height: number;
}

export interface SatelliteSummary {
  madeUtc: string;
  width: number;
  height: number;
  daysBack: number;
  passes: SatellitePass[];
  neverClearShare: number;
  maps: SatelliteMap[];
}

const FILE = "satellite.json";

function fail(problem: string): never {
  throw new Error(`Reading ${FILE}: ${problem}`);
}

function objectOf(raw: unknown, what: string): Record<string, unknown> {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    fail(`expected ${what} to be an object, got ${JSON.stringify(raw)}`);
  }
  return raw as Record<string, unknown>;
}

function numberField(record: Record<string, unknown>, field: string): number {
  const value = record[field];
  if (typeof value !== "number" || !Number.isFinite(value)) {
    fail(`expected ${field} to be a number, got ${JSON.stringify(value)}`);
  }
  return value;
}

function textField(record: Record<string, unknown>, field: string): string {
  const value = record[field];
  if (typeof value !== "string") fail(`expected ${field} to be text, got ${JSON.stringify(value)}`);
  return value;
}

function shareField(record: Record<string, unknown>, field: string): number {
  const share = numberField(record, field);
  if (share < 0 || share > 1) fail(`expected ${field} between 0 and 1, got ${String(share)}`);
  return share;
}

function toPass(raw: unknown): SatellitePass {
  const record = objectOf(raw, "a pass");
  const date = textField(record, SATELLITE_FIELD.DATE);
  calendarDate(date); // throws when the date is not YYYY-MM-DD
  return { date, share: shareField(record, SATELLITE_FIELD.SHARE) };
}

const MAP_FILES: readonly string[] = Object.values(SATELLITE_MAP_FILE);

function isMapFile(name: string): name is SatelliteMapFile {
  return MAP_FILES.includes(name);
}

function toMap(raw: unknown): SatelliteMap {
  const record = objectOf(raw, "a map");
  const image = textField(record, SATELLITE_FIELD.IMAGE);
  if (!isMapFile(image)) fail(`expected a map image the Worker serves, got ${image}`);
  return {
    image,
    width: numberField(record, SATELLITE_FIELD.WIDTH),
    height: numberField(record, SATELLITE_FIELD.HEIGHT),
  };
}

// A view published before plan 03 has no top-down photos, and the bucket keeps
// it until the next refresh replaces it: it reads as none, and the still shows.
function toMaps(raw: unknown): SatelliteMap[] {
  if (raw === undefined) return [];
  if (!Array.isArray(raw))
    fail(`expected ${SATELLITE_FIELD.MAPS} to be a list, got ${JSON.stringify(raw)}`);
  return raw.map(toMap);
}

// Checks satellite.json against the pipeline's shape before the page uses it.
export function toSatelliteSummary(raw: unknown): SatelliteSummary {
  const record = objectOf(raw, "the file");
  const image = textField(record, SATELLITE_FIELD.IMAGE);
  if (image !== SATELLITE_IMAGE_FILE) fail(`expected image ${SATELLITE_IMAGE_FILE}, got ${image}`);
  const passes = record[SATELLITE_FIELD.PASSES];
  if (!Array.isArray(passes) || passes.length === 0) {
    fail(`expected at least one pass, got ${JSON.stringify(passes)}`);
  }
  return {
    madeUtc: textField(record, SATELLITE_FIELD.MADE_UTC),
    width: numberField(record, SATELLITE_FIELD.WIDTH),
    height: numberField(record, SATELLITE_FIELD.HEIGHT),
    daysBack: numberField(record, SATELLITE_FIELD.DAYS_BACK),
    passes: passes.map(toPass),
    neverClearShare: shareField(record, SATELLITE_FIELD.NEVER_CLEAR_SHARE),
    maps: toMaps(record[SATELLITE_FIELD.MAPS]),
  };
}

// Said when the refresh has not published a newer view for a while (each
// cloudy or failed run keeps the last one), so a reader knows newer snow may
// be missing. Null while the view is current.
export function satelliteStaleNote(summary: SatelliteSummary, now: Date): string | null {
  if (hoursSince(summary.madeUtc, now) <= STALE_AFTER_HOURS) return null;
  const made = formatMoment(summary.madeUtc, MOMENT_STYLE.CHECKED);
  return `Not updated since ${made}: newer satellite passes were too cloudy or could not be read, so recent snow may not show.`;
}

const shortDate = (pass: SatellitePass): string => formatDate(pass.date, DATE_STYLE.SHORT);
const byDate = (one: SatellitePass, other: SatellitePass): number =>
  one.date.localeCompare(other.date);

// "Nov 20", or "Nov 4 to Nov 20" for several passes.
function dateSpan(passes: readonly SatellitePass[]): string {
  const sorted = passes.toSorted(byDate);
  const first = sorted[0];
  const last = sorted.at(-1);
  if (first === undefined || last === undefined) return "";
  return first === last ? shortDate(first) : `${shortDate(first)} to ${shortDate(last)}`;
}

function passesLine(passes: readonly SatellitePass[]): string {
  const lead = passes.toSorted((one, other) => other.share - one.share)[0];
  if (lead === undefined) fail("expected at least one pass");
  const rest = passes.filter((pass) => pass !== lead);
  const restShare = rest.reduce((total, pass) => total + pass.share, 0);
  if (restShare < SATELLITE_SHARE.MINOR) return `From the satellite pass on ${shortDate(lead)}.`;
  if (lead.share >= SATELLITE_SHARE.MOST) {
    return `Mostly from the satellite pass on ${shortDate(lead)}. Each spot shows its latest clear view, so some date from ${dateSpan(rest)}.`;
  }
  return `Each spot shows its latest clear view, from satellite passes ${dateSpan(passes)}.`;
}

// Which passes the image is from, in the reader's words.
export function satelliteDateLine(summary: SatelliteSummary): string {
  const line = passesLine(summary.passes);
  if (summary.neverClearShare < SATELLITE_SHARE.MINOR) return line;
  return `${line} Gray patches had no clear view in the last ${String(summary.daysBack)} days.`;
}

// "Contains modified Copernicus Sentinel data 2026", with the year or years of
// the passes shown, as the Copernicus legal notice asks of modified data. The
// share image carries it alone (Q-0011).
export function copernicusNotice(summary: SatelliteSummary): string {
  const years = [...new Set(summary.passes.map((pass) => pass.date.slice(0, 4)))].sort();
  return `${SATELLITE_CREDIT.LEAD} ${listJoin(years)}`;
}

// The notice, then the terrain's credit, under the header's view.
export function satelliteCredit(summary: SatelliteSummary): string {
  return `${copernicusNotice(summary)}. ${SATELLITE_CREDIT.TERRAIN}`;
}
