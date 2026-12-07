import { describe, expect, it } from "vitest";

import type { SiteData } from "./dataShapes";
import { frontDoorSnow } from "./frontDoor";
import { SNOW_KIND } from "./mountainConfigShape";
import { park, station } from "./testing/fixtures";
import { MARBLE, TIMBERLINE } from "./testing/mountains";

function data(): SiteData {
  return {
    generated_utc: "2026-12-07T20:00:00Z",
    stations: {
      "mt-hood-test-site": station({
        name: "Mt Hood Test Site",
        latest: { depth: 31, time_utc: "2026-12-07T19:00:00Z" },
      }),
    },
    parks: {
      marble: park({ now: 14, verdict: "fair" }),
      timberline: park({ name: "Timberline Sno-Park", now: null, verdict: "unknown", series: [] }),
    },
    notes: { checked_utc: "2026-12-07T20:00:00Z" },
  };
}

// ADR-0020: the front door gives each mountain's snow at the base with its kind.
describe("the front door's snow at each base", () => {
  it("gives a fitted base its depth and verdict", () => {
    expect(frontDoorSnow(MARBLE, data())).toEqual({ depth: "14", line: "Fair at Marble Mountain" });
  });

  it("gives the nearest station's depth as the station's, with where it is (ADR-0018)", () => {
    expect(frontDoorSnow(TIMBERLINE, data())).toEqual({
      depth: "31",
      line: "Mt Hood Test Site station, 0.7 mi away, 559 ft lower",
    });
  });

  it("gives a base with no station close enough no number", () => {
    const none = { ...TIMBERLINE, kind: SNOW_KIND.NONE, station: null, nearest: null };
    expect(frontDoorSnow(none, data())).toEqual({
      depth: null,
      line: "No snow station near Timberline",
    });
  });
});
