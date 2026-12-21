// The settings of "Snow at the stations" (plan 14): the time ranges, when a
// depth counts as old, the glitch rule, how near a reading must be to count as
// "24 hours ago", and where a number sits when a neighbor crowds it. Apart
// from settings.ts, which is at its length limit.

import { PARK, STATION } from "./settings";
import { CONTEXT_STATION } from "./shownStations";

export const STATION_RANGE = { WEEK: "week", WEEKS: "weeks", SEASON: "season" } as const;
export type StationRange = (typeof STATION_RANGE)[keyof typeof STATION_RANGE];
export const STATION_RANGES: readonly StationRange[] = [
  STATION_RANGE.WEEK,
  STATION_RANGE.WEEKS,
  STATION_RANGE.SEASON,
];
export const STATION_RANGE_LABEL: Record<StationRange, string> = {
  [STATION_RANGE.WEEK]: "7 days",
  [STATION_RANGE.WEEKS]: "6 weeks",
  [STATION_RANGE.SEASON]: "Whole season",
};
// How many days each range reaches back; the season starts at the readings' first day.
export const STATION_RANGE_DAYS: Record<StationRange, number | null> = {
  [STATION_RANGE.WEEK]: 7,
  [STATION_RANGE.WEEKS]: 42,
  [STATION_RANGE.SEASON]: null,
};
export const DEFAULT_STATION_RANGE: StationRange = STATION_RANGE.WEEKS;

// NRCS reports every station in Pacific Standard Time all year, so a reading's
// day starts at 08:00 UTC (pipeline/src/pipeline/station_readings.py).
export const STATION_DAY_START_UTC_HOUR = 8;

// A depth older than this, against the newest reading any station sent, is
// shown as old ("no depth since Dec 18") and never as the depth now.
export const DEPTH_STALE_AFTER_HOURS = 12;

// A depth more than this many inches above both the reading before it and the
// one after it (or below both) is a glitch and is left out of every line and
// number. The scoring step's rule and number
// (pipeline/src/pipeline/score_settings.py, STATION_SPIKE_IN).
export const STATION_SPIKE_IN = 12;

// A change "in 24 hours" needs a reading this close to 24 hours earlier, and a
// change "in 7 days" one this close to 7 days earlier; with none, no change is
// shown. Depth readings go missing for hours in storms.
export const CHANGE_REACH_HOURS = { DAY: 6, WEEK: 24 } as const;
// The same for precipitation, whose gauge rarely misses an hour.
export const PRECIP_REACH_HOURS = { DAY: 3, WEEK: 6 } as const;

// A line is drawn dashed across a gap longer than this.
export const LINE_GAP_HOURS: Record<StationRange, number> = {
  [STATION_RANGE.WEEK]: 6,
  [STATION_RANGE.WEEKS]: 48,
  [STATION_RANGE.SEASON]: 48,
};

export const FREEZING_F = 32;

// Where a stake's number sits when a neighbor crowds the spot above it, and
// where a map dot's number sits. Placed by hand for Mount St. Helens; a key
// not listed takes the default (above the stake, right of the dot).
export const LABEL_SIDE = { LEFT: "left", RIGHT: "right" } as const;
export type LabelSide = (typeof LABEL_SIDE)[keyof typeof LABEL_SIDE];
export const STAKE_NUMBER_SIDE: Readonly<Record<string, LabelSide>> = {
  [STATION.JUNE_LAKE]: LABEL_SIDE.RIGHT,
  [STATION.PEPPER_CREEK]: LABEL_SIDE.RIGHT,
  [CONTEXT_STATION.SPIRIT_LAKE]: LABEL_SIDE.LEFT,
  [PARK.MARBLE]: LABEL_SIDE.LEFT,
};
export const DOT_NUMBER_SIDE: Readonly<Record<string, LabelSide>> = {
  [STATION.SHEEP_CANYON]: LABEL_SIDE.LEFT,
  [STATION.SWIFT_CREEK]: LABEL_SIDE.LEFT,
  [STATION.SURPRISE_LAKES]: LABEL_SIDE.LEFT,
  [PARK.MARBLE]: LABEL_SIDE.LEFT,
};

// Below this width the map's stations are dots with the depth beside them;
// from it up they are pins with the depth inside.
export const MAP_PINS_FROM_PX = 480;
