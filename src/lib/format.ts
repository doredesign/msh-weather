// How numbers and dates read on the page. Calendar dates ("2026-12-02") are
// handled in UTC so a date never shifts with the reader's time zone; moments
// (ISO times) are shown in Pacific time, the mountain's.

import { LOCALE, TIME_ZONE } from "./settings";

export const DASH = "–";
const MS_PER_DAY = 86_400_000;
const MS_PER_HOUR = 3_600_000;

// Depth on the ground, in whole inches; under an inch but above zero reads "<1".
export function formatInches(value: number | null | undefined): string {
  if (value == null) return DASH;
  if (value > 0 && value < 1) return "<1";
  return String(Math.round(value));
}

// New snow: tenths under an inch, whole inches above, "0" for a trace.
export function formatSnow(value: number | null | undefined): string {
  if (value == null) return DASH;
  if (value < 0.05) return "0";
  if (value < 1) return value.toFixed(1);
  return String(Math.round(value));
}

export function formatNumber(value: number): string {
  return value.toLocaleString(LOCALE);
}

// An elevation rounded to the nearest 100 ft, with its unit.
export function formatFeet(value: number | null | undefined): string {
  if (value == null) return DASH;
  return `${formatNumber(Math.round(value / 100) * 100)} ft`;
}

export function formatThousandsFeet(value: number | null | undefined): string {
  if (value == null) return DASH;
  return `${(value / 1000).toFixed(1)}k`;
}

export function roundOrDash(value: number | null | undefined): string {
  return value == null ? DASH : String(Math.round(value));
}

export function calendarDate(date: string): Date {
  const [year, month, day] = date.split("-").map(Number);
  if (year === undefined || month === undefined || day === undefined) {
    throw new Error(`Reading a calendar date: "${date}" is not YYYY-MM-DD`);
  }
  return new Date(Date.UTC(year, month - 1, day));
}

export function calendarKey(moment: Date): string {
  return moment.toISOString().slice(0, 10);
}

export function addDays(date: string, days: number): string {
  return calendarKey(new Date(calendarDate(date).getTime() + days * MS_PER_DAY));
}

export function daysBetween(from: string, to: string): number {
  return Math.round((calendarDate(to).getTime() - calendarDate(from).getTime()) / MS_PER_DAY);
}

export const DATE_STYLE = {
  SHORT: { month: "short", day: "numeric" },
  WEEKDAY: { weekday: "short" },
  WEEKDAY_LONG: { weekday: "long" },
  LONG: { month: "long", day: "numeric" },
  FULL: { month: "short", day: "numeric", year: "numeric" },
  WEEKDAY_DATE: { weekday: "short", day: "numeric" },
  LONG_DAY: { weekday: "long", month: "short", day: "numeric" },
  SHORT_DAY: { weekday: "short", month: "short", day: "numeric" },
} as const satisfies Record<string, Intl.DateTimeFormatOptions>;

export function formatDate(date: string, style: Intl.DateTimeFormatOptions): string {
  return calendarDate(date).toLocaleDateString(LOCALE, { ...style, timeZone: "UTC" });
}

export const MOMENT_STYLE = {
  REFRESHED: { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" },
  WEEKDAY_HOUR: { weekday: "short", hour: "numeric" },
  WEEKDAY_TIME: { weekday: "short", hour: "numeric", minute: "2-digit" },
  DISCUSSION: {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  },
  CHECKED: { month: "short", day: "numeric" },
  CLOCK: { hour: "numeric", minute: "2-digit" },
} as const satisfies Record<string, Intl.DateTimeFormatOptions>;

// A moment in Pacific time.
export function formatMoment(moment: string | number, style: Intl.DateTimeFormatOptions): string {
  return new Date(moment).toLocaleString(LOCALE, { ...style, timeZone: TIME_ZONE });
}

// A SNOTEL reading's time as the pipeline writes it ("2026-12-16 12:00Z"), in
// the ISO form every browser parses ("2026-12-16T12:00Z").
export function snotelMoment(timeUtc: string): string {
  const iso = timeUtc.replace(" ", "T");
  if (Number.isNaN(Date.parse(iso))) {
    throw new Error(`Reading a SNOTEL reading's time: "${timeUtc}" is not "YYYY-MM-DD HH:MMZ"`);
  }
  return iso;
}

export function hoursSince(moment: string, now: Date): number {
  return (now.getTime() - Date.parse(moment)) / MS_PER_HOUR;
}

const COMPASS_POINTS = [
  "N",
  "NNE",
  "NE",
  "ENE",
  "E",
  "ESE",
  "SE",
  "SSE",
  "S",
  "SSW",
  "SW",
  "WSW",
  "W",
  "WNW",
  "NW",
  "NNW",
] as const;

export function compassPoint(degrees: number | null | undefined): string {
  if (degrees == null) return "";
  const index = Math.round((((degrees % 360) + 360) % 360) / 22.5) % COMPASS_POINTS.length;
  return COMPASS_POINTS[index] ?? "";
}

export function sum(values: readonly number[]): number {
  return values.reduce((total, value) => total + value, 0);
}

export function mean(values: readonly number[]): number | null {
  return values.length === 0 ? null : sum(values) / values.length;
}

export function present(values: readonly (number | null)[]): number[] {
  return values.filter((value): value is number => value != null);
}

// Joins "a", "a and b", "a, b and c".
export function listJoin(items: readonly string[]): string {
  if (items.length < 2) return items.join("");
  return `${items.slice(0, -1).join(", ")} and ${items.slice(-1).join("")}`;
}

export function shortParkName(name: string, suffix: string): string {
  return name.endsWith(suffix) ? name.slice(0, -suffix.length) : name;
}
