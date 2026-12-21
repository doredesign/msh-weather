// The stations map, profile and history drawings (plan 14), checked as data.

import { describe, expect, it } from "vitest";

import { CHART_COLOR } from "./chartColors";
import { PARK, STATION } from "./settings";
import { stationHistory } from "./stationHistory";
import { historyFrame, momentAt, xOfMoment } from "./stationHistoryFrame";
import { stationHistoryTip, TIP_ROW } from "./stationHistoryTip";
import { mapHeight, stationMap } from "./stationMap";
import type { MarksInput, StationMark } from "./stationMarks";
import { STATION_KEY_ATTRIBUTE } from "./stationMarks";
import { profileFrame, stakeSpot, stationProfile } from "./stationProfile";
import type { StationSeries } from "./stationReadings";
import { dayStart } from "./stationReadings";
import { MAP_PINS_FROM_PX, STATION_RANGE } from "./stationSettings";
import { GROUND, placeOf } from "./stationsGround";
import type { SvgNode } from "./svgNode";
import { flatten } from "./svgNode";

const HOUR = 3_600_000;
const DAY = 24 * HOUR;

function mark(key: string, elevFt: number, depth: number | null, isDepthOld = false): StationMark {
  return { key, place: placeOf(key), elevFt, depth, isDepthOld, label: `Station ${key}` };
}

function marks(width: number, selected: string = STATION.SWIFT_CREEK): MarksInput {
  return {
    width,
    selected,
    stations: [
      mark(STATION.SWIFT_CREEK, 4440, 37),
      mark(STATION.JUNE_LAKE, 3440, 24),
      mark(STATION.SURPRISE_LAKES, 4280, 7, true),
      mark(STATION.PEPPER_CREEK, 2140, null),
    ],
    parks: [{ key: PARK.MARBLE, place: placeOf(PARK.MARBLE), elevFt: 2700, estimate: 8.8 }],
  };
}

const texts = (node: SvgNode): string[] => flatten(node).flatMap((each) => each.text ?? []);
const picks = (node: SvgNode): SvgNode[] =>
  flatten(node).filter((each) => each.attrs[STATION_KEY_ATTRIBUTE] !== undefined);
const pick = (node: SvgNode, key: string): SvgNode => {
  const found = picks(node).find((each) => each.attrs[STATION_KEY_ATTRIBUTE] === key);
  if (found === undefined) throw new Error(`No mark for ${key}`);
  return found;
};

describe("the ground", () => {
  it("fails loudly for a place it does not hold", () => {
    expect(() => placeOf("nowhere")).toThrow(
      /has no place for it. Run scripts\/stations-ground.py/,
    );
  });
});

describe("stationProfile", () => {
  it("stands each stake at its station's place across and its own elevation", () => {
    const input = marks(400);
    const frame = profileFrame(input);
    const swift = stakeSpot(frame, mark(STATION.SWIFT_CREEK, 4440, 37));
    const june = stakeSpot(frame, mark(STATION.JUNE_LAKE, 3440, 24));
    expect(swift.x).toBeCloseTo(placeOf(STATION.SWIFT_CREEK).fx * 400);
    // Higher ground is higher on the drawing.
    expect(swift.foot).toBeLessThan(june.foot);
  });

  it("says how far heights are stretched, more on a narrow drawing", () => {
    const narrow = stationProfile(marks(350)).stretch;
    const wide = stationProfile(marks(700)).stretch;
    expect(narrow).toBeCloseTo(wide * 2);
    expect(narrow).toBeGreaterThan(5);
  });

  it("draws one button per station, the selected one last and marked", () => {
    const { node } = stationProfile(marks(400, STATION.JUNE_LAKE));
    const drawn = picks(node);
    expect(drawn).toHaveLength(4);
    expect(drawn.at(-1)?.attrs[STATION_KEY_ATTRIBUTE]).toBe(STATION.JUNE_LAKE);
    expect(drawn.at(-1)?.attrs["aria-pressed"]).toBe("true");
    expect(drawn[0]?.attrs["aria-pressed"]).toBe("false");
    expect(drawn[0]?.attrs["aria-label"]).toBe(
      `Station ${String(drawn[0]?.attrs[STATION_KEY_ATTRIBUTE])}`,
    );
  });

  it("writes each depth and the sno-park's estimate, and no number for no depth", () => {
    const { node } = stationProfile(marks(400));
    expect(texts(node)).toEqual(expect.arrayContaining(["37", "24", "7", "9"]));
    expect(texts(pick(node, STATION.PEPPER_CREEK))).toEqual([]);
  });

  it("draws an old depth dotted and quiet", () => {
    const old = flatten(pick(stationProfile(marks(400)).node, STATION.SURPRISE_LAKES));
    expect(old.some((each) => each.attrs["stroke-dasharray"] === "1 8")).toBe(true);
    expect(old.find((each) => each.text === "7")?.attrs["fill"]).toBe(CHART_COLOR.MUTE);
  });
});

describe("stationMap", () => {
  it("keeps the ground's proportions", () => {
    expect(mapHeight(GROUND.widthKm * 10)).toBeCloseTo(GROUND.heightKm * 10);
  });

  it("puts each station straight above its stake in the profile", () => {
    const input = marks(400);
    const disc = flatten(pick(stationMap(input), STATION.SWIFT_CREEK)).find(
      (each) => each.tag === "circle" && each.attrs["fill"] !== "transparent",
    );
    expect(disc?.attrs["cx"]).toBeCloseTo(
      stakeSpot(profileFrame(input), mark(STATION.SWIFT_CREEK, 4440, 37)).x,
    );
  });

  it("draws dots with the depth beside them when narrow, pins with it inside when wide", () => {
    const narrow = flatten(pick(stationMap(marks(MAP_PINS_FROM_PX - 1)), STATION.JUNE_LAKE));
    const wide = flatten(pick(stationMap(marks(MAP_PINS_FROM_PX)), STATION.JUNE_LAKE));
    const numberOf = (nodes: SvgNode[]): SvgNode | undefined =>
      nodes.find((each) => each.text === "24");
    expect(numberOf(narrow)?.attrs["text-anchor"]).toBe("start");
    expect(numberOf(wide)?.attrs["text-anchor"]).toBe("middle");
    expect(texts(stationMap(marks(MAP_PINS_FROM_PX)))).toContain("Summit");
    expect(texts(stationMap(marks(MAP_PINS_FROM_PX - 1)))).not.toContain("Summit");
  });

  it("writes the sno-park's estimate in italics, as an estimate", () => {
    const estimate = flatten(stationMap(marks(400))).find((each) => each.text === "9");
    expect(estimate?.attrs["font-style"]).toBe("italic");
  });
});

const AS_OF = dayStart("2026-12-20") + 8 * HOUR;
const SERIES: StationSeries = {
  depth: [
    [AS_OF - 10 * DAY, 12],
    [AS_OF - 30 * HOUR, 20],
    // A gap of more than 6 hours, then readings an hour apart.
    [AS_OF - 2 * HOUR, 24],
    [AS_OF - HOUR, 25],
    [AS_OF, 26],
  ],
  temp: [
    [AS_OF - HOUR, 31],
    [AS_OF, 32],
  ],
  highLow: [
    { date: "2026-12-18", low: 29, high: 35 },
    { date: "2026-12-19", low: 30, high: 34 },
  ],
  precip: [{ date: "2026-12-19", inches: 1.25 }],
  now: {
    depth: 26,
    depthAt: AS_OF,
    isDepthOld: false,
    change24: null,
    change7d: null,
    temp: 32,
    low24: 31,
    high24: 32,
    water: 5,
    precip24: 1,
    precip7d: 3,
  },
};
const history = (range: (typeof STATION_RANGE)[keyof typeof STATION_RANGE]) =>
  stationHistory({ series: SERIES, firstDay: "2026-10-01", asOf: AS_OF, range, width: 360 });

describe("stationHistory", () => {
  it("spans 7 days back from now, 6 weeks of days, or the season from its first day", () => {
    const input = { series: SERIES, firstDay: "2026-10-01", asOf: AS_OF, width: 360 };
    const endOfToday = dayStart("2026-12-21");
    expect(historyFrame({ ...input, range: STATION_RANGE.WEEK })).toMatchObject({
      from: AS_OF - 7 * DAY,
      to: endOfToday,
    });
    expect(historyFrame({ ...input, range: STATION_RANGE.WEEKS }).from).toBe(endOfToday - 42 * DAY);
    expect(historyFrame({ ...input, range: STATION_RANGE.SEASON }).from).toBe(
      dayStart("2026-10-01"),
    );
  });

  it("reads the moment under a spot, never past the newest reading", () => {
    const { frame } = history(STATION_RANGE.WEEK);
    expect(momentAt(frame, xOfMoment(frame, AS_OF - 5 * HOUR))).toBe(AS_OF - 5 * HOUR);
    expect(momentAt(frame, 9999)).toBe(AS_OF);
    expect(momentAt(frame, -50)).toBe(frame.from);
  });

  it("draws the depth line dashed across a gap", () => {
    const dashed = flatten(history(STATION_RANGE.WEEK).depth).filter(
      (each) => each.attrs["stroke-dasharray"] === "2 4",
    );
    expect(dashed).toHaveLength(1);
  });

  it("marks freezing on the temperature strip, and each day's precipitation as a bar", () => {
    const drawn = history(STATION_RANGE.WEEKS);
    expect(texts(drawn.temp)).toContain("32°");
    expect(
      flatten(drawn.precip).filter((each) => each.attrs["fill"] === CHART_COLOR.RAIN),
    ).toHaveLength(1);
  });
});

describe("stationHistoryTip", () => {
  it("reads an hour in the 7 day view", () => {
    const tip = stationHistoryTip(SERIES, AS_OF - HOUR, STATION_RANGE.WEEK);
    expect(tip.title).toBe("Sun 7 AM");
    expect(tip.rows).toEqual([
      { label: TIP_ROW.DEPTH, value: "25 in" },
      { label: TIP_ROW.TEMP, value: "31°F" },
      { label: TIP_ROW.PRECIP, value: "no reading" },
    ]);
  });

  it("reads a day in the longer views: the depth at its end, its low and high, its precipitation", () => {
    const tip = stationHistoryTip(SERIES, dayStart("2026-12-19") + 5 * HOUR, STATION_RANGE.WEEKS);
    expect(tip.title).toBe("Sat, Dec 19");
    expect(tip.rows).toEqual([
      { label: TIP_ROW.DEPTH, value: "24 in" },
      { label: TIP_ROW.TEMP, value: "30° to 34°F" },
      { label: TIP_ROW.PRECIP, value: "1.3 in that day" },
    ]);
  });
});
