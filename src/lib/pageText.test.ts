import { describe, expect, it } from "vitest";

import type { EstimatePart, ForecastPart, NotesPart } from "./dataShapes";
import { firstOf, lastOf, toClimoData } from "./dataShapes";
import { momentTip, periodTable, periodTip } from "./meteogramTips";
import {
  calibrationCaption,
  dataUrl,
  discussionText,
  forecasterNotes,
  parkOneLine,
  parksLineMark,
  pastIntro,
  refreshedText,
  reportCards,
  reportsChecked,
  snowDepthIntro,
  sourcesFor,
  stationDepthIntro,
  stationReportUrl,
  stationRows,
  stationsPeek,
} from "./pageText";
import { LEVEL, PARK } from "./settings";
import {
  estimateBasis,
  levelPeriod,
  modelPeriod,
  mountainLevel,
  park,
  spread,
} from "./testing/fixtures";
import { toVerdict, VERDICT } from "./verdict";

const NOTE = {
  source: "Mount St. Helens Institute",
  url: "https://www.mshinstitute.org/",
  date: "2026-11-27",
  text: "No snow yet.",
};

function station(name: string, depths: number[]): EstimatePart["stations"]["jl"] {
  return {
    name,
    elev: 3440,
    triplet: "553:WA:SNTL",
    lat: 46.14,
    lon: -122.15,
    latest: null,
    forecast: null,
    series: depths.map((depth, index): [string, number] => [
      `2026-11-${String(20 + index)}`,
      depth,
    ]),
    projection: [],
    projection_range: [],
  };
}

function estimatePart(overrides: Partial<EstimatePart> = {}): EstimatePart {
  return {
    refreshed_utc: "2026-12-02T22:56:58+00:00",
    forecast_refreshed_utc: "2026-12-02T22:56:50+00:00",
    stations: {
      jl: station("June Lake", [0, 0, 0, 0, 0, 0, 0, 0, 1]),
      pc: station("Pepper Creek", [1]),
      sm: station("Spencer Meadow", [0]),
      sc: station("Sheep Canyon", [1]),
      sl: station("Surprise Lakes", [9, 9, 9, 9, 9, 9, 9, 9, 5]),
      sw: station("Swift Creek", [4]),
    },
    parks: { marble: park(), lonebutte: park({ name: "Lone Butte Sno-Park", now: 0.2 }) },
    ...overrides,
  };
}

function notesPart(reports: Partial<NotesPart["reports"]> = {}): NotesPart {
  return {
    refreshed_utc: "2026-12-02T22:54:22Z",
    reports: { checked_utc: "2026-12-02T22:54:22Z", marble: [NOTE], lonebutte: [], ...reports },
    forecasters: { checked_utc: "2026-12-02T22:54:22Z", items: [] },
  };
}

describe("dataUrl", () => {
  it("finds the data folder under the site's base, with or without a trailing slash", () => {
    expect(dataUrl("/", "data.json")).toBe("/data/data.json");
    expect(dataUrl("/msh", "forecast.json")).toBe("/msh/data/forecast.json");
  });
});

describe("refreshedText", () => {
  it("says when the data ran, and when it is more than a day old", () => {
    expect(refreshedText("2026-12-02T22:56:58+00:00", new Date("2026-12-03T10:00:00Z"))).toBe(
      "Refreshed Dec 2, 2:56 PM",
    );
    expect(refreshedText("2026-12-02T22:56:58+00:00", new Date("2026-12-04T10:00:00Z"))).toBe(
      "Refreshed Dec 2, 2:56 PM (more than a day old)",
    );
  });
});

describe("stations", () => {
  it("lists the six stations in order with depth and the week's change", () => {
    const rows = stationRows(estimatePart());
    expect(rows.map((row) => row.name)).toEqual([
      "Pepper Creek",
      "June Lake",
      "Spencer Meadow",
      "Sheep Canyon",
      "Surprise Lakes",
      "Swift Creek",
    ]);
    expect(rows[1]).toMatchObject({
      depth: 1,
      change: "+1 in",
      use: "Marble Mountain",
      elevation: "3,440 ft",
    });
    expect(rows[4]?.change).toBe("-4 in");
    expect(rows[0]?.change).toBe("–");
    expect(stationsPeek(rows)).toBe("6 stations; the deepest is Surprise Lakes with 5 in");
    expect(stationReportUrl("553:WA:SNTL")).toContain("/553:WA:SNTL/-30,0/");
  });
});

describe("notes", () => {
  it("never shows a note from NWAC, which is linked only", () => {
    const forecasters = {
      checked_utc: "2026-12-02T22:54:22Z",
      items: [
        { ...NOTE, source: "NWAC", url: "https://nwac.us/mountain-weather-forecast/" },
        {
          ...NOTE,
          source: "Cliff Mass Weather Blog",
          who: "Cliff Mass, UW atmospheric sciences",
          date: "2026-12-01",
        },
      ],
    };
    const notes = forecasterNotes({ ...notesPart(), forecasters });
    expect(notes).toEqual([
      {
        heading: "Cliff Mass",
        text: "No snow yet.",
        source: "Cliff Mass Weather Blog",
        url: NOTE.url,
        when: "Dec 1",
      },
    ]);
  });

  it("titles each report with its sno-park", () => {
    expect(reportCards(notesPart(), park(), PARK.MARBLE)).toEqual([
      {
        heading: "Marble Mountain Sno-Park",
        text: "No snow yet.",
        source: NOTE.source,
        url: NOTE.url,
        when: "Nov 27, 2026",
      },
    ]);
  });
});

// Fields the refresh can leave out or null (the data contract, plan 11). Each
// one stopped the whole page with "Couldn't load this run's data" (R-0006), or
// put "null" in front of a reader.
describe("what the page says when the refresh left something out", () => {
  const DISCUSSION = {
    issued: "2026-12-02T20:05:00+00:00",
    synopsis: "Dry and cool.",
    cascades: ["Snow levels near 3000 ft."],
    url: "https://forecast.weather.gov/product.php?site=PQR&issuedby=PQR&product=AFD",
  };
  const withDiscussion = (afd: typeof DISCUSSION | null): ForecastPart =>
    ({ afd }) as unknown as ForecastPart;

  it("shows the NWS forecast discussion when the refresh fetched it", () => {
    expect(discussionText(withDiscussion(DISCUSSION))).toEqual({
      issued: "Forecast discussion, Wed, Dec 2, 12:05 PM. In their words.",
      synopsis: "Dry and cool.",
      cascades: ["Snow levels near 3000 ft."],
      url: DISCUSSION.url,
    });
  });

  it("says the discussion could not be fetched, with no paragraphs or link", () => {
    expect(discussionText(withDiscussion(null))).toEqual({
      issued:
        "Couldn't fetch the forecast discussion with this refresh. The next refresh tries again.",
      synopsis: "",
      cascades: [],
      url: null,
    });
  });

  it("says when the reports were checked", () => {
    expect(reportsChecked(notesPart())).toBe("Reports checked Dec 2, 2:54 PM.");
  });

  it("says the reports have not been checked when the notes were never read", () => {
    const notes = notesPart();
    const neverChecked = { marble: notes.reports.marble, lonebutte: notes.reports.lonebutte };
    expect(reportsChecked({ ...notes, reports: neverChecked })).toBe("Reports not checked yet.");
  });

  it("says why there is no estimate, with no give or take, when no station has a reading", () => {
    const noEstimate = park({ now: null, err: null, method: null, verdict: VERDICT.UNKNOWN });
    const intro = snowDepthIntro(noEstimate, 18, null);
    expect(intro.giveOrTake).toBe("");
    expect(`${intro.before}${intro.giveOrTake}${intro.after}`).toMatch(
      /^No estimate at Marble Mountain Sno-Park now: the SNOTEL stations it is worked out from have no recent reading\. The chart runs/,
    );
    expect(`${intro.before}${intro.after}`).not.toContain("null");
  });
});

describe("the sno-parks line's mark", () => {
  it("shows when the line gives a depth and the data says how it was worked out", () => {
    expect(parksLineMark(park({ now: 6.4, basis: estimateBasis() }))?.chip).toBe(
      "±\u00a08\u00a0in",
    );
  });

  it("stays off a line that says there is no snow, and off data without a basis", () => {
    expect(parksLineMark(park({ now: 0, basis: estimateBasis() }))).toBeNull();
    expect(parksLineMark(park({ now: 6.4 }))).toBeNull();
  });
});

describe("parkOneLine", () => {
  it("gives the sno-park's depth, or its last snow day when it has none", () => {
    expect(parkOneLine(estimatePart().parks.marble)).toBe("Snow at Marble Mountain: about 2 in.");
    expect(parkOneLine(park({ now: 0 }))).toBe("No snow at Marble Mountain since December 2.");
    expect(parkOneLine(park({ now: 0, series: [] }))).toBe(
      "No snow at Marble Mountain this season.",
    );
  });
});

describe("sourcesFor", () => {
  it("lists a sno-park's own links and the general ones, never the other sno-park's", () => {
    const marble = sourcesFor(PARK.MARBLE).map((source) => source.title);
    const loneButte = sourcesFor(PARK.LONE_BUTTE).map((source) => source.title);
    expect(marble).toContain("WA State Parks: Marble Mountain Sno-Park");
    expect(marble).toContain("NWS Portland forecast discussion");
    expect(marble.some((title) => title.includes("Lone Butte"))).toBe(false);
    expect(loneButte).toContain("Forest Road 30 plowing to Lone Butte");
    expect(loneButte.some((title) => title.includes("Marble Mountain"))).toBe(false);
  });
});

describe("pastIntro", () => {
  it("counts skiable and good seasons", () => {
    expect(pastIntro("Dec 2", { count: 18, skiable: 2, good: 1 })).toBe(
      "Estimated depth around Dec 2 in each of 18 past seasons. At least 12 in: 2 of 18. At least 24 in: 1 of 18. The dashed line is 12 in.",
    );
  });
});

describe("chart readouts", () => {
  it("reads a moment with every model's temperature, wind and freezing level", () => {
    const labels = {
      gfs: "GFS (US)",
      ifs: "ECMWF (Europe)",
      aifs: "ECMWF AI",
      hrrr: "HRRR (US, 3 km)",
      nws: "NWS forecast",
    };
    const tip = momentTip(mountainLevel(LEVEL.SUMMIT), 0, labels);
    expect(tip.title).toBe("Wed 1 PM");
    expect(tip.rows).toEqual([
      { label: "Temperature", value: "20° (18 to 22)" },
      { label: "Wind", value: "20 mph SW (15 to 25)" },
      { label: "Freezing level", value: "5,000 ft (4.5k to 5.5k)" },
    ]);
    expect(tip.table?.rows).toEqual([["GFS", "20°", "20", "5.0k"]]);
  });

  it("leads a rain period's readout with rain", () => {
    const rainy = levelPeriod({
      type: "rain",
      snow: spread(0),
      models: { gfs: modelPeriod({ snow_share: 0, precip_in: 0.6, snow_in: 0 }) },
    });
    expect(periodTip(rainy).rows.map((row) => row.label)).toEqual([
      "Rain",
      "Total water",
      "Freezing level",
    ]);
    expect(periodTip(levelPeriod()).rows[0]?.label).toBe("New snow");
  });

  it("tabulates each forecast for the picked period", () => {
    const table = periodTable(levelPeriod());
    expect(table.heading).toBe("Wednesday, Dec 2 day, 7:33 AM to 4:25 PM: each forecast");
    expect(table.models).toEqual(["ifs", "gfs"]);
    expect(table.rows.find((row) => row.label === "Falls as")?.values).toEqual(["Mixed", "Snow"]);
  });
});

describe("the data boundary", () => {
  it("refuses a file missing a field the page needs, naming it", () => {
    expect(() => toClimoData({ parks: {} })).toThrow("Reading climo.json: missing stations");
    expect(() => toClimoData(null)).toThrow(
      "Reading climo.json: expected a JSON object, got object",
    );
    expect(() => lastOf([], "reading")).toThrow("Expected at least one reading");
    expect(() => firstOf([], "reading")).toThrow("Expected at least one reading");
  });

  it("names an unknown verdict as no data", () => {
    expect(toVerdict("bare")).toBe(VERDICT.BARE);
    expect(toVerdict("deep")).toBe(VERDICT.UNKNOWN);
  });
});

describe("the snow depth chart's words", () => {
  // Decision 7: the projection uses the forecast's ranges, so it says when
  // they are from when that forecast was held back.
  it("says when the projection is from when its forecast was held back", () => {
    expect(snowDepthIntro(park(), 18, "from Dec 16, 3:08 PM").after).toContain(
      "with a rough projection through the 7-day forecast (from Dec 16, 3:08 PM) and what",
    );
    expect(snowDepthIntro(park(), 18, null).after).toContain(
      "with a rough projection through the 7-day forecast and what",
    );
  });

  it("points the reader at the station picker, as the old page did", () => {
    expect(snowDepthIntro(park(), 18, null).after).toContain(
      "To see what a SNOTEL station measured, pick it under Show.",
    );
  });

  it("sets the give or take apart, so it can become the mark, and reads whole when joined", () => {
    const intro = snowDepthIntro(park({ now: 6.4 }), 18, null);
    expect(intro.giveOrTake).toBe("give or take 8 in");
    expect(`${intro.before}${intro.giveOrTake}${intro.after}`).toMatch(
      /^Estimated depth at Marble Mountain Sno-Park now: 6 in, give or take 8 in\. The chart runs/,
    );
  });

  it("says a station's line is measured, with its elevation", () => {
    expect(stationDepthIntro("June Lake SNOTEL", 3440, 18)).toBe(
      "Measured at June Lake SNOTEL (3,440 ft) since October 1, with a rough projection through the 7-day forecast at the station and what it recorded on the same dates in 18 past seasons.",
    );
  });

  it("counts the reports the calibration chart shows", () => {
    expect(calibrationCaption(park(), 21)).toMatch(
      /^21 Forest Service reports at Marble Mountain, /,
    );
  });
});
