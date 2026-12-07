import { describe, expect, it } from "vitest";

import type { ParkModelDay } from "./dataShapes";
import {
  hashForMode,
  isHugeReadout,
  MODE,
  parkForHash,
  parkReadout,
  readHash,
  SECTION,
  SECTION_ORDER,
  snowComingReadout,
} from "./seasonView";
import { HOOD, LONE_BUTTE, ST_HELENS } from "./testing/mountains";
import { VERDICT } from "./verdict";

describe("section order", () => {
  it("leads winter with the mountain then the sno-park forecast, snow depth above forecasters", () => {
    expect(SECTION_ORDER[MODE.WINTER]).toEqual([
      SECTION.MOUNTAIN,
      SECTION.SEVEN_DAY,
      SECTION.SNOW_DEPTH,
      SECTION.FORECASTERS,
      SECTION.REPORTS,
      SECTION.MORE,
    ]);
  });

  it("drops the sno-park forecast and depth in climbing season for a one-line sno-park section", () => {
    const climbing = SECTION_ORDER[MODE.CLIMBING];
    expect(climbing).not.toContain(SECTION.SEVEN_DAY);
    expect(climbing).not.toContain(SECTION.SNOW_DEPTH);
    expect(climbing).toContain(SECTION.PARKS);
  });
});

describe("readHash and hashForMode", () => {
  it("opens climbing season from #climbing, and knows the old #lone-butte link", () => {
    expect(readHash("#climbing", ST_HELENS)).toBe(MODE.CLIMBING);
    expect(readHash("#lone-butte", ST_HELENS)).toBe(MODE.WINTER);
    expect(readHash("", ST_HELENS)).toBe(MODE.WINTER);
    expect(parkForHash(ST_HELENS, "#lone-butte")).toBe(LONE_BUTTE);
    expect(parkForHash(ST_HELENS, "#climbing")).toBeNull();
    expect(hashForMode(MODE.CLIMBING)).toBe("#climbing");
    expect(hashForMode(MODE.WINTER)).toBe("");
  });
});

// Plan 08, stage D: a mountain with no climbing season's base has no climbing view.
describe("a mountain with one base all year", () => {
  it("stays in the winter view whatever the link says", () => {
    expect(readHash("#climbing", HOOD)).toBe(MODE.WINTER);
  });
});

describe("header readouts", () => {
  it("shows the sno-park's depth and short verdict in winter", () => {
    expect(parkReadout({ shortName: "Marble Mountain", now: 1.5, verdict: VERDICT.BARE })).toEqual({
      name: "Marble Mountain",
      big: "2",
      unit: "in",
      note: "Not enough",
      isLoud: false,
    });
  });

  it("adds up the middle forecast's snow for the next 3 days from today", () => {
    const day = (date: string, mid: number | null): ParkModelDay => ({
      date,
      snow: mid === null ? null : { mid, lo: 0, hi: mid, n: 4 },
      models: {},
    });
    const days = [
      day("2026-12-03", 9),
      day("2026-12-04", 1.5),
      day("2026-12-05", null),
      day("2026-12-06", 4),
      day("2026-12-07", 9),
    ];
    expect(snowComingReadout(days, "2026-12-04")).toEqual({
      name: "Snow coming",
      big: "6",
      unit: "in",
      note: "Next 3 days",
      isLoud: false,
    });
  });

  it("sizes both readouts large only when both are short", () => {
    expect(isHugeReadout([parkReadout({ shortName: "A", now: 12, verdict: VERDICT.FAIR })])).toBe(
      true,
    );
    const closed = { name: "Climbers Bivouac", big: "Closed", unit: null, note: "", isLoud: true };
    expect(isHugeReadout([closed])).toBe(false);
  });
});
