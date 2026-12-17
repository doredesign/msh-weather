// Climbers Bivouac: what the Forest Service says, since when, and whether that
// is still news. Loud for BIVOUAC_NEWS_DAYS after the date at the start of the
// Forest Service's conditions line, then one quiet line (ADR-0003).

import type { BivouacAccess } from "./dataShapes";
import {
  calendarKey,
  DATE_STYLE,
  daysBetween,
  formatDate,
  formatMoment,
  MOMENT_STYLE,
} from "./format";
import { BIVOUAC_NEWS_DAYS, TODAY_PARAM } from "./settings";
import { pacificDate } from "./sunAndClock";

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
// "12/01/2026: Forest Road 81-830 is closed..." The Forest Service's date leads.
const CONDITIONS_DATE = /^(\d{1,2})\/(\d{1,2})\/(\d{4}):?\s*/;

// The date the page compares against: `?today=YYYY-MM-DD` when given, so both
// states can be seen; otherwise today's date in Pacific time.
export function pageToday(search: string, now: Date): string {
  const asked = new URLSearchParams(search).get(TODAY_PARAM);
  if (asked !== null && ISO_DATE.test(asked)) return asked;
  return pacificDate(now.getTime());
}

export interface BivouacStatus {
  isOpen: boolean;
  url: string;
  // The conditions line without its leading date, or the page's status
  // ("Site Temporarily Closed") when it has no conditions line.
  line: string;
  // "December 1", or null when the line carries no date.
  since: string | null;
  isNews: boolean;
  checked: string;
}

function conditionsDate(conditions: string | null): string | null {
  if (conditions === null) return null;
  const match = CONDITIONS_DATE.exec(conditions);
  if (match === null) return null;
  const [, month = "", day = "", year = ""] = match;
  return calendarKey(new Date(Date.UTC(Number(year), Number(month) - 1, Number(day))));
}

// Null when the Forest Service's page showed no status (`badge` null, and so
// `open` null): the page then says it couldn't read the status, as it does
// when the page could not be fetched, rather than calling the Bivouac closed.
export function bivouacStatus(access: BivouacAccess, today: string): BivouacStatus | null {
  if (access.badge === null) return null;
  const since = conditionsDate(access.conditions);
  const age = since === null ? null : daysBetween(since, today);
  return {
    isOpen: access.open === true,
    url: access.url,
    line: access.conditions?.replace(CONDITIONS_DATE, "") ?? access.badge,
    since: since === null ? null : formatDate(since, DATE_STYLE.LONG),
    isNews: age !== null && age >= 0 && age <= BIVOUAC_NEWS_DAYS,
    checked: formatMoment(access.checked_utc, MOMENT_STYLE.CHECKED),
  };
}
