// How a sno-park's estimate was worked out, in words (plan 09): the lines of
// the panel behind the info mark. The pipeline writes the facts (`basis` in
// data.json); this words them. A report's phrase is the source's own text,
// untrusted: it is returned as a plain string, and the page sets it as text.

import type { BasisReport, BasisStation, EstimateBasis, ParkData } from "./dataShapes";
import { firstOf } from "./dataShapes";
import {
  DATE_STYLE,
  formatDate,
  formatInches,
  formatMoment,
  listJoin,
  mean,
  MOMENT_STYLE,
  snotelMoment,
} from "./format";
import type { ReportStatus } from "./reportSettings";
import {
  ESTIMATE_WAY,
  REPORT_MAX_AGE_WORDS,
  REPORT_SOURCE_NAME,
  REPORT_STATUS,
} from "./reportSettings";
import { CALIBRATION_CREDIT } from "./settings";

// One line of the panel; a line about a report links to the source's page.
export interface BasisLine {
  text: string;
  url: string | null;
}

export interface BasisBlurb {
  // "About 6 in."
  title: string;
  lead: string;
  lines: BasisLine[];
}

export const BASIS_LEAD = "How this was worked out:";
const NO_ESTIMATE_TITLE = "No estimate now.";
const NO_REPORT_LINE = "No recent depth report from the sno-park.";

const textLine = (text: string): BasisLine => ({ text, url: null });

// Inches to the tenth, without a trailing ".0": "1.6", "9".
const tenthsText = (value: number): string => String(Math.round(value * 10) / 10);

// The formula's change since a report, as the stations see it.
function changeWords(change: number): string {
  if (Math.round(Math.abs(change)) === 0) return "about the same depth";
  return `${tenthsText(Math.abs(change))} in ${change > 0 ? "more" : "less"}`;
}

// "the SNOTEL stations nearby (June Lake and Pepper Creek) point to 1.6 in less"
function stationsPointTo(stations: readonly BasisStation[], change: number): string {
  const names = listJoin(stations.map((station) => station.name));
  const subject =
    stations.length === 1
      ? `the SNOTEL station nearby (${names}) points`
      : `the SNOTEL stations nearby (${names}) point`;
  return `${subject} to ${changeWords(change)}`;
}

// The same, once the stations have been named: "the stations point to 9 in more".
function namedStationsPointTo(stations: readonly BasisStation[], change: number): string {
  const subject = stations.length === 1 ? "the station points" : "the stations point";
  return `${subject} to ${changeWords(change)}`;
}

function changeOf(report: BasisReport): number {
  if (report.change_in === null) {
    throw new Error(
      `Wording the estimate's basis: the ${report.source} report of ${report.date} is ${report.status} but has no change since`,
    );
  }
  return report.change_in;
}

// `Forest Service, Dec 14, “about 8" of snow at Marble Mountain” (8 in)`
function reportWords(report: BasisReport, afterDate: string): string {
  const when = formatDate(report.date, DATE_STYLE.SHORT);
  return `${REPORT_SOURCE_NAME[report.source]}, ${when}${afterDate} “${report.phrase}” (${formatInches(report.depth_in)} in)`;
}

// Why a report was not used. A report refused for a big change says how big.
const REFUSED_REASON: Record<
  Exclude<ReportStatus, typeof REPORT_STATUS.USED | typeof REPORT_STATUS.CHANGED>,
  string
> = {
  [REPORT_STATUS.OLDER]: "A newer report was used.",
  [REPORT_STATUS.TOO_OLD]: `More than ${REPORT_MAX_AGE_WORDS} old.`,
  [REPORT_STATUS.NO_FORMULA]: "No station reading that day to carry it forward.",
};

function refusedReason(report: BasisReport, stations: readonly BasisStation[]): string {
  const status = report.status;
  if (status === REPORT_STATUS.USED) {
    throw new Error(`Wording the estimate's basis: the ${report.source} report was used`);
  }
  if (status === REPORT_STATUS.CHANGED) {
    return `The snow changed too much since (${namedStationsPointTo(stations, changeOf(report))}).`;
  }
  return REFUSED_REASON[status];
}

function refusedLine(report: BasisReport, stations: readonly BasisStation[]): BasisLine {
  const reason = refusedReason(report, stations);
  return { text: `Not used: ${reportWords(report, ",")}. ${reason}`, url: report.url };
}

function usedLines(basis: EstimateBasis, used: readonly BasisReport[]): BasisLine[] {
  const first = firstOf(used, "used report");
  if (used.some((report) => report.date !== first.date)) {
    throw new Error(
      `Wording the estimate's basis: used reports are from different days (${used.map((report) => report.date).join(", ")})`,
    );
  }
  const lines = used.map((report): BasisLine => ({
    text: `${reportWords(report, ":")}.`,
    url: report.url,
  }));
  const middle = mean(used.map((report) => report.depth_in));
  if (used.length > 1 && middle !== null) {
    lines.push(
      textLine(
        `They are from the same day, so this starts from halfway between them: ${tenthsText(middle)} in.`,
      ),
    );
  }
  const since = stationsPointTo(basis.stations, changeOf(first));
  lines.push(textLine(`Since then ${since}.`));
  return lines;
}

function stationReading(station: BasisStation): string {
  const when = formatMoment(snotelMoment(station.time_utc), MOMENT_STYLE.WEEKDAY_TIME);
  const depth = station.depth_in === null ? "no reading" : `${formatInches(station.depth_in)} in`;
  return `${station.name} ${depth} (${when})`;
}

function formulaLines(basis: EstimateBasis): BasisLine[] {
  const readings = listJoin(basis.stations.map(stationReading));
  return [
    textLine(`Worked out by a formula from the SNOTEL stations nearby: ${readings}.`),
    textLine(CALIBRATION_CREDIT),
    ...(basis.reports.length === 0 ? [textLine(NO_REPORT_LINE)] : []),
  ];
}

function wayLines(basis: EstimateBasis, used: readonly BasisReport[]): BasisLine[] {
  if (basis.way === ESTIMATE_WAY.REPORT) return usedLines(basis, used);
  if (used.length > 0) {
    throw new Error(
      "Wording the estimate's basis: the formula was used, yet a report is marked used",
    );
  }
  return formulaLines(basis);
}

// The panel's words, or null when this run's data has no basis (written before
// plan 09), so the page shows what it did before.
export function estimateBasisBlurb(park: ParkData): BasisBlurb | null {
  const basis = park.basis;
  if (basis === undefined) return null;
  const used = basis.reports.filter((report) => report.status === REPORT_STATUS.USED);
  const refused = basis.reports.filter((report) => report.status !== REPORT_STATUS.USED);
  return {
    title: park.now === null ? NO_ESTIMATE_TITLE : `About ${formatInches(park.now)} in.`,
    lead: BASIS_LEAD,
    lines: [
      ...wayLines(basis, used),
      ...refused.map((report) => refusedLine(report, basis.stations)),
      textLine(`Give or take ${String(park.err)} in. Not a measurement.`),
    ],
  };
}
