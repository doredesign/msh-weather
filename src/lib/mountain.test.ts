import { describe, expect, it } from "vitest";

import {
  chartHeading,
  fallsCounts,
  freezingText,
  median,
  MODEL_FALLS,
  modelFalls,
  modelRain,
  nextDay,
  otherBase,
  periodBounds,
  periodSpan,
  pickedLevelId,
  rainSpread,
  seasonBase,
} from "./mountain";
import { PICK } from "./settings";
import { pacificMoment } from "./sunAndClock";
import { bivouacAccess, levelPeriod, modelPeriod, mountainLevel, spread } from "./testing/fixtures";
import { HOOD, MSH_LEVEL as LEVEL, ST_HELENS } from "./testing/mountains";

describe("seasonBase", () => {
  it("follows the Forest Service when it says open or closed", () => {
    expect(seasonBase(ST_HELENS, bivouacAccess({ open: true }), "2026-12-20")).toBe(LEVEL.BIVOUAC);
    expect(seasonBase(ST_HELENS, bivouacAccess({ open: false }), "2026-07-01")).toBe(LEVEL.MARBLE);
  });

  it("falls back to the usual season, December 15 to May 15 at Marble Mountain", () => {
    const unread = bivouacAccess({ open: null });
    expect(seasonBase(ST_HELENS, unread, "2026-12-15")).toBe(LEVEL.MARBLE);
    expect(seasonBase(ST_HELENS, unread, "2027-05-15")).toBe(LEVEL.MARBLE);
    expect(seasonBase(ST_HELENS, unread, "2027-05-16")).toBe(LEVEL.BIVOUAC);
    expect(seasonBase(ST_HELENS, undefined, "2026-12-14")).toBe(LEVEL.BIVOUAC);
  });

  it("swaps between the two bases and maps the picker's base to the one in use", () => {
    expect(otherBase(ST_HELENS, LEVEL.MARBLE)).toBe(LEVEL.BIVOUAC);
    expect(pickedLevelId(ST_HELENS, PICK.BASE, LEVEL.BIVOUAC)).toBe(LEVEL.BIVOUAC);
    expect(pickedLevelId(ST_HELENS, PICK.SUMMIT, LEVEL.MARBLE)).toBe(LEVEL.SUMMIT);
    expect(pickedLevelId(ST_HELENS, PICK.MID, LEVEL.MARBLE)).toBe(LEVEL.MID);
  });
});

// Plan 08, stage D: a mountain with one base level all year (Hood) has no
// season to follow and no other base to offer.
describe("a mountain with one base", () => {
  it("uses its one base all year, whatever the date", () => {
    expect(seasonBase(HOOD, undefined, "2026-07-01")).toBe("timberline");
    expect(seasonBase(HOOD, undefined, "2026-12-20")).toBe("timberline");
    expect(otherBase(HOOD, "timberline")).toBeNull();
    expect(pickedLevelId(HOOD, PICK.MID, "timberline")).toBe("mid");
  });
});

describe("nextDay", () => {
  it("takes the coldest and warmest of any model, the strongest middle wind, and two periods of snow", () => {
    expect(nextDay(mountainLevel(LEVEL.SUMMIT))).toEqual({
      low: 12,
      high: 22,
      wind: 30,
      snow: 3,
      snowLow: 1.5,
      snowHigh: 5,
      rain: 0,
      freezing: 3500,
    });
  });

  it("counts rain only in rain and mixed periods", () => {
    const level = mountainLevel(LEVEL.MARBLE, {
      periods: [
        levelPeriod({ type: "rain", precip: spread(0.4) }),
        levelPeriod({ type: "snow", precip: spread(1) }),
      ],
    });
    expect(nextDay(level).rain).toBeCloseTo(0.4);
  });
});

describe("chartHeading and freezingText", () => {
  it("names the level and says the next 24 hours' snow once", () => {
    expect(chartHeading(ST_HELENS, mountainLevel(LEVEL.SUMMIT))).toEqual({
      title: "Summit, 8,363 ft",
      detail: "Next 24 hours: the models give 2 to 5 in of new snow.",
    });
    const base = mountainLevel(LEVEL.MARBLE, {
      name: "Base",
      elev_ft: 2700,
      periods: [levelPeriod({ snow: spread(0) })],
    });
    expect(chartHeading(ST_HELENS, base)).toEqual({
      title: "Base, 2,700 ft",
      detail: "Next 24 hours: no model has new snow.",
    });
    expect(freezingText(mountainLevel(LEVEL.SUMMIT))).toBe("3,500 ft");
  });
});

describe("per-model weather", () => {
  it("calls 75% snow snow, 25% or less rain, between mixed, and a dry period dry", () => {
    expect(modelFalls(modelPeriod({ snow_share: 0.8 }))).toBe(MODEL_FALLS.SNOW);
    expect(modelFalls(modelPeriod({ snow_share: 0.2 }))).toBe(MODEL_FALLS.RAIN);
    expect(modelFalls(modelPeriod({ snow_share: 0.5 }))).toBe(MODEL_FALLS.MIX);
    expect(modelFalls(modelPeriod({ precip_in: 0 }))).toBe(MODEL_FALLS.DRY);
    expect(modelRain(modelPeriod({ precip_in: 0.4, snow_share: 0.25 }))).toBeCloseTo(0.3);
  });

  it("takes the median of the models' rain and counts what each model calls the period", () => {
    expect(median([3, 1, 2])).toBe(2);
    expect(median([1, 2, 3, 4])).toBe(2.5);
    expect(median([])).toBe(0);
    expect(rainSpread(levelPeriod())).toEqual({ mid: 0.05, lo: 0, hi: 0.1 });
    expect(rainSpread(levelPeriod({ models: {} }))).toEqual({ mid: 0, lo: 0, hi: 0 });
    expect(fallsCounts(levelPeriod())).toBe("1 snow, 1 mixed");
  });
});

describe("periods", () => {
  it("uses a period's own start and end, or 6 to 6 when it has none", () => {
    const withTimes = levelPeriod();
    expect(periodBounds(withTimes, pacificMoment)).toEqual([
      Date.parse("2026-12-02T15:33:33+00:00"),
      Date.parse("2026-12-03T00:25:53+00:00"),
    ]);
    const night = { ...levelPeriod({ period: "Night" }) };
    delete night.start;
    delete night.end;
    expect(periodBounds(night, pacificMoment)).toEqual([
      Date.parse("2026-12-03T02:00:00Z"),
      Date.parse("2026-12-03T14:00:00Z"),
    ]);
    expect(periodSpan(night)).toBe("6 PM to 6 AM");
    expect(periodSpan(withTimes)).toBe("7:33 AM to 4:25 PM");
  });
});
