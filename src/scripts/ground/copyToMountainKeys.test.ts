import { describe, expect, it } from "vitest";

import { handleRequest } from "../../lib/dataRoute";
import { COPIES, STATE_DIRECTORY } from "./copyToMountainKeys";

// Plan 08, B3: every file the old Worker served must land where the new
// Worker looks for it, or the merge leaves the live page without it.
describe("the copy to each mountain's keys", () => {
  it.each(COPIES.filter((entry) => !entry.from.startsWith(STATE_DIRECTORY)))(
    "puts $from where the Worker serves it",
    async (entry) => {
      const asked: string[] = [];
      await handleRequest(new Request(`https://example.invalid/${entry.to}`), {
        DATA: {
          get: (key) => {
            asked.push(key);
            return Promise.resolve(null);
          },
        },
        ASSETS: { fetch: () => Promise.resolve(new Response()) },
      });
      expect(asked).toEqual([entry.to]);
    },
  );

  it("moves the four state files under the mountain's id", () => {
    const state = COPIES.filter((entry) => entry.from.startsWith(STATE_DIRECTORY));
    expect(state.map((entry) => entry.to)).toEqual([
      "state/mt-st-helens/forecast_log.json",
      "state/mt-st-helens/notes.json",
      "state/mt-st-helens/forecasters.json",
      "state/mt-st-helens/source_hashes.json",
    ]);
  });
});
