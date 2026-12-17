import { describe, expect, it } from "vitest";

import { panelSpot, panelWidth } from "./panelPlacement";

const IPAD = { width: 820, height: 1180 };
const chip = { left: 100, top: 300, bottom: 322, width: 50 };

describe("where the info mark's panel opens", () => {
  it("opens under the chip, starting a little left of its middle", () => {
    expect(panelSpot(chip, 200, IPAD)).toEqual({ left: 103, top: 330, width: 320 });
  });

  it("stays inside the screen's right edge", () => {
    const nearRight = { ...chip, left: 760 };
    expect(panelSpot(nearRight, 200, IPAD).left).toBe(820 - 320 - 12);
  });

  it("stays inside the left edge", () => {
    expect(panelSpot({ ...chip, left: 0, width: 10 }, 200, IPAD).left).toBe(12);
  });

  it("opens above the chip when there is no room below, and below when there is none above either", () => {
    const low = { ...chip, top: 1000, bottom: 1022 };
    expect(panelSpot(low, 300, IPAD).top).toBe(1000 - 8 - 300);
    expect(panelSpot({ ...chip, top: 100, bottom: 122 }, 1100, IPAD).top).toBe(130);
  });

  it("narrows to the screen less its edges on a small window", () => {
    expect(panelWidth({ width: 300, height: 600 })).toBe(276);
  });
});
