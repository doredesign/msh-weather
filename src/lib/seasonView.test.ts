import { describe, expect, it } from "vitest";

import type { BivouacStatus } from "./bivouac";
import type { NextDay } from "./mountain";
import {
  climbingReadouts,
  hashForMode,
  isHugeReadout,
  MODE,
  readHash,
  SECTION,
  SECTION_ORDER,
  winterReadouts,
} from "./seasonView";
import { PARK } from "./settings";
import { VERDICT } from "./verdict";

const SUMMIT: NextDay = {
  low: 16,
  high: 28,
  wind: 30,
  snow: 2,
  snowLow: 1,
  snowHigh: 3,
  rain: 0,
  freezing: 5730,
};
const CLOSED_NEWS: BivouacStatus = {
  isOpen: false,
  url: "https://example.test",
  line: "Closed",
  since: "December 1",
  isNews: true,
  checked: "Dec 2",
};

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
  it("opens climbing season from #climbing and Lone Butte from the old #lone-butte", () => {
    expect(readHash("#climbing")).toEqual({ mode: MODE.CLIMBING, park: PARK.MARBLE });
    expect(readHash("#lone-butte")).toEqual({ mode: MODE.WINTER, park: PARK.LONE_BUTTE });
    expect(readHash("")).toEqual({ mode: MODE.WINTER, park: PARK.MARBLE });
    expect(hashForMode(MODE.CLIMBING)).toBe("#climbing");
    expect(hashForMode(MODE.WINTER)).toBe("");
  });
});

describe("header readouts", () => {
  it("shows each sno-park's depth and short verdict in winter", () => {
    const readouts = winterReadouts([
      { shortName: "Marble Mountain", now: 1.5, verdict: VERDICT.BARE },
    ]);
    expect(readouts).toEqual([
      { name: "Marble Mountain", big: "2", unit: "in", note: "Not enough", isLoud: false },
    ]);
  });

  it("leads climbing season with the Bivouac while it is news", () => {
    const [first, second] = climbingReadouts(SUMMIT, CLOSED_NEWS);
    expect(first).toMatchObject({
      name: "Climbers Bivouac",
      big: "Closed",
      note: "Since December 1",
      isLoud: true,
    });
    expect(second).toMatchObject({ name: "Summit wind", big: "30" });
  });

  it("shows the summit wind and freezing level once the Bivouac is old news", () => {
    const readouts = climbingReadouts(SUMMIT, { ...CLOSED_NEWS, isNews: false });
    expect(readouts.map((readout) => readout.name)).toEqual(["Summit wind", "Freezing level"]);
    expect(readouts[1]).toMatchObject({
      big: "5,700",
      unit: "ft",
      note: "2 in new snow up top",
    });
  });

  it("sizes both readouts large only when both are short", () => {
    expect(
      isHugeReadout(winterReadouts([{ shortName: "A", now: 12, verdict: VERDICT.FAIR }])),
    ).toBe(true);
    expect(isHugeReadout(climbingReadouts(SUMMIT, CLOSED_NEWS))).toBe(false);
  });
});
