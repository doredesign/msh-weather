// Small, hand-built pieces of this run's JSON for the unit tests, in the
// pipeline's shapes. Each builder takes only what a test cares about.

import { AGREEMENT, DAILY_PERIOD } from "../contractValues";
import type {
  BasisReport,
  BasisStation,
  BivouacAccess,
  EstimateBasis,
  LevelPeriod,
  ModelPeriod,
  MountainLevel,
  NwsDay,
  ParkData,
  ParkModelDay,
  Spread,
  StationData,
} from "../dataShapes";
import { ESTIMATE_WAY, REPORT_SOURCE, REPORT_STATUS } from "../reportSettings";
import type { LevelId } from "../settings";
import { STATION } from "../settings";

export const spread = (mid: number, low = mid, high = mid, count = 5): Spread => ({
  mid,
  lo: low,
  hi: high,
  n: count,
});

export function nwsDay(overrides: Partial<NwsDay> = {}): NwsDay {
  return {
    date: "2026-12-02",
    snow_in: 0,
    precip_in: 0,
    tmax_f: 39,
    tmin_f: 32,
    tmean_f: 35.5,
    pop: 13,
    snowlevel_min_ft: 2100,
    snowlevel_max_ft: 3400,
    ...overrides,
  };
}

export function park(overrides: Partial<ParkData> = {}): ParkData {
  return {
    name: "Marble Mountain Sno-Park",
    elev: 2700,
    lat: 46.1468,
    lon: -122.1569,
    now: 1.5,
    err: 8,
    method: "June Lake + Pepper Creek",
    verdict: "bare",
    series: [
      ["2026-11-30", 0],
      ["2026-12-01", 1.5],
      ["2026-12-02", 1.5],
    ],
    forecast: {
      grid: "PQR/135,129",
      grid_elev_ft: 2710,
      updated: "2026-12-02T22:41:24+00:00",
      days: [nwsDay(), nwsDay({ date: "2026-12-03", snow_in: 0.2, precip_in: 0.27 })],
      periods: [],
    },
    projection: [
      ["2026-12-02", 0.4],
      ["2026-12-03", 0],
    ],
    projection_range: [
      ["2026-12-02", 0.4, 0.4],
      ["2026-12-03", 0, 0.6],
    ],
    ...overrides,
  };
}

export function station(overrides: Partial<StationData> = {}): StationData {
  return {
    name: "June Lake",
    elev: 3440,
    triplet: "553:WA:SNTL",
    lat: 46.14,
    lon: -122.15,
    latest: null,
    forecast: null,
    series: [
      ["2026-11-30", 2],
      ["2026-12-01", 3],
      ["2026-12-02", 5],
    ],
    projection: [["2026-12-03", 6]],
    projection_range: [["2026-12-03", 4, 9]],
    ...overrides,
  };
}

export function modelPeriod(overrides: Partial<ModelPeriod> = {}): ModelPeriod {
  return {
    tmax_f: 30,
    tmin_f: 25,
    snow_share: 1,
    precip_in: 0.2,
    snow_in: 2,
    frz_ft: 4000,
    wind_mph: 10,
    wind_dir: "SW",
    ...overrides,
  };
}

export function levelPeriod(overrides: Partial<LevelPeriod> = {}): LevelPeriod {
  return {
    date: "2026-12-02",
    period: "Day",
    start: "2026-12-02T15:33:33+00:00",
    end: "2026-12-03T00:25:53+00:00",
    type: "snow",
    tmax: spread(30, 28, 32),
    tmin: spread(25, 23, 27),
    wind: spread(10, 5, 15),
    gust: spread(15, 10, 20),
    precip: spread(0.2, 0.1, 0.3),
    snow: spread(2, 1, 3),
    frz: spread(4000, 3500, 4500),
    wind_dir: "SW",
    agree: AGREEMENT.MEDIUM,
    models: { gfs: modelPeriod(), ifs: modelPeriod({ snow_in: 1, snow_share: 0.5 }) },
    ...overrides,
  };
}

// A level with four 3-hourly steps from 2026-12-02 21:00 UTC.
export function mountainLevel(id: LevelId, overrides: Partial<MountainLevel> = {}): MountainLevel {
  return {
    id,
    name: "Summit",
    place: "Crater rim",
    elev_ft: 8363,
    series: {
      times: [
        "2026-12-02T21:00:00+00:00",
        "2026-12-03T00:00:00+00:00",
        "2026-12-03T03:00:00+00:00",
        "2026-12-03T06:00:00+00:00",
      ],
      t: { mid: [20, 18, 16, 15], lo: [18, 16, null, 12], hi: [22, 21, 19, 17] },
      wind: { mid: [20, 25, 30, null], lo: [15, 20, 22, null], hi: [25, 31, 40, null] },
      frz: {
        mid: [5000, 5200, 5400, 5600],
        lo: [4500, 4700, 4900, 5100],
        hi: [5500, 5700, 5900, 6100],
      },
      dir: [225, 230, null, 240],
      models: {
        gfs: { t: [20, 18, 16, 15], wind: [20, 25, 30, null], frz: [5000, 5200, 5400, 5600] },
        nws: {
          t: [null, null, null, null],
          wind: [null, null, null, null],
          frz: [null, null, null, null],
        },
      },
    },
    periods: [
      levelPeriod(),
      levelPeriod({
        period: "Night",
        start: "2026-12-03T00:25:53+00:00",
        end: "2026-12-03T15:34:00+00:00",
        snow: spread(1, 0.5, 2),
        frz: spread(3000),
      }),
    ],
    ...overrides,
  };
}

// A sno-park's day across the models, with no model unless the test gives one.
export function modelDay(overrides: Partial<ParkModelDay> = {}): ParkModelDay {
  return {
    date: "2026-12-02",
    period: DAILY_PERIOD,
    start: "2026-12-02T08:00:00+00:00",
    end: "2026-12-03T08:00:00+00:00",
    tmax: null,
    tmin: null,
    wind: null,
    gust: null,
    precip: null,
    snow: null,
    frz: null,
    wind_dir: null,
    agree: AGREEMENT.SINGLE,
    models: {},
    ...overrides,
  };
}

export function bivouacAccess(overrides: Partial<BivouacAccess> = {}): BivouacAccess {
  return {
    open: false,
    badge: "Site Closed",
    conditions: "12/01/2026: Forest Road 81-830 is closed and gated for the winter.",
    closes: null,
    url: "https://www.fs.usda.gov/r06/giffordpinchot/recreation/trailhead-climbers-bivouac-summer-climbing-route",
    checked_utc: "2026-12-02T22:56:52+00:00",
    ...overrides,
  };
}

// Plan 09's example, Marble Mountain on 2026-12-16: the Forest Service's Dec 14
// report of about 8 in, carried forward by the formula's 1.6 in drop since.
export function basisReport(overrides: Partial<BasisReport> = {}): BasisReport {
  return {
    source: REPORT_SOURCE.FOREST_SERVICE,
    date: "2026-12-14",
    depth_in: 8,
    phrase: 'about 8" of snow at Marble Mountain',
    url: "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain",
    formula_then_in: 12.6,
    change_in: -1.6,
    status: REPORT_STATUS.USED,
    ...overrides,
  };
}

// The Institute's Dec 10 report, refused: the formula rose 9 in after it.
export function instituteReport(overrides: Partial<BasisReport> = {}): BasisReport {
  return basisReport({
    source: REPORT_SOURCE.MSHI,
    date: "2026-12-10",
    depth_in: 12,
    phrase: "about a foot of snow at Marble Mtn Sno-Park",
    url: "https://www.mshinstitute.org/current-conditions",
    formula_then_in: 2,
    change_in: 9,
    status: REPORT_STATUS.CHANGED,
    ...overrides,
  });
}

export const basisStations = (): BasisStation[] => [
  { key: STATION.JUNE_LAKE, name: "June Lake", depth_in: 14, time_utc: "2026-12-16 12:00Z" },
  { key: STATION.PEPPER_CREEK, name: "Pepper Creek", depth_in: 9, time_utc: "2026-12-16 12:00Z" },
];

export function estimateBasis(overrides: Partial<EstimateBasis> = {}): EstimateBasis {
  return {
    way: ESTIMATE_WAY.REPORT,
    formula_in: 11,
    stations: basisStations(),
    reports: [basisReport(), instituteReport()],
    ...overrides,
  };
}
