// The words of "Snow at the stations" (plan 14), by the record's rules for
// inches: digits and "in", a change as "up 9 in" or "down 2 in".

import { DATE_STYLE, formatDate, formatMoment, formatNumber, MOMENT_STYLE } from "./format";
import type { StationNow } from "./stationReadings";
import { dayOf } from "./stationReadings";
import type { StationRange } from "./stationSettings";
import { STATION_RANGE } from "./stationSettings";
import type { GroundPlace } from "./stationsGround";

export const STATIONS_HEADING = "Snow at the stations";
export const NO_READING = "no reading";
export const LIST_HEAD =
  "Highest first: snow depth, its change in 24 hours, and the temperature now";
export const READINGS_BUTTON = "Readings";
export const ALL_STATIONS = "All stations";
export const CLOSE = "Close";
export const STEP_UP = "The next station up";
export const STEP_DOWN = "The next station down";
export const SHEET_NAME = "Station readings";
export const KEY_STATION = "Station, depth measured";
export const KEY_PARK = "Sno-park, depth estimated";
export const NRCS_LINK_SUFFIX = "at NRCS";

const NUMBER_WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"];
// A station within this many miles of the summit is on a side of the mountain.
const ON_THE_MOUNTAIN_MILES = 5;

export const inches = (value: number | null): string =>
  value === null ? NO_READING : `${String(Math.round(value))} in`;
export const tenths = (value: number | null): string =>
  value === null ? NO_READING : `${value.toFixed(1)} in`;
export const degrees = (value: number | null): string =>
  value === null ? NO_READING : `${String(Math.round(value))}°F`;
export const feet = (value: number): string => `${formatNumber(value)} ft`;
export const giveOrTake = (errorIn: number): string =>
  `give or take ${String(Math.round(errorIn))} in`;

// "up 9 in", "down 2 in", "no change"; null when there is no earlier reading.
export function changeWords(change: number | null): string | null {
  if (change === null) return null;
  const size = Math.abs(Math.round(change));
  if (size === 0) return "no change";
  return `${change > 0 ? "up" : "down"} ${String(size)} in`;
}

const wholeMiles = (miles: number): string => String(Math.round(miles));
const shortMiles = (miles: number): string =>
  Number.isInteger(miles) ? String(miles) : miles.toFixed(1);

// "south side" or "13 mi east": where a station is, in a few words.
export function whereShort(place: GroundPlace): string {
  return place.miles < ON_THE_MOUNTAIN_MILES
    ? `${place.compass} side`
    : `${wholeMiles(place.miles)} mi ${place.compass}`;
}

// "south side, 2 mi from the summit" or "13 mi east of the summit".
export function whereLong(place: GroundPlace): string {
  return place.miles < ON_THE_MOUNTAIN_MILES
    ? `${place.compass} side, ${shortMiles(place.miles)} mi from the summit`
    : `${wholeMiles(place.miles)} mi ${place.compass} of the summit`;
}

export const elevationAndPlace = (elevFt: number, place: GroundPlace): string =>
  `${feet(elevFt)}, ${whereShort(place)}`;

// The day of a moment, as the stations count days: "Dec 18".
export const dayWords = (moment: number): string => formatDate(dayOf(moment), DATE_STYLE.SHORT);

export const noDepthSince = (now: StationNow): string =>
  now.depthAt === null ? "no depth this season" : `no depth since ${dayWords(now.depthAt)}`;

export function stationsIntro(count: number, asOf: number): string {
  const word = NUMBER_WORDS[count] ?? String(count);
  const read = formatMoment(asOf, MOMENT_STYLE.REFRESHED);
  return `${word} automated SNOTEL stations on and near the mountain measure the snow every hour. The map shows where each one is; under it, the same stations seen from the south, each a stake at its elevation, as tall as its snow is deep, in inches. Read ${read}.`;
}

export const stretchNote = (times: number): string =>
  `Heights are drawn about ${String(Math.round(times))} times taller than distances. At true scale the mountain would be a low bump.`;

export const lookingNorth = (widthMiles: number): string =>
  `Looking north, ${String(Math.round(widthMiles))} mi across`;

// What a station's row, dot and stake say to a screen reader.
export function stationLabel(name: string, elevFt: number, now: StationNow): string {
  return `${name}, ${feet(elevFt)}, ${inches(now.depth)}`;
}

export interface ReadingWords {
  label: string;
  value: string;
  note: string;
}

const range24 = (now: StationNow): string =>
  now.low24 === null || now.high24 === null
    ? ""
    : `${String(Math.round(now.low24))}° to ${String(Math.round(now.high24))}° in 24 hours`;

function depthNote(now: StationNow): string {
  if (now.depth === null) return "";
  if (now.isDepthOld && now.depthAt !== null)
    return `last read ${dayWords(now.depthAt)}, none since`;
  return changeWords(now.change24) === null ? "no reading 24 hours ago to compare" : "";
}

// The four readings of one station, each a label, a value and a line under it.
export function readingWords(now: StationNow): ReadingWords[] {
  const week = now.precip7d === null ? "" : `, ${now.precip7d.toFixed(1)} in over 7 days`;
  return [
    { label: "Snow depth", value: inches(now.depth), note: depthNote(now) },
    { label: "Temperature", value: degrees(now.temp), note: range24(now) },
    { label: "Water in the snow", value: tenths(now.water), note: "if it all melted" },
    {
      label: "Precipitation",
      value: tenths(now.precip24),
      note: `rain and melted snow in 24 hours${week}`,
    },
  ];
}

// The three strips' titles, by the range: the longer ranges show each day's low and high.
export function stripTitles(range: StationRange): { depth: string; temp: string; precip: string } {
  return {
    depth: "Snow depth, in",
    temp: range === STATION_RANGE.WEEK ? "Temperature" : "Temperature, each day's low to high",
    precip: "Rain and melted snow each day, in",
  };
}

// What sits at the right of each strip's title: the reading now.
export function restingValues(now: StationNow): { depth: string; temp: string; precip: string } {
  const depth =
    now.isDepthOld && now.depthAt !== null
      ? `${inches(now.depth)} on ${dayWords(now.depthAt)}`
      : `${inches(now.depth)} now`;
  return {
    depth: now.depth === null ? NO_READING : depth,
    temp: now.temp === null ? NO_READING : `${degrees(now.temp)} now`,
    precip: now.precip24 === null ? NO_READING : `${tenths(now.precip24)} over 24 hours`,
  };
}
