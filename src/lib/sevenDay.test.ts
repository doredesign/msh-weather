import { describe, expect, it } from "vitest";

import {
  agreementText,
  dayCards,
  FALLS_AS,
  fallsAs,
  modelTable,
  rangeBar,
  sevenDayOutlook,
} from "./sevenDay";
import { modelDay, modelPeriod, nwsDay, park, spread } from "./testing/fixtures";

describe("fallsAs", () => {
  it("calls a day with almost no water mostly dry", () => {
    expect(fallsAs(nwsDay({ precip_in: 0.01 }), 2700)).toEqual({
      kind: FALLS_AS.DRY,
      text: "Mostly dry",
    });
  });

  it("calls it snow when the snow level is at or below the sno-park", () => {
    expect(fallsAs(nwsDay({ precip_in: 0.3, snowlevel_max_ft: 2500 }), 2700)).toEqual({
      kind: FALLS_AS.SNOW,
      text: "Snow, level 2,500 ft",
    });
  });

  it("calls it mixed when the lowest snow level is within 300 ft above", () => {
    const day = nwsDay({ precip_in: 0.3, snowlevel_min_ft: 2900, snowlevel_max_ft: 3900 });
    expect(fallsAs(day, 2700)).toEqual({
      kind: FALLS_AS.MIX,
      text: "Rain and snow, level 2,900 to 3,900 ft",
    });
  });

  it("calls it rain when the snow level stays well above", () => {
    const day = nwsDay({ precip_in: 0.3, snowlevel_min_ft: 3200, snowlevel_max_ft: 5000 });
    expect(fallsAs(day, 2700)).toEqual({
      kind: FALLS_AS.RAIN,
      text: "Rain, level 3,200 ft and up",
    });
  });
});

describe("agreementText", () => {
  it("says how far the forecasts agree", () => {
    expect(agreementText(null)).toBe("NWS forecast");
    expect(agreementText(spread(0, 0, 0, 1))).toBe("NWS only this far out");
    expect(agreementText(spread(0, 0, 0.01))).toBe("All 5 forecasts agree");
    expect(agreementText(spread(0.2, 0, 2, 5))).toBe("0 to 2 in, 5 forecasts");
  });
});

describe("rangeBar", () => {
  it("places the range and middle as percentages, never thinner than 2%", () => {
    expect(rangeBar(spread(1, 0, 2), 4)).toEqual({ left: 0, width: 50, middle: 25 });
    expect(rangeBar(spread(0, 0, 0), 2).width).toBe(2);
  });
});

describe("dayCards", () => {
  it("leads with the middle of the models and shows the projection on the ground", () => {
    const modelDays = [
      modelDay({ date: "2026-12-02", snow: spread(0) }),
      modelDay({ date: "2026-12-03", snow: spread(0.2, 0, 2) }),
    ];
    const [first, second] = dayCards(park(), modelDays);
    expect(first).toMatchObject({
      weekday: "Wed",
      snowLead: "0",
      onGround: "<1 in",
      hasSnow: false,
    });
    expect(second).toMatchObject({
      snowLead: "0.2",
      onGround: "0 in",
      hasSnow: true,
      precip: "0.27 in",
    });
  });

  it("falls back to the NWS snow when no model covers the day", () => {
    const [first] = dayCards(park(), []);
    expect(first).toMatchObject({ snowLead: "0.0", agreement: "NWS forecast", bar: null });
  });
});

describe("sevenDayOutlook", () => {
  // The old page's formula: NWS new snow summed over the 7 days, not the models' middle.
  it("sums the NWS forecast's new snow and ends where the projection ends", () => {
    expect(sevenDayOutlook(park())).toBe(
      "Next 7 days: 0.2 in new snow forecast at the sno-park's elevation, roughly 0 in on the ground by Thu.",
    );
  });

  it("leaves out the ground when there is no projection", () => {
    expect(sevenDayOutlook(park({ projection: [] }))).toBe(
      "Next 7 days: 0.2 in new snow forecast at the sno-park's elevation.",
    );
  });
});

describe("modelTable", () => {
  it("lists only models with a forecast, in the page's model order, and the middle", () => {
    const table = modelTable([
      modelDay({
        date: "2026-12-02",
        snow: spread(1),
        models: { gfs: modelPeriod({ snow_in: 1 }), nws: modelPeriod({ snow_in: 0.5 }) },
      }),
      modelDay({ date: "2026-12-03", models: { nws: modelPeriod({ snow_in: 0 }) } }),
    ]);
    expect(table.head).toEqual(["Wed", "Thu"]);
    expect(table.rows).toEqual([
      { model: "nws", values: ["0.5", "0"] },
      { model: "gfs", values: ["1", "–"] },
    ]);
    expect(table.middle).toEqual(["1", "–"]);
  });
});
