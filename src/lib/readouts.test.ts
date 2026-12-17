import { describe, expect, it } from "vitest";

import type { BivouacStatus } from "./bivouac";
import type { ParkModelDay } from "./dataShapes";
import type { NextDay } from "./mountain";
import type { Conditions } from "./readouts";
import { freshSnow, pickReadouts, rainAhead, readConditions } from "./readouts";
import { MODE } from "./seasonView";
import { LEVEL } from "./settings";
import {
  estimateBasis,
  levelPeriod,
  modelDay,
  modelPeriod,
  mountainLevel,
  park,
  spread,
} from "./testing/fixtures";
import { VERDICT } from "./verdict";

const TODAY = "2026-12-04";

const CALM: NextDay = {
  low: 16,
  high: 28,
  wind: 30,
  snow: 0,
  snowLow: 0,
  snowHigh: 0,
  rain: 0,
  freezing: 5730,
};

const BIVOUAC_NEWS: BivouacStatus = {
  isOpen: false,
  url: "https://example.test",
  line: "Closed",
  since: "December 1",
  isNews: true,
  checked: "Dec 2",
};

const snowDay = (date: string, mid: number): ParkModelDay =>
  modelDay({ date, snow: spread(mid, 0, mid) });

// Half days at the sno-park; rain or dry.
const rainPeriod = (date: string, inches: number) =>
  levelPeriod({
    date,
    type: inches > 0 ? "rain" : "none",
    precip: spread(inches),
    models: { gfs: modelPeriod({ precip_in: inches, snow_share: 0, snow_in: 0 }) },
  });

function conditions(overrides: Partial<Conditions> = {}): Conditions {
  return {
    park: { shortName: "Marble Mountain", now: 10, verdict: VERDICT.THIN, mark: null },
    series: [
      ["2026-12-02", 10],
      ["2026-12-03", 10],
      ["2026-12-04", 10],
    ],
    parkDays: [snowDay("2026-12-04", 1), snowDay("2026-12-05", 1), snowDay("2026-12-06", 0)],
    parkLevel: mountainLevel(LEVEL.MARBLE, {
      periods: [rainPeriod("2026-12-04", 0), rainPeriod("2026-12-04", 0)],
    }),
    summit: CALM,
    summitElevFt: 8363,
    bivouac: { ...BIVOUAC_NEWS, isNews: false },
    today: TODAY,
    ...overrides,
  };
}

const RAINY = mountainLevel(LEVEL.MARBLE, {
  periods: [rainPeriod("2026-12-04", 0), rainPeriod("2026-12-05", 0.4)],
});
const BIG_SNOW = [snowDay("2026-12-04", 3), snowDay("2026-12-05", 4), snowDay("2026-12-06", 2)];
const FRESH: Conditions["series"] = [
  ["2026-12-02", 4],
  ["2026-12-03", 6],
  ["2026-12-04", 10],
];
const WINDY: NextDay = { ...CALM, wind: 55 };
const WARM: NextDay = { ...CALM, freezing: 9100 };

const secondName = (mode: (typeof MODE)[keyof typeof MODE], given: Conditions): string =>
  pickReadouts(mode, given)[1].name;

describe("pickReadouts in winter", () => {
  it("always leads with the sno-park's depth", () => {
    expect(pickReadouts(MODE.WINTER, conditions())[0]).toMatchObject({
      name: "Marble Mountain",
      big: "10",
    });
  });

  // One row per rule, then the order when several apply at once.
  it.each([
    ["nothing pressing", conditions(), "Snow coming"],
    ["rain on the snow", conditions({ parkLevel: RAINY }), "Rain at Marble Mountain"],
    ["high summit wind", conditions({ summit: WINDY }), "Summit wind"],
    ["big snow coming", conditions({ parkDays: BIG_SNOW }), "Snow coming"],
    ["fresh snow", conditions({ series: FRESH }), "New snow"],
    ["a warm-up", conditions({ summit: WARM }), "Freezing level"],
    ["rain beats wind", conditions({ parkLevel: RAINY, summit: WINDY }), "Rain at Marble Mountain"],
    ["wind beats big snow", conditions({ summit: WINDY, parkDays: BIG_SNOW }), "Summit wind"],
    ["big snow beats fresh snow", conditions({ parkDays: BIG_SNOW, series: FRESH }), "Snow coming"],
    ["fresh snow beats a warm-up", conditions({ series: FRESH, summit: WARM }), "New snow"],
  ])("%s", (_case, given, expected) => {
    expect(secondName(MODE.WINTER, given)).toBe(expected);
  });

  it("words each condition with its number and reason", () => {
    expect(pickReadouts(MODE.WINTER, conditions({ parkLevel: RAINY }))[1]).toEqual({
      name: "Rain at Marble Mountain",
      big: "0.4",
      unit: "in",
      note: "Saturday, on the snow",
      isLoud: true,
      mark: null,
    });
    expect(pickReadouts(MODE.WINTER, conditions({ series: FRESH }))[1]).toMatchObject({
      big: "6",
      note: "Last 2 days at Marble Mountain",
    });
    expect(pickReadouts(MODE.WINTER, conditions({ summit: WARM }))[1]).toMatchObject({
      big: "9,100",
      note: "Above the summit, next 24 hours",
    });
    expect(pickReadouts(MODE.WINTER, conditions({ parkDays: BIG_SNOW }))[1]).toMatchObject({
      big: "9",
      isLoud: true,
    });
  });

  it("leaves rain on bare ground out", () => {
    const bare = conditions({
      parkLevel: RAINY,
      park: { shortName: "Marble Mountain", now: 0, verdict: VERDICT.BARE, mark: null },
    });
    expect(secondName(MODE.WINTER, bare)).toBe("Snow coming");
  });
});

describe("pickReadouts in climbing season", () => {
  it("leads with the Bivouac while it is news, then the most pressing condition", () => {
    const news = conditions({ bivouac: BIVOUAC_NEWS });
    expect(pickReadouts(MODE.CLIMBING, news)[0]).toMatchObject({
      name: "Climbers Bivouac",
      big: "Closed",
      note: "Since December 1",
    });
    expect(secondName(MODE.CLIMBING, news)).toBe("Summit wind");
    expect(secondName(MODE.CLIMBING, conditions({ bivouac: BIVOUAC_NEWS, summit: WARM }))).toBe(
      "Freezing level",
    );
  });

  it.each([
    ["nothing pressing", conditions(), "Freezing level"],
    ["new snow up top", conditions({ summit: { ...CALM, snow: 3 } }), "New snow up top"],
    ["rain up top", conditions({ summit: { ...CALM, rain: 0.3 } }), "Rain up top"],
    ["a warm-up", conditions({ summit: WARM }), "Freezing level"],
    ["a calm dry day", conditions({ summit: { ...CALM, wind: 12 } }), "Summit"],
  ])("leads with the summit wind; %s", (_case, given, expected) => {
    const [first, second] = pickReadouts(MODE.CLIMBING, given);
    expect(first.name).toBe("Summit wind");
    expect(second.name).toBe(expected);
  });

  it("marks a high summit wind loud", () => {
    expect(pickReadouts(MODE.CLIMBING, conditions({ summit: WINDY }))[0].isLoud).toBe(true);
  });
});

describe("the conditions", () => {
  it("adds up rain at the sno-park from today, naming its first day", () => {
    expect(rainAhead(RAINY, TODAY)).toEqual({ inches: 0.4, date: "2026-12-05" });
    expect(rainAhead(RAINY, "2026-12-06")).toEqual({ inches: 0, date: null });
  });

  it("measures fresh snow as the estimate's rise over two days, never below zero", () => {
    expect(freshSnow(FRESH)).toBe(6);
    expect(
      freshSnow([
        ["2026-12-02", 10],
        ["2026-12-03", 8],
        ["2026-12-04", 5],
      ]),
    ).toBe(0);
    expect(freshSnow([["2026-12-04", 5]])).toBe(0);
  });

  it("reads the main page's sno-park and the summit from the data", () => {
    const summit = mountainLevel(LEVEL.SUMMIT);
    const page = {
      estimate: {
        parks: {
          marble: {
            name: "Marble Mountain Sno-Park",
            now: 2,
            verdict: "bare",
            series: FRESH,
          },
        },
      },
      forecast: {
        mountain: { levels: [summit, mountainLevel(LEVEL.MARBLE)] },
        parks: { marble: { elev_ft: 2700, days: BIG_SNOW } },
      },
      bivouac: null,
    } as unknown as Parameters<typeof readConditions>[0];
    const read = readConditions(page, TODAY);
    expect(read.park).toEqual({
      shortName: "Marble Mountain",
      now: 2,
      verdict: VERDICT.BARE,
      mark: null,
    });
    expect(read.summitElevFt).toBe(8363);
    expect(read.bivouac).toBeNull();
    expect(read.parkDays).toBe(BIG_SNOW);
  });

  it("gives the sno-park's readout the mark on how its estimate was worked out", () => {
    const marble = park({ now: 6.4, basis: estimateBasis() });
    const page = {
      estimate: { parks: { marble } },
      forecast: {
        mountain: { levels: [mountainLevel(LEVEL.SUMMIT), mountainLevel(LEVEL.MARBLE)] },
        parks: { marble: { elev_ft: 2700, days: BIG_SNOW } },
      },
      bivouac: null,
    } as unknown as Parameters<typeof readConditions>[0];
    const readout = pickReadouts(MODE.WINTER, readConditions(page, TODAY))[0];
    expect(readout.mark?.chip).toBe("±\u00a08\u00a0in");
  });
});
