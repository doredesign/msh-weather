import { describe, expect, it } from "vitest";

import type { Reading, StationPartReadings, StationPartTimes } from "./stationReadings";
import {
  dayOf,
  dayStart,
  readingNear,
  readingsAsOf,
  stationSeries,
  withoutSpikes,
} from "./stationReadings";

const HOUR = 3_600_000;
// Midnight Pacific Standard Time on Dec 18, the first hour of the readings.
const TIMES: StationPartTimes = {
  daily_from: "2026-12-14",
  hourly_from_utc: "2026-12-18T08:00:00+00:00",
};
const FIRST_HOUR = Date.parse(TIMES.hourly_from_utc);

function hours(count: number, value: (hour: number) => Reading): Reading[] {
  return Array.from({ length: count }, (_, hour) => value(hour));
}

function station(readings: Partial<StationPartReadings["daily"] & StationPartReadings["hourly"]>) {
  const none = (count: number): Reading[] => hours(count, () => null);
  const built: StationPartReadings = {
    name: "June Lake",
    elev: 3440,
    triplet: "553:WA:SNTL",
    daily: {
      depth: readings.depth ?? none(5),
      water: readings.water ?? none(5),
      precip_total: readings.precip_total ?? none(5),
      high: readings.high ?? none(5),
      low: readings.low ?? none(5),
    },
    hourly: { depth: none(48), water: none(48), precip_total: none(48), temp: none(48) },
  };
  return built;
}

describe("a reading's day", () => {
  it("starts at midnight Pacific Standard Time", () => {
    expect(new Date(dayStart("2026-12-18")).toISOString()).toBe("2026-12-18T08:00:00.000Z");
    expect(dayOf(dayStart("2026-12-18") + 23 * HOUR)).toBe("2026-12-18");
    expect(dayOf(dayStart("2026-12-18") - HOUR)).toBe("2026-12-17");
  });
});

describe("stationSeries", () => {
  it("puts a daily depth at the end of its day, where the next day's first hour sits", () => {
    const june = station({ depth: [10, 12, null, 16, null] });
    const series = stationSeries(june, TIMES, FIRST_HOUR + 47 * HOUR);
    // Dec 14's value is the reading at 00:00 on Dec 15.
    expect(series.depth[0]).toEqual([dayStart("2026-12-15"), 10]);
    expect(series.depth.map((point) => point[1])).toEqual([10, 12, 16]);
  });

  it("takes hourly readings over daily ones once the hourly ones start", () => {
    const june = station({ depth: [10, 12, 14, 16, 99] });
    june.hourly.depth = hours(48, (hour) => (hour === 0 ? 17 : hour === 30 ? 20 : null));
    const series = stationSeries(june, TIMES, FIRST_HOUR + 47 * HOUR);
    // Dec 17's daily value sits at the first hourly hour and Dec 18's after it: both give way.
    expect(series.depth.map((point) => point[1])).toEqual([10, 12, 14, 17, 20]);
  });

  it("reads the depth now from the newest reading, and how far it moved in 24 hours", () => {
    const june = station({});
    june.hourly.depth = hours(48, (hour) => (hour === 20 ? 18 : hour === 46 ? 24 : null));
    const { now } = stationSeries(june, TIMES, FIRST_HOUR + 47 * HOUR);
    expect(now.depth).toBe(24);
    expect(now.depthAt).toBe(FIRST_HOUR + 46 * HOUR);
    expect(now.isDepthOld).toBe(false);
    // Hour 20 is 2 hours off 24 hours before hour 46: near enough.
    expect(now.change24).toBe(6);
  });

  it("shows no change when no reading is near 24 hours earlier", () => {
    const june = station({});
    june.hourly.depth = hours(48, (hour) => (hour === 5 ? 13 : hour === 46 ? 24 : null));
    expect(stationSeries(june, TIMES, FIRST_HOUR + 47 * HOUR).now.change24).toBeNull();
  });

  it("calls a depth old once it is 12 hours behind the newest reading, with no change", () => {
    const lakes = station({});
    lakes.hourly.depth = hours(48, (hour) => (hour === 0 ? 32 : hour === 3 ? 7 : null));
    const { now } = stationSeries(lakes, TIMES, FIRST_HOUR + 47 * HOUR);
    expect(now.depth).toBe(7);
    expect(now.isDepthOld).toBe(true);
    expect(now.change24).toBeNull();
    expect(now.change7d).toBeNull();
  });

  it("has no depth when the station sent none", () => {
    const { now } = stationSeries(station({}), TIMES, FIRST_HOUR + 47 * HOUR);
    expect(now.depth).toBeNull();
    expect(now.depthAt).toBeNull();
    expect(now.isDepthOld).toBe(false);
  });

  it("reads the temperature now and the low and high of the last 24 hours", () => {
    const june = station({});
    june.hourly.temp = hours(48, (hour) => (hour < 24 ? 50 : 28 + (hour % 6)));
    const { now } = stationSeries(june, TIMES, FIRST_HOUR + 47 * HOUR);
    expect(now.temp).toBe(33);
    expect(now.low24).toBe(28);
    expect(now.high24).toBe(33);
  });

  it("gives each day's precipitation as the total at its end less the total at its start", () => {
    // Totals at the ends of Dec 14, 15, 16, 17 and 18.
    const june = station({ precip_total: [38.1, 38.9, 40.7, 40.5, null] });
    const hourly: Record<number, number> = { 0: 40.5, 24: 40.9, 40: 41.3 };
    june.hourly.precip_total = hours(48, (hour) => hourly[hour] ?? null);
    const { precip } = stationSeries(june, TIMES, FIRST_HOUR + 47 * HOUR);
    const amounts = Object.fromEntries(
      precip.map((day) => [day.date, Math.round(day.inches * 10) / 10]),
    );
    // Dec 14 has no total at its start; Dec 17's total fell, which is the gauge;
    // Dec 19 is still going, so it runs to the newest total.
    expect(amounts).toEqual({
      "2026-12-15": 0.8,
      "2026-12-16": 1.8,
      "2026-12-18": 0.4,
      "2026-12-19": 0.4,
    });
  });

  it("reads precipitation over 24 hours from the running total, and none when the total fell", () => {
    const june = station({});
    june.hourly.precip_total = hours(48, (hour) => 40 + hour * 0.05);
    expect(stationSeries(june, TIMES, FIRST_HOUR + 47 * HOUR).now.precip24).toBeCloseTo(1.2);
    june.hourly.precip_total = hours(48, (hour) => 40 - hour * 0.05);
    expect(stationSeries(june, TIMES, FIRST_HOUR + 47 * HOUR).now.precip24).toBeNull();
  });

  it("keeps only the days that have both a low and a high", () => {
    const june = station({ low: [30, null, 28, 31, null], high: [36, 35, null, 34, null] });
    expect(stationSeries(june, TIMES, FIRST_HOUR).highLow).toEqual([
      { date: "2026-12-14", low: 30, high: 36 },
      { date: "2026-12-17", low: 31, high: 34 },
    ]);
  });

  it("fails loudly on a first hour that is not a moment", () => {
    expect(() => stationSeries(station({}), { ...TIMES, hourly_from_utc: "soon" }, 0)).toThrow(
      /June Lake's hourly readings: "soon" is not a moment/,
    );
  });
});

describe("withoutSpikes", () => {
  it("drops Surprise Lakes' 84 between 32 and 7, and keeps the 7", () => {
    expect(
      withoutSpikes([
        [0, 25],
        [1, 32],
        [2, 84],
        [3, 7],
        [4, 7],
      ]).map((point) => point[1]),
    ).toEqual([25, 32, 7, 7]);
  });

  it("drops a dip far below both neighbors", () => {
    expect(
      withoutSpikes([
        [0, 30],
        [1, 2],
        [2, 31],
      ]).map((point) => point[1]),
    ).toEqual([30, 31]);
  });

  it("keeps a storm's rise, which stays", () => {
    const storm: [number, number][] = [
      [0, 10],
      [1, 30],
      [2, 31],
    ];
    expect(withoutSpikes(storm)).toEqual(storm);
  });
});

describe("readingNear", () => {
  it("takes the nearest reading within reach, or none", () => {
    const points: [number, number][] = [
      [0, 10],
      [5 * HOUR, 12],
    ];
    expect(readingNear(points, 4 * HOUR, 2)).toBe(12);
    expect(readingNear(points, 2.5 * HOUR, 2)).toBeNull();
  });
});

describe("readingsAsOf", () => {
  it("is the last hour the readings cover", () => {
    expect(readingsAsOf(TIMES, [station({})])).toBe(FIRST_HOUR + 47 * HOUR);
  });
});
