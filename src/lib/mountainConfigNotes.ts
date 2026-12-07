// Read a mountain's written sources and its ground (plan 08), for
// mountainConfig.ts; the pipeline's mountain_read_notes.py reads them the same
// way.

import type { Reader } from "./configReader";
import type {
  GroundConfig,
  LatLon,
  MountainConfig,
  NoteSourceConfig,
  SourceKind,
} from "./mountainConfigShape";
import { KEY, NOTE_FOR_FORECASTERS, SOURCE_KIND } from "./mountainConfigShape";

const SOURCE_KINDS: readonly SourceKind[] = Object.values(SOURCE_KIND);

export function readNoteSource(source: Reader): NoteSourceConfig {
  const window = source.optionalChild(KEY.WINDOW);
  return {
    key: source.str(KEY.KEY),
    source: source.str(KEY.SOURCE),
    who: source.optionalStr(KEY.WHO),
    fetchUrl: source.str(KEY.FETCH_URL),
    linkPrefix: source.str(KEY.LINK_PREFIX),
    noteFor: source.str(KEY.NOTE_FOR),
    kind: source.oneOf(KEY.KIND, SOURCE_KINDS),
    brief: source.str(KEY.BRIEF),
    maxChars: source.whole(KEY.MAX_CHARS),
    window: window && {
      start: window.str(KEY.START),
      ends: window.list(KEY.ENDS).map((end) => {
        if (typeof end !== "string") throw new Error(`Expected a window's ends to be text`);
        return end;
      }),
    },
  };
}

function readLatLon(place: Reader): LatLon {
  return { lat: place.num(KEY.LAT), lon: place.num(KEY.LON) };
}

export function readGround(ground: Reader, file: string): GroundConfig {
  const view = ground.child(KEY.VIEW);
  const read: GroundConfig = {
    center: readLatLon(ground.child(KEY.CENTER)),
    gridHalfM: ground.num(KEY.GRID_HALF_M),
    radiusM: ground.num(KEY.RADIUS_M),
    view: {
      viewpoint: readLatLon(view.child(KEY.VIEWPOINT)),
      eyeM: view.num(KEY.EYE_M),
      halfWidthDeg: view.num(KEY.HALF_WIDTH_DEG),
    },
  };
  if (!(read.radiusM > 0 && read.radiusM <= read.gridHalfM)) {
    throw new Error(
      `Reading ${file}: the views' radius_m must be above 0 and within the grid's grid_half_m, ` +
        `got ${String(read.radiusM)} and ${String(read.gridHalfM)}`,
    );
  }
  return read;
}

// Each source has its own key, and its note goes to a sno-park or the forecasters.
export function checkNotes(config: MountainConfig, file: string): void {
  const keys = config.notes.map((source) => source.key);
  if (new Set(keys).size !== keys.length) {
    throw new Error(`Reading ${file}: written source keys repeat: ${keys.join(", ")}`);
  }
  const parks = config.parks.map((park) => park.key);
  if (parks.includes(NOTE_FOR_FORECASTERS)) {
    throw new Error(`Reading ${file}: a sno-park may not be keyed ${NOTE_FOR_FORECASTERS}`);
  }
  const allowed = [...parks, NOTE_FOR_FORECASTERS];
  for (const source of config.notes) {
    if (!allowed.includes(source.noteFor)) {
      throw new Error(
        `Reading ${file}: written source ${source.key} is for ${source.noteFor}, ` +
          `not one of ${allowed.join(", ")}`,
      );
    }
  }
}
