// The front door at / (ADR-0020, layout 4; ADR-0024): every live mountain's
// name set large in the alpenglow, each with its snow at the base by its kind,
// shown once two or more mountains are live. The page writes FRONT_DOOR_ID's
// island; src/client/frontDoor.ts fills each row from that mountain's data.

import { baseReadout } from "./baseSnow";
import type { SiteData } from "./dataShapes";
import { nearestWords } from "./mountainWords";
import type { PageMountain, PagePark } from "./pageMountain";
import { parkSlug } from "./peakPaths";
import { NO_FIGURE } from "./seasonView";

export const FRONT_DOOR_ID = "front-door";
// The row a mountain's snow goes in, by its id.
export const FRONT_DOOR_ROW = "data-front-door";

// The site's own name is not settled (ADR-0017); until it is, the front door
// says what the site is.
export const FRONT_DOOR_TITLE = "Mountain snow and weather";
export const FRONT_DOOR_LEAD =
  "Snow at the base and weather up top, refreshed twice a day. Pick a mountain.";
export const FRONT_DOOR_DESCRIPTION =
  "Snow at the base and weather up top on Cascade volcanoes, refreshed twice a day.";

export interface FrontDoorEntry {
  id: string;
  park: PagePark;
}

// What the front door's script needs: each mountain's main sno-park, and the
// pages the old site's link fragments still open ("#lone-butte").
export interface FrontDoorIsland {
  entries: FrontDoorEntry[];
  hashPaths: Record<string, string>;
}

// Before the front door, "/" was St. Helens' page and "/#lone-butte" opened
// Lone Butte's; a fragment naming any live sno-park's own page still does.
export function hashPaths(mountains: readonly PageMountain[]): Record<string, string> {
  return Object.fromEntries(
    mountains.flatMap((mountain) =>
      mountain.parks.flatMap((park) =>
        park.path === null ? [] : [[`#${parkSlug(park.name)}`, park.path]],
      ),
    ),
  );
}

export interface FrontDoorSnow {
  // The depth, or null when the base shows no number.
  depth: string | null;
  line: string;
}

// A fitted or measured base: its depth and verdict. The nearest station: its
// depth, named as the station's, with how far and how much higher or lower
// it is (ADR-0018). None: no number.
export function frontDoorSnow(park: PagePark, data: SiteData): FrontDoorSnow {
  const readout = baseReadout(park, data);
  if (park.nearest !== null) {
    return {
      depth: readout.big,
      line: `${park.nearest.name} station, ${nearestWords(park.nearest)}`,
    };
  }
  if (readout.big === NO_FIGURE) {
    return { depth: null, line: `No snow station near ${park.shortName}` };
  }
  return { depth: readout.big, line: `${readout.note} at ${park.shortName}` };
}
