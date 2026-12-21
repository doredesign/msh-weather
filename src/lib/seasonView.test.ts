import { describe, expect, it } from "vitest";

import type { ParkModelDay } from "./dataShapes";
import { estimateMark } from "./estimateBasis";
import {
  hashForMode,
  isHugeReadout,
  isLoneButteHash,
  MODE,
  parkReadout,
  readHash,
  SECTION,
  SECTION_ORDER,
  snowComingReadout,
  tabSplit,
} from "./seasonView";
import { estimateBasis, modelDay, park } from "./testing/fixtures";
import { VERDICT } from "./verdict";

describe("section order", () => {
  it("leads winter with the mountain then the sno-park forecast, snow depth and the stations above forecasters", () => {
    expect(SECTION_ORDER[MODE.WINTER]).toEqual([
      SECTION.MOUNTAIN,
      SECTION.SEVEN_DAY,
      SECTION.SNOW_DEPTH,
      SECTION.STATIONS,
      SECTION.FORECASTERS,
      SECTION.REPORTS,
      SECTION.MORE,
    ]);
  });

  it("keeps the phone's four tabs as they were, with the stations in the More sheet", () => {
    expect(tabSplit(MODE.WINTER)).toEqual({
      main: [SECTION.MOUNTAIN, SECTION.SEVEN_DAY, SECTION.SNOW_DEPTH, SECTION.FORECASTERS],
      more: [SECTION.STATIONS, SECTION.REPORTS, SECTION.MORE],
    });
    expect(tabSplit(MODE.CLIMBING)).toEqual({
      main: [SECTION.MOUNTAIN, SECTION.FORECASTERS, SECTION.REPORTS, SECTION.PARKS],
      more: [SECTION.STATIONS, SECTION.MORE],
    });
  });

  it("drops the sno-park forecast and depth in climbing season for a one-line sno-park section", () => {
    const climbing = SECTION_ORDER[MODE.CLIMBING];
    expect(climbing).not.toContain(SECTION.SEVEN_DAY);
    expect(climbing).not.toContain(SECTION.SNOW_DEPTH);
    expect(climbing).toContain(SECTION.PARKS);
    // The stations still measure the snow a climber meets, so they stay.
    expect(climbing).toContain(SECTION.STATIONS);
  });
});

describe("readHash and hashForMode", () => {
  it("opens climbing season from #climbing, and knows the old #lone-butte link", () => {
    expect(readHash("#climbing")).toBe(MODE.CLIMBING);
    expect(readHash("#lone-butte")).toBe(MODE.WINTER);
    expect(readHash("")).toBe(MODE.WINTER);
    expect(isLoneButteHash("#lone-butte")).toBe(true);
    expect(isLoneButteHash("#climbing")).toBe(false);
    expect(hashForMode(MODE.CLIMBING)).toBe("#climbing");
    expect(hashForMode(MODE.WINTER)).toBe("");
  });
});

describe("header readouts", () => {
  it("shows the sno-park's depth and short verdict in winter", () => {
    expect(
      parkReadout({ shortName: "Marble Mountain", now: 1.5, verdict: VERDICT.BARE, mark: null }),
    ).toEqual({
      name: "Marble Mountain",
      big: "2",
      unit: "in",
      note: "Not enough",
      isLoud: false,
      mark: null,
    });
  });

  it("carries the mark on how the estimate was worked out, when the data has one", () => {
    const mark = estimateMark(park({ now: 6.4, basis: estimateBasis() }));
    expect(mark).not.toBeNull();
    expect(
      parkReadout({ shortName: "Marble Mountain", now: 6.4, verdict: VERDICT.THIN, mark }).mark,
    ).toBe(mark);
  });

  it("adds up the middle forecast's snow for the next 3 days from today", () => {
    const day = (date: string, mid: number | null): ParkModelDay =>
      modelDay({ date, snow: mid === null ? null : { mid, lo: 0, hi: mid, n: 4 } });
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
      mark: null,
    });
  });

  it("sizes both readouts large only when both are short", () => {
    expect(
      isHugeReadout([parkReadout({ shortName: "A", now: 12, verdict: VERDICT.FAIR, mark: null })]),
    ).toBe(true);
    const closed = {
      name: "Climbers Bivouac",
      big: "Closed",
      unit: null,
      note: "",
      isLoud: true,
      mark: null,
    };
    expect(isHugeReadout([closed])).toBe(false);
  });
});
