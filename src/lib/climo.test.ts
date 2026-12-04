import { describe, expect, it } from "vitest";

import { climoBandPoint, pastSeasonValues, pastSummary, percentile, seasonDayIndex } from "./climo";

const SERIES = {
  seasons: {
    "2008-09": [
      [30, 10],
      [33, 14],
      [60, 40],
    ] as [number, number][],
    "2009-10": [[31, 2]] as [number, number][],
    "2010-11": [[90, 50]] as [number, number][],
  },
};

describe("seasonDayIndex", () => {
  it("counts days from November 1 of the date's season, negative in October", () => {
    expect(seasonDayIndex("2026-11-01")).toBe(0);
    expect(seasonDayIndex("2026-12-02")).toBe(31);
    expect(seasonDayIndex("2027-01-01")).toBe(61);
    expect(seasonDayIndex("2026-10-01")).toBe(-31);
  });
});

describe("pastSeasonValues", () => {
  it("averages each season's readings within four days, and skips seasons with none", () => {
    expect(pastSeasonValues(SERIES, 31)).toEqual([
      { season: "2008-09", inches: 12 },
      { season: "2009-10", inches: 2 },
    ]);
  });
});

describe("percentile", () => {
  it("interpolates between ranks as the old page did", () => {
    expect(percentile([0, 10, 20, 30], 0.5)).toBe(15);
    expect(percentile([5], 0.25)).toBe(5);
    expect(percentile([], 0.5)).toBeNull();
  });
});

describe("pastSummary", () => {
  it("counts seasons with enough, skiable and good snow", () => {
    const summary = pastSummary([
      { season: "a", inches: 2 },
      { season: "b", inches: 5 },
      { season: "c", inches: 13 },
      { season: "d", inches: 30 },
    ]);
    expect(summary).toEqual({ count: 4, skiable: 2, good: 1, enough: 3 });
  });
});

describe("climoBandPoint", () => {
  it("gives the middle half and median on a date in the record", () => {
    expect(climoBandPoint(SERIES, "2026-12-02")).toEqual({
      date: "2026-12-02",
      lo: 4.5,
      mid: 7,
      hi: 9.5,
    });
  });

  it("has nothing before November 1 or past the record's end", () => {
    expect(climoBandPoint(SERIES, "2026-10-20")).toBeNull();
    expect(climoBandPoint(SERIES, "2027-05-15")).toBeNull();
  });
});
