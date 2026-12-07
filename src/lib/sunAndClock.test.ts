import { describe, expect, it } from "vitest";

import { formatMoment, MOMENT_STYLE } from "./format";
import { pacificDate, pacificMoment, pacificOffsetHours, sunTimes } from "./sunAndClock";
import { ST_HELENS } from "./testing/mountains";

describe("Pacific time", () => {
  it("is 8 hours behind UTC in winter and 7 in summer", () => {
    expect(pacificOffsetHours(Date.parse("2026-12-02T20:00:00Z"))).toBe(-8);
    expect(pacificOffsetHours(Date.parse("2026-07-02T20:00:00Z"))).toBe(-7);
  });

  it("finds an hour on a Pacific calendar date, including past midnight", () => {
    expect(pacificMoment("2026-12-02", 12)).toBe(Date.parse("2026-12-02T20:00:00Z"));
    expect(pacificMoment("2026-12-02", 24)).toBe(Date.parse("2026-12-03T08:00:00Z"));
    expect(pacificDate(Date.parse("2026-12-03T03:00:00Z"))).toBe("2026-12-02");
  });
});

describe("sunTimes", () => {
  it("puts early-December sunrise and sunset on the mountain near 7:35 AM and 4:25 PM", () => {
    const [rise, set] = sunTimes(
      pacificMoment("2026-12-02", 12),
      ST_HELENS.summit.lat,
      ST_HELENS.summit.lon,
    );
    expect(formatMoment(rise, MOMENT_STYLE.CLOCK)).toMatch(/^7:3\d AM$/);
    expect(formatMoment(set, MOMENT_STYLE.CLOCK)).toMatch(/^4:2\d PM$/);
  });
});
