// Reading the parts (plan 11, stage E): each one on its own, so one part the
// page cannot fetch or parse never stops the rest, and the forecast hidden
// once it is held back longer than FORECAST_HIDE_AFTER_MS (ADR-0028, item 12).

import { describe, expect, it } from "vitest";

import { PART_FIELD } from "./dataParts";
import type { FetchedParts, PagePartId } from "./pageParts";
import {
  PAGE_PART,
  PART_PROBLEM,
  partFailures,
  partTimes,
  readParts,
  unreadAmong,
} from "./pageParts";
import { type Json, REFRESHES, splitIntoParts } from "./testing/refreshParts";

const HOUR_MS = 3_600_000;
const LIVE_REFRESH = REFRESHES[2]!;

type Parts = Record<PagePartId, Json>;

function liveFetched(change: (parts: Parts) => Parts = (parts) => parts): FetchedParts {
  const parts = change(structuredClone(splitIntoParts(LIVE_REFRESH)));
  return {
    [PAGE_PART.ESTIMATE]: { isFetched: true, body: parts[PAGE_PART.ESTIMATE] },
    [PAGE_PART.FORECAST]: { isFetched: true, body: parts[PAGE_PART.FORECAST] },
    [PAGE_PART.NOTES]: { isFetched: true, body: parts[PAGE_PART.NOTES] },
    [PAGE_PART.BIVOUAC]: { isFetched: true, body: parts[PAGE_PART.BIVOUAC] },
  };
}

// The forecast part made `hours` before the estimate.
const forecastHoursOlder = (hours: number): FetchedParts =>
  liveFetched((parts) => {
    const estimateTime = Date.parse(String(parts[PAGE_PART.ESTIMATE][PART_FIELD.REFRESHED_UTC]));
    const refreshed = new Date(estimateTime - hours * HOUR_MS).toISOString();
    const forecast = { ...parts[PAGE_PART.FORECAST], [PART_FIELD.REFRESHED_UTC]: refreshed };
    return { ...parts, [PAGE_PART.FORECAST]: forecast };
  });

describe("reading the parts", () => {
  it("reads every part of a whole refresh, each with when it was refreshed", () => {
    const parts = readParts(liveFetched());
    for (const id of Object.values(PAGE_PART)) expect(parts[id].problem).toBeNull();
    expect(partTimes(parts)[PAGE_PART.ESTIMATE]).toBe(LIVE_REFRESH.data.generated_utc);
    expect(partFailures(parts)).toEqual([]);
  });

  it("keeps a part it could not fetch as missing, and reads the rest", () => {
    const fetched = liveFetched();
    fetched[PAGE_PART.NOTES] = { isFetched: false, failure: "Fetching parts/notes.json: HTTP 404" };
    const parts = readParts(fetched);
    expect(parts[PAGE_PART.NOTES]).toMatchObject({ part: null, problem: PART_PROBLEM.MISSING });
    expect(parts[PAGE_PART.ESTIMATE].problem).toBeNull();
    expect(partFailures(parts)).toEqual(["Fetching parts/notes.json: HTTP 404"]);
    expect(partTimes(parts)).not.toHaveProperty(PAGE_PART.NOTES);
  });

  // Decision 6: data newer than the page, such as a value the page does not know.
  it("keeps a part that does not fit the contract as unreadable, naming the field", () => {
    const parts = readParts(
      liveFetched((all) => ({
        ...all,
        [PAGE_PART.FORECAST]: { ...all[PAGE_PART.FORECAST], runs: "every model" },
      })),
    );
    expect(parts[PAGE_PART.FORECAST].problem).toBe(PART_PROBLEM.UNREADABLE);
    expect(partFailures(parts)[0]).toMatch(
      /^Reading parts\/forecast\.json: runs: expected object, got "every model"$/,
    );
    expect(parts[PAGE_PART.BIVOUAC].problem).toBeNull();
    expect(unreadAmong(parts, [PAGE_PART.ESTIMATE, PAGE_PART.FORECAST])).toHaveLength(1);
  });

  it("shows a forecast held back up to two days", () => {
    expect(readParts(forecastHoursOlder(47))[PAGE_PART.FORECAST].problem).toBeNull();
  });

  it("hides a forecast held back more than two days, keeping when it is from", () => {
    const parts = readParts(forecastHoursOlder(49));
    const forecast = parts[PAGE_PART.FORECAST];
    expect(forecast).toMatchObject({ part: null, problem: PART_PROBLEM.TOO_OLD });
    // Still named, with its time, in the header line and the words under the mountain.
    expect(partTimes(parts)[PAGE_PART.FORECAST]).toBe(forecast.refreshedUtc);
    expect(forecast.refreshedUtc).not.toBeNull();
  });
});
