// The satellite view in the header (plan 02): satellite.json read through the
// data contract, the line saying which passes the image is from,
// and its credit. The pipeline gives each pass's share of the ground in view;
// the words are made here.

import { parseContract } from "./contractParse";
import { satellitePart } from "./dataContract";
import { DATE_STYLE, formatDate, formatMoment, hoursSince, listJoin, MOMENT_STYLE } from "./format";
import {
  DATA_FILE,
  SATELLITE_CREDIT,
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

// Checks satellite.json against the data contract's satellite part
// (dataContract.ts) before the page uses it. A view published before plan 03
// has no top-down photos, and the bucket keeps it until the next refresh
// replaces it: it reads as none, and the still shows.
export function toSatelliteSummary(raw: unknown): SatelliteSummary {
  const part = parseContract(satellitePart, raw, DATA_FILE.SATELLITE);
  return {
    madeUtc: part.made_utc,
    width: part.width,
    height: part.height,
    daysBack: part.days_back,
    passes: part.passes,
    neverClearShare: part.never_clear_share,
    maps: part.maps ?? [],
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
  if (lead === undefined)
    throw new Error(`Reading ${DATA_FILE.SATELLITE}: expected at least one pass`);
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
