import { describe, expect, it } from "vitest";

import type { StationNow } from "./stationReadings";
import { dayStart } from "./stationReadings";
import {
  changeWords,
  noDepthSince,
  readingWords,
  stationsIntro,
  stretchNote,
  whereLong,
  whereShort,
} from "./stationText";

const NOW: StationNow = {
  depth: 37.2,
  depthAt: dayStart("2026-12-20") + 8 * 3_600_000,
  isDepthOld: false,
  change24: 8,
  change7d: 14,
  temp: 28.9,
  low24: 28.2,
  high24: 31.4,
  water: 10.1,
  precip24: 0.9,
  precip7d: 8.3,
};

describe("changeWords", () => {
  it("says up, down or no change, in whole inches", () => {
    expect(changeWords(8.4)).toBe("up 8 in");
    expect(changeWords(-1.6)).toBe("down 2 in");
    expect(changeWords(0.3)).toBe("no change");
    expect(changeWords(null)).toBeNull();
  });
});

describe("where a station is", () => {
  it("names the side of the mountain within 5 miles of the summit", () => {
    const swift = { fx: 0.2, fy: 0.3, miles: 2, compass: "south" };
    expect(whereShort(swift)).toBe("south side");
    expect(whereLong(swift)).toBe("south side, 2 mi from the summit");
    expect(whereLong({ ...swift, miles: 3.6 })).toBe("south side, 3.6 mi from the summit");
  });

  it("gives miles and a compass point beyond that", () => {
    const pepper = { fx: 0.6, fy: 0.6, miles: 13, compass: "southeast" };
    expect(whereShort(pepper)).toBe("13 mi southeast");
    expect(whereLong(pepper)).toBe("13 mi southeast of the summit");
  });
});

describe("readingWords", () => {
  it("gives the four readings in the page's units", () => {
    expect(readingWords(NOW).map((reading) => `${reading.label}: ${reading.value}`)).toEqual([
      "Snow depth: 37 in",
      "Temperature: 29°F",
      "Water in the snow: 10.1 in",
      "Precipitation: 0.9 in",
    ]);
    expect(readingWords(NOW)[1]?.note).toBe("28° to 31° in 24 hours");
    expect(readingWords(NOW)[3]?.note).toBe("rain and melted snow in 24 hours, 8.3 in over 7 days");
  });

  it("says when an old depth was last read, and when there is nothing to compare", () => {
    const old = { ...NOW, isDepthOld: true, depthAt: dayStart("2026-12-18") + 3 * 3_600_000 };
    expect(readingWords(old)[0]?.note).toBe("last read Dec 18, none since");
    expect(noDepthSince(old)).toBe("no depth since Dec 18");
    expect(readingWords({ ...NOW, change24: null })[0]?.note).toBe(
      "no reading 24 hours ago to compare",
    );
  });

  it("says no reading for what the station did not send", () => {
    const silent = { ...NOW, depth: null, depthAt: null, temp: null, low24: null, high24: null };
    expect(readingWords(silent)[0]).toEqual({ label: "Snow depth", value: "no reading", note: "" });
    expect(readingWords(silent)[1]).toEqual({
      label: "Temperature",
      value: "no reading",
      note: "",
    });
    expect(noDepthSince(silent)).toBe("no depth this season");
  });
});

describe("the section's sentences", () => {
  it("counts the stations in a word and says when they were read, in Pacific time", () => {
    const intro = stationsIntro(7, Date.parse("2026-12-20T16:00:00Z"));
    expect(intro.startsWith("Seven automated SNOTEL stations")).toBe(true);
    expect(intro.endsWith("Read Dec 20, 8:00 AM.")).toBe(true);
  });

  it("says how far heights are stretched", () => {
    expect(stretchNote(9.6)).toBe(
      "Heights are drawn about 10 times taller than distances. At true scale the mountain would be a low bump.",
    );
  });
});
