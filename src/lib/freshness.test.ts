// Saying when (plan 11, stage F, layout 4): one line while every part is
// fresh; while one, two or every part is held back, the header line names
// them, the words under the mountain say which and why, and each section
// they feed carries its tag. The times are the mockups' (mockups/freshness/).

import { describe, expect, it } from "vitest";

import {
  freshLine,
  heldNote,
  partFreshness,
  problemLine,
  projectionFrom,
  sectionStamp,
} from "./freshness";
import { PAGE_PART, PART_PROBLEM } from "./pageParts";
import { SECTION, SECTIONS } from "./seasonView";

// Dec 17, 5:09 AM Pacific, the morning's refresh.
const MORNING = "2026-12-17T13:09:02+00:00";
// Dec 16, 3:08 PM and 5:07 AM Pacific: the forecast's and the notes' last.
const FORECAST_BEFORE = "2026-12-16T23:08:00+00:00";
const NOTES_BEFORE = "2026-12-16T13:07:00+00:00";
// Read at 9 AM Pacific the same morning.
const NOW = new Date("2026-12-17T17:00:00Z");

const fresh = partFreshness({
  [PAGE_PART.ESTIMATE]: MORNING,
  [PAGE_PART.FORECAST]: "2026-12-17T13:06:41+00:00",
  [PAGE_PART.NOTES]: "2026-12-17T12:53:24Z",
  [PAGE_PART.BIVOUAC]: "2026-12-17T13:06:41+00:00",
});
// As a refresh holds it: the forecast taken from the live site holds the
// Bivouac status, from the same forecast.json, with it.
const forecastHeld = partFreshness({
  [PAGE_PART.ESTIMATE]: MORNING,
  [PAGE_PART.FORECAST]: FORECAST_BEFORE,
  [PAGE_PART.NOTES]: "2026-12-17T12:53:24Z",
  [PAGE_PART.BIVOUAC]: FORECAST_BEFORE,
});
const twoHeld = partFreshness({
  [PAGE_PART.ESTIMATE]: MORNING,
  [PAGE_PART.FORECAST]: FORECAST_BEFORE,
  [PAGE_PART.NOTES]: NOTES_BEFORE,
  [PAGE_PART.BIVOUAC]: FORECAST_BEFORE,
});
// Every part held back but the newest, the notes; the Bivouac status since
// the Forest Service's page could not be read, a run before the forecast failed.
const everyHeld = partFreshness({
  [PAGE_PART.ESTIMATE]: "2026-12-16T13:09:00+00:00",
  [PAGE_PART.FORECAST]: "2026-12-15T23:08:00+00:00",
  [PAGE_PART.NOTES]: "2026-12-17T13:07:00+00:00",
  [PAGE_PART.BIVOUAC]: "2026-12-14T23:08:00+00:00",
});

describe("every part fresh", () => {
  it("shows the one line the page always has, and nothing else", () => {
    expect(fresh?.held).toEqual([]);
    expect(freshLine(fresh, NOW)).toBe("Refreshed Dec 17, 5:09 AM");
    expect(heldNote(fresh, NOW)).toBeNull();
    for (const section of SECTIONS) expect(sectionStamp(fresh, section)).toBeNull();
  });

  it("counts parts made minutes apart in one refresh as fresh", () => {
    expect(fresh?.newestUtc).toBe(MORNING);
  });

  it("says nothing when no part could be read", () => {
    const none = partFreshness({});
    expect(none).toBeNull();
    expect(freshLine(none, NOW)).toBe("");
    expect(heldNote(none, NOW)).toBeNull();
  });
});

describe("one part held back", () => {
  it("counts the Bivouac status held with the forecast as the forecast", () => {
    expect(forecastHeld?.held.map((held) => held.part)).toEqual([PAGE_PART.FORECAST]);
  });

  it("names the Bivouac status when it is held back on its own", () => {
    const bivouacHeld = partFreshness({
      [PAGE_PART.ESTIMATE]: MORNING,
      [PAGE_PART.FORECAST]: MORNING,
      [PAGE_PART.NOTES]: MORNING,
      [PAGE_PART.BIVOUAC]: FORECAST_BEFORE,
    });
    expect(freshLine(bivouacHeld, NOW)).toBe(
      "Refreshed Dec 17, 5:09 AM. Bivouac status not updated since Dec 16.",
    );
    expect(heldNote(bivouacHeld, NOW)).toMatch(
      /^Climbers Bivouac status not updated since Dec 16, 3:08 PM: this morning's update/,
    );
  });

  // Plan 14: the station readings are fetched by a step of their own, which
  // may fail alone when NRCS does not answer.
  it("names the station readings held back, and tags their section alone", () => {
    const stationsHeld = partFreshness({
      [PAGE_PART.ESTIMATE]: MORNING,
      [PAGE_PART.FORECAST]: MORNING,
      [PAGE_PART.NOTES]: MORNING,
      [PAGE_PART.BIVOUAC]: MORNING,
      [PAGE_PART.STATIONS]: FORECAST_BEFORE,
    });
    expect(freshLine(stationsHeld, NOW)).toBe(
      "Refreshed Dec 17, 5:09 AM. Station readings not updated since Dec 16.",
    );
    expect(heldNote(stationsHeld, NOW)).toBe(
      "Station readings not updated since Dec 16, 3:08 PM: this morning's update didn't come through. Snow depths and everything else are from this morning.",
    );
    expect(sectionStamp(stationsHeld, SECTION.STATIONS)).toBe("Not updated since Dec 16, 3:08 PM");
    for (const section of SECTIONS.filter((section) => section !== SECTION.STATIONS)) {
      expect(sectionStamp(stationsHeld, section)).toBeNull();
    }
  });

  it("leaves the stations section untagged while its readings are from this refresh", () => {
    expect(sectionStamp(forecastHeld, SECTION.STATIONS)).toBeNull();
    const fetchedLast = partFreshness({
      [PAGE_PART.ESTIMATE]: MORNING,
      [PAGE_PART.STATIONS]: "2026-12-17T13:10:15+00:00",
    });
    expect(fetchedLast?.held).toEqual([]);
    expect(freshLine(fetchedLast, NOW)).toBe("Refreshed Dec 17, 5:10 AM");
  });

  it("names it in the header line", () => {
    expect(freshLine(forecastHeld, NOW)).toBe(
      "Refreshed Dec 17, 5:09 AM. Forecast not updated since Dec 16.",
    );
  });

  it("says which part is older and why, under the mountain", () => {
    expect(heldNote(forecastHeld, NOW)).toBe(
      "Forecast not updated since Dec 16, 3:08 PM: this morning's update didn't come through. Snow depths and everything else are from this morning.",
    );
  });

  it("tags the sections the forecast feeds, and only those", () => {
    const tag = "Not updated since Dec 16, 3:08 PM";
    expect(sectionStamp(forecastHeld, SECTION.MOUNTAIN)).toBe(tag);
    expect(sectionStamp(forecastHeld, SECTION.SEVEN_DAY)).toBe(tag);
    for (const section of [SECTION.SNOW_DEPTH, SECTION.FORECASTERS, SECTION.REPORTS]) {
      expect(sectionStamp(forecastHeld, section)).toBeNull();
    }
  });

  it("gives the time of day it was read, or the time when that was another day", () => {
    const afternoon = new Date("2026-12-17T23:30:00Z");
    expect(heldNote(forecastHeld, afternoon)).toContain("this morning's update didn't come");
    const nextDay = new Date("2026-12-18T17:00:00Z");
    expect(heldNote(forecastHeld, nextDay)).toBe(
      "Forecast not updated since Dec 16, 3:08 PM: the latest update didn't come through. Snow depths and everything else are from Dec 17, 5:09 AM.",
    );
  });
});

describe("two parts held back", () => {
  it("names both in the header line, under one day", () => {
    expect(freshLine(twoHeld, NOW)).toBe(
      "Refreshed Dec 17, 5:09 AM. Forecast and reports not updated since Dec 16.",
    );
  });

  it("says each one's time under the mountain", () => {
    expect(heldNote(twoHeld, NOW)).toBe(
      "Forecast not updated since Dec 16, 3:08 PM, and forecasters and reports since Dec 16, 5:07 AM: the latest updates didn't come through. Snow depths are from this morning.",
    );
  });

  it("tags the notes' sections with the notes' time", () => {
    expect(sectionStamp(twoHeld, SECTION.FORECASTERS)).toBe("Not updated since Dec 16, 5:07 AM");
    expect(sectionStamp(twoHeld, SECTION.REPORTS)).toBe("Not updated since Dec 16, 5:07 AM");
    expect(sectionStamp(twoHeld, SECTION.MOUNTAIN)).toBe("Not updated since Dec 16, 3:08 PM");
  });
});

describe("every part held back but the newest", () => {
  it("names each day in the header line", () => {
    expect(freshLine(everyHeld, NOW)).toBe(
      "Refreshed Dec 17, 5:07 AM. Snow depths not updated since Dec 16, forecast since Dec 15 and Bivouac status since Dec 14.",
    );
  });

  it("says everything else is from the newest refresh", () => {
    expect(heldNote(everyHeld, NOW)).toBe(
      "Snow depths not updated since Dec 16, 5:09 AM, forecast since Dec 15, 3:08 PM, and Climbers Bivouac status since Dec 14, 3:08 PM: the latest updates didn't come through. Everything else is from this morning.",
    );
  });

  // A section showing two held parts says the newer time, which is true of both.
  it("tags a section fed by two held parts with the newer of their times", () => {
    expect(sectionStamp(everyHeld, SECTION.SEVEN_DAY)).toBe("Not updated since Dec 16, 5:09 AM");
    expect(sectionStamp(everyHeld, SECTION.SNOW_DEPTH)).toBe("Not updated since Dec 16, 5:09 AM");
    expect(sectionStamp(everyHeld, SECTION.REPORTS)).toBeNull();
  });

  it("still says when the newest part is more than a day old", () => {
    expect(freshLine(everyHeld, new Date("2026-12-19T17:00:00Z"))).toMatch(
      /^Refreshed Dec 17, 5:07 AM \(more than a day old\)\. Snow depths/,
    );
  });
});

describe("a number built from two parts (decision 7)", () => {
  it("says nothing when the forecast it used is from the same refresh", () => {
    expect(
      projectionFrom({ refreshed_utc: MORNING, forecast_refreshed_utc: "2026-12-17T13:06:41Z" }),
    ).toBeNull();
  });

  it("takes the older time when the forecast it used was held back", () => {
    expect(
      projectionFrom({ refreshed_utc: MORNING, forecast_refreshed_utc: FORECAST_BEFORE }),
    ).toBe("from Dec 16, 3:08 PM");
  });
});

describe("a section that cannot draw a part", () => {
  it("says to reload when the part could not be fetched", () => {
    expect(
      problemLine({ part: null, problem: PART_PROBLEM.MISSING, refreshedUtc: null, reason: "" }),
    ).toBe("Couldn't load this section's data. Try reloading the page.");
  });

  it("says the data is newer than the page when it cannot be read (decision 6)", () => {
    expect(
      problemLine({ part: null, problem: PART_PROBLEM.UNREADABLE, refreshedUtc: null, reason: "" }),
    ).toBe("This section's data is newer than this page. Reload the page to see it.");
  });

  it("says why a forecast held back more than two days is hidden, and since when", () => {
    expect(
      problemLine({
        part: null,
        problem: PART_PROBLEM.TOO_OLD,
        refreshedUtc: "2026-12-14T23:08:00Z",
      }),
    ).toBe(
      "The forecast hasn't updated since Dec 14, 3:08 PM. A forecast that old would mislead, so it's hidden until an update comes through.",
    );
  });
});
