// Read a mountain's "page" block and its access page's usual closed days
// (plan 08, stage D), for mountainConfig.ts; the pipeline's mountain_page.py
// and mountain_read.py read them the same way. Only what no rule over the rest
// of the config gives is written there (pageMountain.ts works out the rest).

import type { Reader } from "./configReader";
import type { AccessConfig, MonthDay, MountainConfig, PageCopyConfig } from "./mountainConfigShape";
import { KEY } from "./mountainConfigShape";
import { ROUTE_LAYERS } from "./settings";

const MONTHS = 12;
const DAYS_IN_A_MONTH = 31;

function readMonthDay(day: Reader, where: string): MonthDay {
  const monthDay = { month: day.whole(KEY.MONTH), day: day.whole(KEY.DAY) };
  const isReal =
    monthDay.month >= 1 &&
    monthDay.month <= MONTHS &&
    monthDay.day >= 1 &&
    monthDay.day <= DAYS_IN_A_MONTH;
  if (!isReal) throw new Error(`${where}: no such day as ${JSON.stringify(monthDay)}`);
  return monthDay;
}

export function readAccess(top: Reader, file: string): AccessConfig | null {
  if (!top.has(KEY.ACCESS)) return null;
  const access = top.child(KEY.ACCESS);
  const closed = access.child(KEY.USUALLY_CLOSED);
  const where = `Reading ${file}: access.usually_closed`;
  return {
    key: access.str(KEY.KEY),
    url: access.str(KEY.URL),
    usuallyClosed: {
      from: readMonthDay(closed.child(KEY.FROM), where),
      to: readMonthDay(closed.child(KEY.TO), where),
    },
  };
}

export function readPage(top: Reader): PageCopyConfig {
  const page = top.child(KEY.PAGE);
  return {
    aimHeightM: page.whole(KEY.AIM_HEIGHT_M),
    openingCloser: page.num(KEY.OPENING_CLOSER),
    stationOrder: page.strings(KEY.STATION_ORDER),
    nwacWeatherLine: page.optionalStr(KEY.NWAC_WEATHER_LINE),
    reportsIntro: page.str(KEY.REPORTS_INTRO),
    writtenSources: page.str(KEY.WRITTEN_SOURCES),
    coarseModelFt: page.optionalWhole(KEY.COARSE_MODEL_FT),
    calibrationCredit: page.optionalStr(KEY.CALIBRATION_CREDIT),
    aboutEstimate: page.textEntries(KEY.ABOUT_ESTIMATE),
    routeLayers: page.children(KEY.ROUTE_LAYERS).map((layer) => ({
      layer: layer.oneOf(KEY.LAYER, ROUTE_LAYERS),
      name: layer.str(KEY.NAME),
      note: layer.str(KEY.NOTE),
    })),
    linksPeek: page.str(KEY.LINKS_PEEK),
    links: page.children(KEY.LINKS).map((link) => ({
      title: link.str(KEY.TITLE),
      url: link.str(KEY.URL),
      park: link.optionalStr(KEY.PARK),
    })),
  };
}

// Every station listed once, every sno-park a link or paragraph names real,
// and no route layer named twice.
export function checkPage(config: MountainConfig, file: string): void {
  const { page } = config;
  const where = `Reading ${file}: page`;
  const stations = config.stations.map((station) => station.key);
  const order = page.stationOrder;
  if (order.length !== stations.length || stations.some((key) => !order.includes(key))) {
    throw new Error(`${where}.station_order: must list each station once, got ${order.join(", ")}`);
  }
  const parks = config.parks.map((park) => park.key);
  const named = [
    ...page.links.flatMap((link) => (link.park === null ? [] : [link.park])),
    ...page.aboutEstimate.map(([park]) => park),
  ];
  const unknown = named.filter((park) => !parks.includes(park));
  if (unknown.length > 0) throw new Error(`${where}: unknown sno-parks ${unknown.join(", ")}`);
  const layers = page.routeLayers.map((text) => text.layer);
  if (new Set(layers).size !== layers.length) {
    throw new Error(`${where}.route_layers: layers repeat: ${layers.join(", ")}`);
  }
}
