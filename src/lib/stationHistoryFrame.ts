// The time frame of one station's history strips (plan 14): the span each
// range covers, where a moment sits across it, the moment under a spot, and
// the dates its grid marks. The strips are stationHistory.ts.

import { addDays, calendarDate, DATE_STYLE, formatDate } from "./format";
import type { StationSeries } from "./stationReadings";
import { dayOf, dayStart } from "./stationReadings";
import type { StationRange } from "./stationSettings";
import { STATION_RANGE, STATION_RANGE_DAYS } from "./stationSettings";

const MS_PER_HOUR = 3_600_000;
const MS_PER_DAY = 24 * MS_PER_HOUR;
// Room at the right of every strip for its numbers.
export const HISTORY_PAD = { left: 2, right: 34, top: 6 };
const MONTH_ONLY = { month: "short" } as const;
const MONDAY = 1;

export interface HistoryFrame {
  width: number;
  range: StationRange;
  // The strip's time span, in ms.
  from: number;
  to: number;
  asOf: number;
}

export interface HistoryInput {
  series: StationSeries;
  // The first day the station's readings cover.
  firstDay: string;
  asOf: number;
  range: StationRange;
  width: number;
}

export function historyFrame(input: HistoryInput): HistoryFrame {
  const today = dayStart(dayOf(input.asOf));
  const days = STATION_RANGE_DAYS[input.range];
  const reach = input.range === STATION_RANGE.WEEK ? input.asOf : today + MS_PER_DAY;
  const from = days === null ? dayStart(input.firstDay) : reach - days * MS_PER_DAY;
  return { width: input.width, range: input.range, from, to: today + MS_PER_DAY, asOf: input.asOf };
}

export const plotRight = (frame: HistoryFrame): number => frame.width - HISTORY_PAD.right;
export const xOfMoment = (frame: HistoryFrame, moment: number): number =>
  HISTORY_PAD.left +
  ((moment - frame.from) / (frame.to - frame.from)) * (plotRight(frame) - HISTORY_PAD.left);

// The moment under a spot in the strip, kept inside what has been read.
export function momentAt(frame: HistoryFrame, x: number): number {
  const share = (x - HISTORY_PAD.left) / (plotRight(frame) - HISTORY_PAD.left);
  const moment = frame.from + Math.min(1, Math.max(0, share)) * (frame.to - frame.from);
  return Math.min(frame.asOf, Math.round(moment / MS_PER_HOUR) * MS_PER_HOUR);
}

// The start of each day, each Monday or each month, by the range.
export function historyTicks(frame: HistoryFrame): { moment: number; label: string }[] {
  const found: { moment: number; label: string }[] = [];
  for (let date = dayOf(frame.from); dayStart(date) <= frame.to; date = addDays(date, 1)) {
    const moment = dayStart(date);
    if (moment < frame.from) continue;
    const day = calendarDate(date);
    if (frame.range === STATION_RANGE.WEEK) {
      found.push({ moment, label: formatDate(date, DATE_STYLE.WEEKDAY_DATE) });
    } else if (frame.range === STATION_RANGE.WEEKS && day.getUTCDay() === MONDAY) {
      found.push({ moment, label: formatDate(date, DATE_STYLE.SHORT) });
    } else if (frame.range === STATION_RANGE.SEASON && day.getUTCDate() === 1) {
      found.push({ moment, label: formatDate(date, MONTH_ONLY) });
    }
  }
  return found;
}
