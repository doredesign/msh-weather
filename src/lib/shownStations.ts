// Every SNOTEL station the page shows (plan 14): the six behind the sno-park
// estimates (STATION in settings.ts) and the ones shown for context only,
// which no estimate and no forecast uses. They are the keys of the stations
// part (contractStations.ts), and the mountain's config lists them as
// `stations` and `context_stations` (mountains/README.md). Apart from
// settings.ts, which is at its length limit.

import { STATION, type StationKey } from "./settings";

// Spirit Lake (777:WA:SNTL, 3,520 ft) is the only station on the north side
// of the mountain.
export const CONTEXT_STATION = { SPIRIT_LAKE: "sp" } as const;
export type ContextStationKey = (typeof CONTEXT_STATION)[keyof typeof CONTEXT_STATION];
export const CONTEXT_STATION_KEYS: readonly ContextStationKey[] = Object.values(CONTEXT_STATION);

export const SHOWN_STATION = { ...STATION, ...CONTEXT_STATION } as const;
export type ShownStationKey = StationKey | ContextStationKey;
// The estimates' stations, then the context stations; no order is meant.
export const SHOWN_STATION_KEYS: readonly ShownStationKey[] = Object.values(SHOWN_STATION);

export function isContextStation(key: ShownStationKey): key is ContextStationKey {
  return CONTEXT_STATION_KEYS.some((context) => context === key);
}
