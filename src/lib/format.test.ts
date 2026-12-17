import { describe, expect, it } from "vitest";

import {
  addDays,
  compassPoint,
  daysBetween,
  formatDate,
  formatFeet,
  formatInches,
  formatMoment,
  formatSnow,
  listJoin,
  MOMENT_STYLE,
  shortParkName,
  snotelMoment,
} from "./format";

describe("formatInches", () => {
  it("reads a depth in whole inches, under an inch as <1, and nothing as a dash", () => {
    expect(formatInches(1.5)).toBe("2");
    expect(formatInches(0.4)).toBe("<1");
    expect(formatInches(0)).toBe("0");
    expect(formatInches(null)).toBe("–");
  });
});

describe("formatSnow", () => {
  it("shows a trace as 0, tenths under an inch, and whole inches above", () => {
    expect(formatSnow(0.04)).toBe("0");
    expect(formatSnow(0.2)).toBe("0.2");
    expect(formatSnow(2.6)).toBe("3");
    expect(formatSnow(undefined)).toBe("–");
  });
});

describe("formatFeet", () => {
  it("rounds an elevation to the nearest 100 ft", () => {
    expect(formatFeet(5730)).toBe("5,700 ft");
    expect(formatFeet(null)).toBe("–");
  });
});

describe("calendar dates", () => {
  it("counts and adds days across a month end, whatever the reader's time zone", () => {
    expect(addDays("2026-11-30", 2)).toBe("2026-12-02");
    expect(daysBetween("2026-10-01", "2026-12-02")).toBe(62);
    expect(formatDate("2026-12-02", { weekday: "short" })).toBe("Wed");
  });

  it("shows a moment in Pacific time", () => {
    expect(formatMoment("2026-12-02T22:56:58+00:00", MOMENT_STYLE.REFRESHED)).toBe(
      "Dec 2, 2:56 PM",
    );
  });

  it("fails loudly on a date that is not YYYY-MM-DD", () => {
    expect(() => formatDate("Dec 2", { weekday: "short" })).toThrow(/not YYYY-MM-DD/);
  });
});

describe("compassPoint", () => {
  it("names the nearest of 16 points, wrapping past north", () => {
    expect(compassPoint(225)).toBe("SW");
    expect(compassPoint(359)).toBe("N");
    expect(compassPoint(-90)).toBe("W");
    expect(compassPoint(null)).toBe("");
  });
});

describe("listJoin and shortParkName", () => {
  it("joins with commas and a final and, and drops the sno-park suffix", () => {
    expect(listJoin(["a", "b", "c"])).toBe("a, b and c");
    expect(listJoin(["a"])).toBe("a");
    expect(shortParkName("Lone Butte Sno-Park", " Sno-Park")).toBe("Lone Butte");
    expect(shortParkName("Lone Butte", " Sno-Park")).toBe("Lone Butte");
  });
});

describe("snotelMoment", () => {
  it("reads the pipeline's SNOTEL time so every browser can show it in Pacific time", () => {
    expect(formatMoment(snotelMoment("2026-12-16 12:00Z"), MOMENT_STYLE.WEEKDAY_TIME)).toBe(
      "Wed 4:00 AM",
    );
  });

  it("fails loudly on a time it cannot read", () => {
    expect(() => snotelMoment("noon")).toThrow('"noon"');
  });
});
