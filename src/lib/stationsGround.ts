// The ground under "Snow at the stations" (plan 14): the frame the relief map
// and the skyline share, the skyline itself, and where each station and
// sno-park sits in the frame. stationsGround.json is made by
// scripts/stations-ground.py from USGS 3DEP elevation and the mountain's config.

import ground from "./stationsGround.json";

// A place in the frame: 0 to 1 from the west edge (x) and from the north edge
// (y), with its distance and compass point from the summit.
export interface GroundPlace {
  fx: number;
  fy: number;
  miles: number;
  compass: string;
}

function skylinePoint(pair: readonly number[]): readonly [number, number] {
  const [share, ft] = pair;
  if (share === undefined || ft === undefined) {
    throw new Error("Reading src/lib/stationsGround.json: a skyline point is not [share, feet]");
  }
  return [share, ft];
}

export const GROUND = {
  widthKm: ground.width_km,
  heightKm: ground.height_km,
  image: ground.image,
  summit: ground.summit,
  // [share of the way across from the west edge, the highest ground there in feet]
  skyline: ground.skyline.map(skylinePoint),
} as const;

const PLACES: Readonly<Record<string, GroundPlace | undefined>> = ground.places;

// Fails loudly for a station or sno-park the ground file has no place for:
// run scripts/stations-ground.py after the mountain's config gains one.
export function placeOf(key: string): GroundPlace {
  const place = PLACES[key];
  if (place === undefined) {
    throw new Error(
      `Placing "${key}" on the stations map: src/lib/stationsGround.json has no place for it. Run scripts/stations-ground.py`,
    );
  }
  return place;
}

export const KM_PER_MILE = 1.609344;
export const KM_PER_FOOT = 0.0003048;
