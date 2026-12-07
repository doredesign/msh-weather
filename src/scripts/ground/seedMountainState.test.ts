import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { toMountainConfig } from "../../lib/mountainConfig";
import { seedStateFiles, STATE_FILE, stateKey } from "./seedMountainState";

const MOUNTAINS = join(import.meta.dirname, "../../../mountains");
const hood = toMountainConfig(
  JSON.parse(readFileSync(join(MOUNTAINS, "mt-hood.json"), "utf8")),
  "mt-hood.json",
);

// Plan 08, stage D: the refresh refuses to start a mountain from missing
// state, so a new one is seeded with the shapes the pipeline reads.
describe("a new mountain's first state", () => {
  it("is the four files the refresh downloads, under the mountain's id", () => {
    const files = seedStateFiles(hood);
    expect(Object.keys(files).sort()).toEqual(Object.values(STATE_FILE).sort());
    expect(stateKey(hood.id, STATE_FILE.NOTES)).toBe("state/mt-hood/notes.json");
  });

  it("starts the forecast log, the notes for each sno-park and the forecasters empty", () => {
    const files = seedStateFiles(hood);
    expect(files[STATE_FILE.FORECAST_LOG]).toEqual({ forecasts: {}, obs: {} });
    expect(files[STATE_FILE.NOTES]).toEqual({ timberline: [] });
    expect(files[STATE_FILE.FORECASTERS]).toEqual({ items: [] });
    expect(files[STATE_FILE.SOURCE_HASHES]).toEqual({});
  });
});
