// Sunrise and sunset (standard -0.833 degree altitude, after the NOAA and
// "suncalc" method), and Pacific wall-clock times, for the mountain chart's
// nights and day labels. Ported unchanged from the old page.

import { TIME_ZONE } from "./settings";

const RAD = Math.PI / 180;
const MS_PER_DAY = 86_400_000;
const MS_PER_HOUR = 3_600_000;
const J1970 = 2_440_588;
const J2000 = 2_451_545;
const J_ZERO = 0.0009;
const OBLIQUITY = RAD * 23.4397;
const SUN_ALTITUDE = -0.833 * RAD;

// [sunrise, sunset] in epoch ms for the day around `moment`.
export function sunTimes(moment: number, lat: number, lon: number): [number, number] {
  const westRad = -lon * RAD;
  const phi = lat * RAD;
  const days = moment / MS_PER_DAY - 0.5 + J1970 - J2000;
  const cycle = Math.round(days - J_ZERO - westRad / (2 * Math.PI));
  const approx = J_ZERO + westRad / (2 * Math.PI) + cycle;
  const anomaly = RAD * (357.5291 + 0.98560028 * approx);
  const center =
    RAD *
    (1.9148 * Math.sin(anomaly) + 0.02 * Math.sin(2 * anomaly) + 0.0003 * Math.sin(3 * anomaly));
  const ecliptic = anomaly + center + RAD * 102.9372 + Math.PI;
  const dec = Math.asin(Math.sin(OBLIQUITY) * Math.sin(ecliptic));
  const transit = (at: number): number =>
    J2000 + at + 0.0053 * Math.sin(anomaly) - 0.0069 * Math.sin(2 * ecliptic);
  const hourAngle = Math.acos(
    (Math.sin(SUN_ALTITUDE) - Math.sin(phi) * Math.sin(dec)) / (Math.cos(phi) * Math.cos(dec)),
  );
  const noon = transit(approx);
  const set = transit(J_ZERO + (hourAngle + westRad) / (2 * Math.PI) + cycle);
  const toMs = (julian: number): number => (julian + 0.5 - J1970) * MS_PER_DAY;
  return [toMs(noon - (set - noon)), toMs(set)];
}

const PACIFIC_PARTS = new Intl.DateTimeFormat("en-US", {
  timeZone: TIME_ZONE,
  year: "numeric",
  month: "numeric",
  day: "numeric",
  hour: "numeric",
  hourCycle: "h23",
});

function pacificParts(moment: number): Record<string, number> {
  const parts: Record<string, number> = {};
  for (const part of PACIFIC_PARTS.formatToParts(new Date(moment))) {
    parts[part.type] = Number(part.value);
  }
  return parts;
}

// Hours Pacific time is from UTC at `moment` (-8 or -7).
export function pacificOffsetHours(moment: number): number {
  const parts = pacificParts(moment);
  const wall = Date.UTC(
    parts["year"] ?? 0,
    (parts["month"] ?? 1) - 1,
    parts["day"] ?? 1,
    parts["hour"] ?? 0,
  );
  return (wall - Math.floor(moment / MS_PER_HOUR) * MS_PER_HOUR) / MS_PER_HOUR;
}

// Epoch ms of `hour` o'clock Pacific on a calendar date (hour may pass 24).
export function pacificMoment(date: string, hour: number): number {
  const [year = 0, month = 1, day = 1] = date.split("-").map(Number);
  const guess = Date.UTC(year, month - 1, day, hour);
  return guess - pacificOffsetHours(guess) * MS_PER_HOUR;
}

// The Pacific wall-clock hour of a moment, 0 to 23.
export function pacificHour(moment: number): number {
  return pacificParts(moment)["hour"] ?? 0;
}

// The Pacific calendar date of a moment, as YYYY-MM-DD.
export function pacificDate(moment: number): string {
  const parts = pacificParts(moment);
  const pad = (value: number | undefined): string => String(value ?? 0).padStart(2, "0");
  return `${String(parts["year"] ?? 0)}-${pad(parts["month"])}-${pad(parts["day"])}`;
}
