import { describe, expect, it } from "vitest";

import { canDrawMeteogram, meteogram } from "./meteogram";
import { forecastDays, meteogramLayout, nearestStep, xAt } from "./meteogramLayout";
import { temperatureRange, windTop } from "./meteogramPanels";
import { PERIOD_INDEX, PERIOD_ROLE } from "./meteogramSnow";
import { pastChart, pastRows } from "./pastChart";
import { seasonChart, seasonLines, seasonStep } from "./seasonChart";
import { LEVEL, PICK } from "./settings";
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
    const labels = texts(seasonChart(input, 800));
    expect(labels).toContain("Today");
    expect(labels).toContain("4 in");
    expect(labels).toContain("12 in");
    expect(labels).toContain("Dec 1");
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
