import { describe, expect, it } from "vitest";

import { DASH } from "./format";
import type { SatelliteSummary } from "./satelliteView";
import { shareImageText } from "./shareImage";
import { park } from "./testing/fixtures";
import { VERDICT } from "./verdict";

const SUMMARY: SatelliteSummary = {
  madeUtc: "2026-12-04T06:14+00:00",
  width: 1600,
  height: 302,
  daysBack: 30,
  passes: [{ date: "2026-11-20", share: 1 }],
  neverClearShare: 0,
  maps: [],
};
const GENERATED_UTC = "2026-12-02T22:56:58+00:00";

describe("the words on the share image", () => {
  it("give the sno-park's estimate and verdict as the header words them", () => {
    const text = shareImageText(park({ now: 31, verdict: VERDICT.GOOD }), GENERATED_UTC, SUMMARY);
    expect(text.place).toBe("Marble Mountain");
    expect(text.depth).toBe("31");
    expect(text.unit).toBe("in");
    expect(text.verdict).toBe("Good");
  });

  it("spell out a bare sno-park in full, since the image has room", () => {
    const text = shareImageText(park({ now: 1.5, verdict: VERDICT.BARE }), GENERATED_UTC, SUMMARY);
    expect(text.depth).toBe("2");
    expect(text.verdict).toBe("Not enough snow");
  });

  it("show a dash, never a zero, when there is no estimate", () => {
    const text = shareImageText(park({ now: null }), GENERATED_UTC, SUMMARY);
    expect(text.depth).toBe(DASH);
  });

  it("date the image by the refresh, in Pacific time", () => {
    expect(shareImageText(park(), GENERATED_UTC, SUMMARY).refreshed).toBe("Dec 2, 2:56 PM");
  });

  // The Copernicus legal notice asks for it on modified data (Q-0011).
  it("carry the Copernicus notice with the passes' year, and no terrain credit", () => {
    expect(shareImageText(park(), GENERATED_UTC, SUMMARY).credit).toBe(
      "Contains modified Copernicus Sentinel data 2026",
    );
  });
});
