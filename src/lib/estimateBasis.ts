// How a sno-park's estimate was worked out, in words (plan 09): the lines of
// the panel behind the info mark. The pipeline writes the facts (`basis` in
// data.json); this words them. Inches follow the page's one rule (Vocabulary,
// docs/hub/README.md): digits and "in", never an inch mark, and a change is
// "up 9 in" or "down 1.6 in". A report is given as the number read from it,
// with a link to the source; the source's own words (its phrase, untrusted)
// stay in the data and are never shown.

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

// A source's name inside a line, linked to its page, as the page links every
// source it names (the reports and forecasters cards).
export interface BasisLink {
  text: string;
  url: string;
}

// One line of the panel; a line about a report links the source's name. An
// aside (a report not used, the closing caveat) is set quieter.
export interface BasisLine {
  text: string;
  link: BasisLink | null;
  isAside: boolean;
}

export interface BasisBlurb {
  // "About 6 in."
  title: string;
  lead: string;
  lines: BasisLine[];
}

export const BASIS_HEADING = "How this was worked out";
export const BASIS_LEAD = `${BASIS_HEADING}:`;
const NO_ESTIMATE_TITLE = "No estimate now.";
const NO_REPORT_LINE = "No recent depth report from the sno-park.";

// A number and its unit never split across lines ("down 1.6 / in." on a phone).
export const UNIT_SPACE = "\u00a0";
const UNIT_IN = `${UNIT_SPACE}in`;

const textLine = (text: string): BasisLine => ({ text, link: null, isAside: false });

const sourceLink = (report: BasisReport): BasisLink => ({
  text: REPORT_SOURCE_NAME[report.source],
  url: report.url,
});

// Inches to the tenth, without a trailing ".0": "1.6", "9".
const tenthsText = (value: number): string => String(Math.round(value * 10) / 10);

// The formula's change since a report, as the stations see it: "down 1.6 in".
function changeWords(change: number): string {
  if (Math.round(Math.abs(change)) === 0) return "about the same";
  return `${change > 0 ? "up" : "down"} ${tenthsText(Math.abs(change))}${UNIT_IN}`;
}

// "the SNOTEL stations nearby (June Lake and Pepper Creek) show the snow down 1.6 in"
function stationsShow(stations: readonly BasisStation[], change: number): string {
  const names = listJoin(stations.map((station) => station.name));
  const subject =
    stations.length === 1
      ? `the SNOTEL station nearby (${names}) shows`
      : `the SNOTEL stations nearby (${names}) show`;
  return `${subject} the snow ${changeWords(change)}`;
}

// The same, once the stations have been named: "the stations show it up 9 in".
function namedStationsShow(stations: readonly BasisStation[], change: number): string {
  const subject = stations.length === 1 ? "the station shows" : "the stations show";
  return `${subject} it ${changeWords(change)}`;
}

function changeOf(report: BasisReport): number {
  if (report.change_in === null) {
    throw new Error(
      `Wording the estimate's basis: the ${report.source} report of ${report.date} is ${report.status} but has no change since`,
    );
  }
  return report.change_in;
}

// "Forest Service, Dec 14: about 8 in". Reported depths are rounded by the
// people who write them, so each is "about".
function reportWords(report: BasisReport): string {
  const when = formatDate(report.date, DATE_STYLE.SHORT);
  return `${REPORT_SOURCE_NAME[report.source]}, ${when}: about ${formatInches(report.depth_in)}${UNIT_IN}`;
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
    return `The snow changed too much since (${namedStationsShow(stations, changeOf(report))}).`;
  }
  return REFUSED_REASON[status];
}

function refusedLine(report: BasisReport, stations: readonly BasisStation[]): BasisLine {
  const reason = refusedReason(report, stations);
  return {
    text: `Not used: ${reportWords(report)}. ${reason}`,
    link: sourceLink(report),
    isAside: true,
  };
}

function usedLines(basis: EstimateBasis, used: readonly BasisReport[]): BasisLine[] {
  const first = firstOf(used, "used report");
  if (used.some((report) => report.date !== first.date)) {
    throw new Error(
      `Wording the estimate's basis: used reports are from different days (${used.map((report) => report.date).join(", ")})`,
    );
  }
  const lines = used.map((report): BasisLine => ({
    text: `${reportWords(report)}.`,
    link: sourceLink(report),
    isAside: false,
  }));
  const middle = mean(used.map((report) => report.depth_in));
  if (used.length > 1 && middle !== null) {
    lines.push(
      textLine(
        `They are from the same day, so this starts halfway between them, at ${tenthsText(middle)}${UNIT_IN}.`,
      ),
    );
  }
  const since = stationsShow(basis.stations, changeOf(first));
  lines.push(textLine(`Since then ${since}.`));
  return lines;
}

function stationReading(station: BasisStation): string {
  const when = formatMoment(snotelMoment(station.time_utc), MOMENT_STYLE.WEEKDAY_TIME);
  return `${station.name} ${formatInches(station.depth_in)}${UNIT_IN} (${when})`;
}

// A station's newest depth that the snow could not have reached (ADR-0035).
const leftOutLine = (station: BasisStation): BasisLine => ({
  ...textLine(`Not used: ${stationReading(station)}. Likely a sensor error.`),
  isAside: true,
});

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
// Null too when the formula could not be worked out (err is null): with no
// estimate there is no give or take to show.
export function estimateBasisBlurb(park: ParkData): BasisBlurb | null {
  const basis = park.basis;
  const err = park.err;
  if (basis === undefined || err === null) return null;
  const used = basis.reports.filter((report) => report.status === REPORT_STATUS.USED);
  const refused = basis.reports.filter((report) => report.status !== REPORT_STATUS.USED);
  return {
    title: park.now === null ? NO_ESTIMATE_TITLE : `About ${formatInches(park.now)}${UNIT_IN}.`,
    lead: BASIS_LEAD,
    lines: [
      ...wayLines(basis, used),
      ...refused.map((report) => refusedLine(report, basis.stations)),
      ...(basis.left_out ?? []).map(leftOutLine),
      {
        ...textLine(`Give or take ${String(err)}${UNIT_IN}. Not a measurement.`),
        isAside: true,
      },
    ],
  };
}

// A line cut around its link, for the page to set the source's name as a link.
export function splitAtLink(line: BasisLine): {
  before: string;
  link: BasisLink | null;
  after: string;
} {
  if (line.link === null) return { before: line.text, link: null, after: "" };
  const at = line.text.indexOf(line.link.text);
  if (at < 0) {
    throw new Error(
      `Linking the estimate's basis: "${line.link.text}" is not in the line "${line.text}"`,
    );
  }
  return {
    before: line.text.slice(0, at),
    link: line.link,
    after: line.text.slice(at + line.link.text.length),
  };
}

// The mark beside the estimate wherever it shows: a chip with the give or
// take ("± 8 in") that opens the panel. Null when the data has no basis.
export interface EstimateMark {
  chip: string;
  // The button's accessible name: it starts with the chip's words, spoken.
  name: string;
  blurb: BasisBlurb;
}

export function estimateMark(park: ParkData): EstimateMark | null {
  const blurb = estimateBasisBlurb(park);
  if (blurb === null || park.err === null) return null;
  const err = String(park.err);
  const what = park.now === null ? "this" : `${formatInches(park.now)} in`;
  return {
    chip: `±${UNIT_SPACE}${err}${UNIT_IN}`,
    name: `Give or take ${err} in: how ${what} was worked out`,
    blurb,
  };
}
