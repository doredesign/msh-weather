// Where a small panel opens beside the control that opened it (the info mark's
// popover, plan 09): under the control, inside the screen's edges, and above it
// when there is no room below. Pure, so the page script only measures and sets.

export const PANEL_PLACEMENT = {
  MAX_WIDTH_PX: 320,
  EDGE_PX: 12,
  GAP_PX: 8,
  // The panel starts a little left of the control's middle, so it reads as the control's.
  LEAD_PX: 22,
} as const;

export interface ControlBox {
  left: number;
  top: number;
  bottom: number;
  width: number;
}

export interface Screen {
  width: number;
  height: number;
}

export interface PanelSpot {
  left: number;
  top: number;
  width: number;
}

export function panelWidth(screen: Screen): number {
  return Math.min(PANEL_PLACEMENT.MAX_WIDTH_PX, screen.width - 2 * PANEL_PLACEMENT.EDGE_PX);
}

// `panelHeight` is 0 before the panel is drawn; it then opens below.
export function panelSpot(control: ControlBox, panelHeight: number, screen: Screen): PanelSpot {
  const { EDGE_PX, GAP_PX, LEAD_PX } = PANEL_PLACEMENT;
  const width = panelWidth(screen);
  const left = Math.max(
    EDGE_PX,
    Math.min(control.left + control.width / 2 - LEAD_PX, screen.width - width - EDGE_PX),
  );
  const below = control.bottom + GAP_PX;
  const above = control.top - GAP_PX - panelHeight;
  const fitsBelow = below + panelHeight <= screen.height;
  return { left, width, top: !fitsBelow && above >= 0 ? above : below };
}
