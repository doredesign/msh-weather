import { describe, expect, it } from "vitest";

import { calibrationChart, calibrationTip, calibrationTop } from "./calibrationChart";
import { HIT_INDEX, READOUT_ROLE } from "./chartTip";
import { canDrawMeteogram, meteogram } from "./meteogram";
import { forecastDays, meteogramLayout, nearestStep, xAt } from "./meteogramLayout";
import { temperatureRange, windTop } from "./meteogramPanels";
import { PERIOD_INDEX, PERIOD_ROLE } from "./meteogramSnow";
import { pastChart, pastRows, pastTip } from "./pastChart";
import { REPORT_SOURCE } from "./reportSettings";
import { REPORTED_ROLE, seasonChart } from "./seasonChart";
import {
  AXIS_WIDTH,
  dateAt,
  scrollsBack,
  seasonFrame,
  seasonLines,
  seasonStep,
  xOf,
} from "./seasonLayout";
import { DEPTH_RANGE, LEVEL, MIN_DAY_WIDTH_PX, PICK, RECENT_WINDOW_DAYS } from "./settings";
import { MARK_PICK, MARK_ROLE, profileChart, profileMarks, ridgeLine, SKYLINE } from "./skyline";
import { bandPath, DATA_ROLE, flatten, linePath } from "./svgNode";
import { mountainLevel, park } from "./testing/fixtures";

const texts = (node: Parameters<typeof flatten>[0]): string[] =>
  flatten(node).flatMap((child) => (child.text === undefined ? [] : [child.text]));

describe("svg paths", () => {
  it("draws lines and closed bands with rounded coordinates", () => {
    expect(
      linePath([
        [0, 1.234],
        [2, 3],
      ]),
    ).toBe("M0,1.23L2,3");
    expect(
      bandPath(
        [
          [0, 1],
          [1, 1],
        ],
        [
          [0, 2],
          [1, 2],
        ],
      ),
    ).toBe("M0,1L1,1L1,2L0,2Z");
  });
});

describe("seasonChart", () => {
  const input = {
    name: "Marble Mountain Sno-Park",
    series: park().series,
    projection: park().projection,
    projectionRange: park().projection_range,
    climo: {
      seasons: {
        "2008-09": [
          [30, 10],
          [31, 12],
        ] as [number, number][],
      },
    },
    hasThinLine: true,
    reported: [],
  };

  // The old page's rule: the projection starts from today's estimate, not the
  // pipeline's same-day projection, so the line never drops on today.
  it("starts the projection and its range at today's estimate", () => {
    const lines = seasonLines(input);
    expect(lines.projected).toEqual([
      ["2026-12-02", 1.5],
      ["2026-12-03", 0],
    ]);
    expect(lines.range[0]).toEqual(["2026-12-02", 1.5, 1.5]);
    expect(lines.climo.map((point) => point.date)).toEqual([
      "2026-11-30",
      "2026-12-01",
      "2026-12-02",
      "2026-12-03",
    ]);
  });

  it("labels today, the 4 in line and the top of the scale", () => {
    const chart = seasonChart(input, 800, DEPTH_RANGE.SEASON);
    const labels = texts(chart.plot);
    expect(labels).toContain("Today");
    expect(labels).toContain("4 in");
    expect(labels).toContain("Dec 1");
    expect(texts(chart.axis)).toContain("12 in");
  });

  it("leaves the 4 in line off a station's chart", () => {
    const chart = seasonChart({ ...input, hasThinLine: false }, 800, DEPTH_RANGE.SEASON);
    expect(texts(chart.plot)).not.toContain("4 in");
  });

  it("draws the readout's line, dot and listening area, hidden until used", () => {
    const nodes = flatten(seasonChart(input, 800, DEPTH_RANGE.RECENT).plot);
    const roles = nodes.map((node) => node.attrs[DATA_ROLE]);
    expect(roles).toEqual(
      expect.arrayContaining([READOUT_ROLE.CROSS, READOUT_ROLE.DOT, READOUT_ROLE.AREA]),
    );
  });
});

// Plan 09: a depth reported at the sno-park is a ring on the chart, so a gap
// between the line and today's number has a visible reason.
describe("reported depths on the season chart", () => {
  const input = {
    name: "Marble Mountain Sno-Park",
    series: park().series,
    projection: park().projection,
    projectionRange: park().projection_range,
    climo: undefined,
    hasThinLine: true,
    reported: [
      { source: REPORT_SOURCE.FOREST_SERVICE, date: "2026-11-01", depth_in: 3 },
      { source: REPORT_SOURCE.FOREST_SERVICE, date: "2026-12-01", depth_in: 20 },
      { source: REPORT_SOURCE.MSHI, date: "2026-12-05", depth_in: 6 },
    ],
  };

  it("keeps only the reports within the line's days", () => {
    expect(seasonLines(input).reported.map((report) => report.date)).toEqual(["2026-12-01"]);
  });

  it("draws each as a ring at its date and depth, and raises the scale to fit it", () => {
    const chart = seasonChart(input, 800, DEPTH_RANGE.SEASON);
    const rings = flatten(chart.plot).filter((node) => node.attrs[DATA_ROLE] === REPORTED_ROLE);
    expect(rings).toHaveLength(1);
    expect(rings[0]?.attrs["cx"]).toBe(xOf(chart.frame, "2026-12-01"));
    expect(chart.frame.top).toBe(24);
  });

  it("draws none when there are none", () => {
    const chart = seasonChart({ ...input, reported: [] }, 800, DEPTH_RANGE.SEASON);
    const roles = flatten(chart.plot).map((node) => node.attrs[DATA_ROLE]);
    expect(roles).not.toContain(REPORTED_ROLE);
  });
});

// The old page's two views: the last 6 weeks scroll back through the season,
// the whole season fits the width.
describe("season chart views", () => {
  // October 1 to today, December 2, then the projection to December 8.
  const days = 68;
  const longSeason = {
    name: "Marble Mountain Sno-Park",
    series: Array.from({ length: days - 5 }, (_, day): [string, number] => [
      new Date(Date.UTC(2026, 9, 1 + day)).toISOString().slice(0, 10),
      day / 10,
    ]),
    projection: [["2026-12-08", 3]] as [string, number][],
    projectionRange: [] as [string, number, number][],
    climo: undefined,
    hasThinLine: true,
    reported: [],
  };
  const lines = seasonLines(longSeason);

  it("fits the whole season in the width, with no scrolling", () => {
    const frame = seasonFrame(lines, 800, DEPTH_RANGE.SEASON);
    expect(frame.days).toBe(days);
    expect(frame.plotWidth).toBe(800 - AXIS_WIDTH);
    expect(scrollsBack(frame)).toBe(false);
  });

  it("shows the last 6 weeks in the width and scrolls back for the rest", () => {
    const frame = seasonFrame(lines, 800, DEPTH_RANGE.RECENT);
    expect(scrollsBack(frame)).toBe(true);
    const visibleDays = (frame.visibleWidth - 20) / frame.dayWidth;
    expect(Math.round(visibleDays)).toBe(RECENT_WINDOW_DAYS);
  });

  it("never draws a day narrower than the minimum", () => {
    expect(seasonFrame(lines, 120, DEPTH_RANGE.RECENT).dayWidth).toBe(MIN_DAY_WIDTH_PX);
  });

  it("finds the day under the pointer, within the season", () => {
    const frame = seasonFrame(lines, 800, DEPTH_RANGE.RECENT);
    expect(dateAt(frame, xOf(frame, "2026-11-15") + 1)).toBe("2026-11-15");
    expect(dateAt(frame, -50)).toBe("2026-10-01");
    expect(dateAt(frame, frame.plotWidth + 50)).toBe("2026-12-08");
  });

  it("steps the depth scale by 3, 6 or 12 in", () => {
    expect(seasonStep(12)).toBe(3);
    expect(seasonStep(20)).toBe(6);
    expect(seasonStep(48)).toBe(12);
  });
});

describe("pastChart", () => {
  it("adds this season's estimate as the last row, labeled Now", () => {
    const rows = pastRows([{ season: "2008-09", inches: 30 }], 1.5);
    expect(rows.at(-1)).toEqual({ label: "Now", inches: 1.5, isNow: true });
    const labels = texts(pastChart(rows, 500, "Dec 2"));
    expect(labels).toEqual(expect.arrayContaining(["2008-09", "30 in", "Now", "2 in"]));
  });

  it("gives every row a readout", () => {
    const rows = pastRows([{ season: "2008-09", inches: 30 }], 1.5);
    const hits = flatten(pastChart(rows, 500, "Dec 2")).filter(
      (node) => node.attrs[DATA_ROLE] === READOUT_ROLE.HIT,
    );
    expect(hits.map((node) => node.attrs[HIT_INDEX])).toEqual([0, 1]);
    expect(pastTip({ label: "2008-09", inches: 30, isNow: false })).toMatchObject({
      title: "2008-09 season",
      rows: [{ label: "Estimated depth", value: "30 in" }],
    });
    expect(pastTip({ label: "Now", inches: 1.5, isNow: true }).title).toBe("This season, now");
  });
});

describe("calibrationChart", () => {
  const points = [
    { date: "2013-12-25", reported: 0, est: 1 },
    { date: "2014-01-01", reported: 30, est: 26.6 },
  ];

  it("scales both axes to the next 24 in above the deepest value", () => {
    expect(calibrationTop(points)).toBe(48);
    expect(calibrationTop([{ date: "2014-01-01", reported: 110, est: 90 }])).toBe(120);
  });

  it("draws one dot per report, each with a readout, and labels both axes", () => {
    const tree = calibrationChart(points, 400, "Marble Mountain Sno-Park");
    const hits = flatten(tree).filter((node) => node.attrs[DATA_ROLE] === READOUT_ROLE.HIT);
    expect(hits.map((node) => node.attrs[HIT_INDEX])).toEqual([0, 1]);
    expect(texts(tree)).toEqual(
      expect.arrayContaining(["Reported at the sno-park, in", "Estimated, in", "48"]),
    );
  });

  it("reads out the report's date, the reported depth and the estimate", () => {
    expect(calibrationTip({ date: "2014-01-01", reported: 30, est: 26.6 })).toEqual({
      title: "Jan 1, 2014",
      notes: [],
      rows: [
        { label: "Reported", value: "30 in" },
        { label: "Estimated", value: "27 in" },
      ],
      table: null,
    });
  });
});

describe("meteogram", () => {
  const level = mountainLevel(LEVEL.SUMMIT);

  it("is narrower and shorter below 520 px, and never under 320 px", () => {
    expect(meteogramLayout(level.series, 400)).toMatchObject({
      isNarrow: true,
      width: 400,
      left: 30,
    });
    expect(meteogramLayout(level.series, 900)).toMatchObject({ isNarrow: false, height: 492 });
    expect(meteogramLayout(level.series, 100).width).toBe(320);
  });

  it("finds the forecast step nearest the pointer", () => {
    const layout = meteogramLayout(level.series, 900);
    expect(nearestStep(layout, xAt(layout, Date.parse("2026-12-03T03:20:00Z")))).toBe(2);
    expect(forecastDays(layout)).toBe(0);
  });

  it("keeps the temperature scale at least 15° tall and the wind scale at least 20 mph", () => {
    expect(temperatureRange(level.series.t)).toEqual({ low: 10, high: 25, step: 5 });
    expect(windTop(level.series.wind)).toBe(40);
    expect(windTop({ mid: [null], lo: [null], hi: [null] })).toBe(20);
  });

  it("draws one tappable bar area per day or night, and the hover crosshair", () => {
    const { tree } = meteogram(level, 900, 1);
    const nodes = flatten(tree);
    const hits = nodes.filter((node) => node.attrs[DATA_ROLE] === PERIOD_ROLE);
    expect(hits.map((node) => node.attrs[PERIOD_INDEX])).toEqual([0, 1]);
    expect(nodes.some((node) => node.attrs[DATA_ROLE] === "hover-cross")).toBe(true);
    expect(texts(tree)).toEqual(
      expect.arrayContaining(["Temperature, °F", "Freezing level, ft", "2", "1"]),
    );
  });

  it("needs two forecast times to draw", () => {
    expect(canDrawMeteogram(level)).toBe(true);
    const single = mountainLevel(LEVEL.SUMMIT);
    single.series.times = single.series.times.slice(0, 1);
    expect(canDrawMeteogram(single)).toBe(false);
  });
});

describe("skyline picker", () => {
  it("strips the skyline's closing edges for its outline", () => {
    expect(ridgeLine("M0,156 L0.5,109.8 1.8,109.5 L1000,156 Z")).toBe("M0.5,109.8 1.8,109.5");
    expect(SKYLINE.viewBox).toBe("0 0 1000 156");
  });

  it("marks the base the season uses, at its official elevation, and presses the picked level", () => {
    const marks = profileMarks(LEVEL.BIVOUAC, "Base");
    expect(marks.map((mark) => [mark.pick, mark.feet])).toEqual([
      [PICK.SUMMIT, 8363],
      [PICK.MID, 6000],
      [PICK.BASE, 3700],
    ]);
    const nodes = flatten(profileChart(600, marks, PICK.MID));
    const buttons = nodes.filter((node) => node.attrs[DATA_ROLE] === MARK_ROLE);
    expect(buttons.map((node) => [node.attrs[MARK_PICK], node.attrs["aria-pressed"]])).toEqual([
      [PICK.SUMMIT, "false"],
      [PICK.MID, "true"],
      [PICK.BASE, "false"],
    ]);
    expect(texts(profileChart(400, marks, PICK.MID))).toContain("Base 3,700 ft");
  });
});
