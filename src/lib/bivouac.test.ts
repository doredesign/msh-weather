import { describe, expect, it } from "vitest";

import { bivouacStatus, pageToday } from "./bivouac";
import { BIVOUAC_NEWS_DAYS } from "./settings";
import { bivouacAccess } from "./testing/fixtures";

describe("pageToday", () => {
  it("takes ?today=YYYY-MM-DD when given", () => {
    expect(pageToday("?today=2027-01-20", new Date("2026-12-03T12:00:00Z"))).toBe("2027-01-20");
  });

  it("ignores a malformed date and uses today in Pacific time", () => {
    // 03:00 UTC on Dec 4 is still Dec 3 in Pacific time.
    expect(pageToday("?today=Dec-20", new Date("2026-12-04T03:00:00Z"))).toBe("2026-12-03");
    expect(pageToday("", new Date("2026-12-04T03:00:00Z"))).toBe("2026-12-03");
  });
});

describe("bivouacStatus", () => {
  // The bug this holds: a closure announced in red for months after it happened.
  it("is news for 14 days after the Forest Service's date, then quiet", () => {
    const access = bivouacAccess();
    expect(bivouacStatus(access, "2026-12-01").isNews).toBe(true);
    expect(bivouacStatus(access, "2026-12-15").isNews).toBe(true);
    expect(BIVOUAC_NEWS_DAYS).toBe(14);
    expect(bivouacStatus(access, "2026-12-16").isNews).toBe(false);
    expect(bivouacStatus(access, "2026-11-30").isNews).toBe(false);
  });

  it("reads the date off the conditions line and keeps the rest as the line", () => {
    const status = bivouacStatus(bivouacAccess(), "2026-12-03");
    expect(status.since).toBe("December 1");
    expect(status.line).toBe("Forest Road 81-830 is closed and gated for the winter.");
    expect(status.isOpen).toBe(false);
    expect(status.checked).toBe("Dec 2");
  });

  it("is never news when the line carries no date", () => {
    const status = bivouacStatus(
      bivouacAccess({ conditions: "Open for the season.", open: true }),
      "2026-07-01",
    );
    expect(status.since).toBeNull();
    expect(status.isNews).toBe(false);
    expect(status.isOpen).toBe(true);
  });
});
