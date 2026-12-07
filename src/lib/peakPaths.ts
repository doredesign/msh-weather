// Where each mountain's pages sit (ADR-0017): the mountain's at /peak/<id>/,
// and each of its sno-parks after the first at /peak/<id>/<slug>/, the slug
// made from the sno-park's name. Paths are relative to the site's base, as
// import.meta.env.BASE_URL gives it.

export const PEAK_DIRECTORY = "peak/";
const SNO_PARK_SUFFIX = / Sno-Park$/;
const NOT_A_SLUG_CHARACTER = /[^a-z0-9]+/g;
const EDGE_DASHES = /^-|-$/g;

export function mountainPath(mountainId: string): string {
  return `${PEAK_DIRECTORY}${mountainId}/`;
}

// "Lone Butte Sno-Park" becomes "lone-butte".
export function parkSlug(parkName: string): string {
  return parkName
    .replace(SNO_PARK_SUFFIX, "")
    .toLowerCase()
    .replace(NOT_A_SLUG_CHARACTER, "-")
    .replace(EDGE_DASHES, "");
}

export function parkPath(mountainId: string, parkName: string): string {
  return `${mountainPath(mountainId)}${parkSlug(parkName)}/`;
}
