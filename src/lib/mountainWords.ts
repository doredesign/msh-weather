// The words about a mountain that a rule works out from its config (plan 08,
// stage D), each giving Mount St. Helens' exact words from its config: the
// page's title and description, a sno-park page's, where the views are seen
// from, the ECMWF credit's tail, and how far the nearest station is.

import { formatNumber } from "./format";
import type { MonthDay } from "./mountainConfigShape";
import { SNOW_KIND } from "./mountainConfigShape";
import type { NearestStation, PageMountain, PagePark } from "./pageMountain";
import { levelOf, mainPark } from "./pageMountain";
import { NWS_OFFICE_NAME } from "./settings";

export function siteTitle(mountain: PageMountain): string {
  return `${mountain.name} snow and weather`;
}

export function siteDescription(mountain: PageMountain): string {
  return `Snow at ${mainPark(mountain).name} and weather on ${mountain.name}, refreshed twice a day.`;
}

export function parkPageTitle(park: PagePark): string {
  return `${park.name} snow`;
}

const PARK_PAGE_LEAD: Record<PagePark["kind"], string> = {
  [SNOW_KIND.ESTIMATE]: "Estimated snow depth",
  [SNOW_KIND.MEASURED]: "Measured snow depth",
  [SNOW_KIND.NEAREST_STATION]: "The nearest station's snow depth",
  [SNOW_KIND.NONE]: "Nearby snow depths",
};

export function parkPageDescription(park: PagePark): string {
  return `${PARK_PAGE_LEAD[park.kind]} and the 7-day forecast at ${park.name}, refreshed twice a day.`;
}

export function satelliteAlt(mountain: PageMountain): string {
  return `${mountain.name} from the ${mountain.viewFrom}, as the latest clear satellite passes show it`;
}

export function profileCaption(mountain: PageMountain): string {
  return `${mountain.name} from the ${mountain.viewFrom}, from USGS elevation data in true proportion, with each forecast level where it is on the mountain. Tap a level to see its forecast.`;
}

export function profileLabel(mountain: PageMountain): string {
  return `${mountain.name} from the ${mountain.viewFrom} with the three forecast elevations marked where they are on the mountain`;
}

export function ecmwfTail(mountain: PageMountain): string {
  return `. ECMWF does not accept any liability whatsoever for any error or omission in the data, their availability, or for any loss or damage arising from their use. Subset to the ${mountain.name} area and turned into charts.`;
}

export function nwacWeatherLine(mountain: PageMountain): string {
  return `Their mountain weather forecast has a line for ${mountain.name}, with snow levels and ridge winds.`;
}

export function nwsOfficeName(office: string): string {
  const name = NWS_OFFICE_NAME[office];
  if (name === undefined) throw new Error(`No name for the NWS office ${office} (NWS_OFFICE_NAME)`);
  return name;
}

// "0.7 mi away, 559 ft lower" (ADR-0018): never the base's depth, only where the station is.
export function nearestWords(nearest: NearestStation): string {
  const miles = nearest.miles < 10 ? nearest.miles.toFixed(1) : String(Math.round(nearest.miles));
  const gap = Math.abs(nearest.heightFt);
  const height =
    nearest.heightFt === 0
      ? "at the same height"
      : `${formatNumber(gap)} ft ${nearest.heightFt > 0 ? "higher" : "lower"}`;
  return `${miles} mi away, ${height}`;
}

const MONTH_NAMES = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];
const EARLY_UNTIL_DAY = 10;
const MID_UNTIL_DAY = 20;

// December 15 is "mid-December".
export function roughDate(day: MonthDay): string {
  const month = MONTH_NAMES[day.month - 1] ?? "";
  if (day.day <= EARLY_UNTIL_DAY) return `early ${month}`;
  return day.day <= MID_UNTIL_DAY ? `mid-${month}` : `late ${month}`;
}

const feetText = (feet: number): string => `${formatNumber(feet)} ft`;

// "the summit (8,363 ft), mid-mountain (6,000 ft), the base (...) and each sno-park"
export function forecastLevelsText(mountain: PageMountain): string {
  const summit = levelOf(mountain, mountain.summitLevel);
  const mid = levelOf(mountain, mountain.midLevel);
  return `the summit (${feetText(summit.elevFt)}), mid-mountain (${feetText(mid.elevFt)}), the base (${baseText(mountain)}) and each sno-park`;
}

function baseText(mountain: PageMountain): string {
  const { seasonal, access } = mountain;
  if (seasonal === null || access === null) {
    return mountain.baseLevels
      .map((id) => levelOf(mountain, id))
      .map((level) => `${level.place} at ${feetText(level.elevFt)}`)
      .join(", ");
  }
  const winter = levelOf(mountain, seasonal.winter);
  const summer = levelOf(mountain, seasonal.summer);
  const { from, to } = access.usuallyClosed;
  return `${winter.place} at ${feetText(winter.elevFt)} from ${roughDate(from)} to ${roughDate(to)}, ${summer.place} at ${feetText(summer.elevFt)} the rest of the year`;
}

export function coarseModelText(coarseModelFt: number | null): string {
  return coarseModelFt === null
    ? ""
    : ` Coarse models smooth the mountain down to roughly ${feetText(coarseModelFt)}, so they tend to under-forecast snow near the summit.`;
}
