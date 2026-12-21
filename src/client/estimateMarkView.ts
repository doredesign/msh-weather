// The mark beside a sno-park's estimate (plan 09): a chip with the give or
// take ("± 8 in") that opens how the number was worked out. On an iPad or a
// computer the panel opens under the chip in the chart readout's box
// (tooltip.ts); on a phone it is a bottom sheet in the look of the More menu's
// sheet (BottomTabs.astro). The browser's popover closes it on Escape, a tap
// outside or a second tap on the chip. Every word is set as text.

import type { BasisLine, EstimateMark } from "../lib/estimateBasis";
import { BASIS_HEADING, splitAtLink } from "../lib/estimateBasis";
import { panelSpot } from "../lib/panelPlacement";
import { externalLink, LINK_CLASS, make } from "./dom";
import { READOUT_BOX } from "./tooltip";

// The places the estimate shows; each gets its own panel id. The stations
// list (plan 14) shows both sno-parks, so its ids also carry the sno-park.
export const MARK_PLACE = {
  HEADER: "header",
  SEASON: "season",
  PARKS: "parks",
  STATIONS: "stations",
} as const;
export type MarkPlace = (typeof MARK_PLACE)[keyof typeof MARK_PLACE];

// Below Tailwind's sm breakpoint the panel is a bottom sheet, as max-sm: says.
const PHONE_QUERY = "(width < 40rem)";
const STATE_OPEN = "open";
const POPOVER_AUTO = "auto";
const ARIA_EXPANDED = "aria-expanded";

const CHIP_CLASS: Record<MarkPlace, string> = {
  // On the alpenglow: white, filled white while open.
  [MARK_PLACE.HEADER]:
    "relative cursor-pointer rounded-full px-2 py-px text-[0.8rem] font-medium whitespace-nowrap text-white ring-1 ring-white/45 after:absolute after:-inset-x-1 after:-inset-y-3 hover:bg-white/10 aria-expanded:bg-white aria-expanded:text-night aria-expanded:ring-white sm:px-2.5 sm:text-sm",
  [MARK_PLACE.SEASON]:
    "relative inline-flex cursor-pointer items-center rounded-full px-2 text-[0.92em] leading-normal font-medium whitespace-nowrap text-cyan-dim ring-1 ring-line after:absolute after:-inset-x-1 after:-inset-y-2.5 hover:bg-ice aria-expanded:bg-cyan-dim aria-expanded:text-sheet aria-expanded:ring-cyan-dim",
  [MARK_PLACE.PARKS]:
    "relative ml-1 inline-flex cursor-pointer items-center rounded-full px-2 text-[0.92em] leading-normal font-medium whitespace-nowrap text-cyan-dim ring-1 ring-line after:absolute after:-inset-x-1 after:-inset-y-2.5 hover:bg-ice aria-expanded:bg-cyan-dim aria-expanded:text-sheet aria-expanded:ring-cyan-dim",
  [MARK_PLACE.STATIONS]:
    "relative inline-flex cursor-pointer items-center rounded-full px-2 text-[0.92em] leading-normal font-medium whitespace-nowrap text-cyan-dim ring-1 ring-line after:absolute after:-inset-x-1 after:-inset-y-2.5 hover:bg-ice aria-expanded:bg-cyan-dim aria-expanded:text-sheet aria-expanded:ring-cyan-dim",
};

// The readout's box under the chip; on a phone, the More sheet's look.
const SHEET_CLASS =
  "max-sm:inset-x-0 max-sm:top-auto max-sm:bottom-0 max-sm:w-full max-sm:max-w-full max-sm:rounded-t-2xl max-sm:rounded-b-none max-sm:border-0 max-sm:px-5 max-sm:pt-3 max-sm:pb-[calc(1.25rem+env(safe-area-inset-bottom))] max-sm:text-[15px] max-sm:shadow-none max-sm:backdrop:bg-scrim";
// A light box, so its focus ring goes back to the page's, even inside the header.
const PANEL_CLASS = `${READOUT_BOX} pointer-events-auto fixed inset-auto m-0 [--color-focus:var(--color-cyan-dim)] ${SHEET_CLASS}`;

const phone = window.matchMedia(PHONE_QUERY);

// The open panel and its chip, so scrolling and resizing keep it by the chip.
let open: { chip: HTMLElement; panel: HTMLElement } | null = null;
const followChip = (): void => {
  if (open !== null) place(open.chip, open.panel);
};
window.addEventListener("scroll", followChip, { passive: true });
window.addEventListener("resize", followChip);

function lineElement(line: BasisLine): HTMLElement {
  const { before, link, after } = splitAtLink(line);
  const words =
    link === null ? [before] : [before, externalLink(link.url, link.text, LINK_CLASS), after];
  return make("p", line.isAside ? "text-mute" : "", words);
}

function closeButtonFor(close: () => void): HTMLButtonElement {
  const button = make(
    "button",
    "h-10 cursor-pointer rounded-full px-4 text-sm font-medium text-cyan-dim hover:bg-ice",
    ["Close"],
  );
  button.type = "button";
  button.addEventListener("click", close);
  return button;
}

function sheetHead(closeButton: HTMLButtonElement): HTMLElement {
  const handle = make("div", "mx-auto h-1 w-10 rounded-full bg-line");
  handle.setAttribute("aria-hidden", "true");
  return make("div", "sm:hidden", [
    handle,
    make("div", "mt-3 mb-2 flex items-center justify-between", [
      make("p", "font-display text-lg font-bold", [BASIS_HEADING]),
      closeButton,
    ]),
  ]);
}

function panelBody(mark: EstimateMark): HTMLElement {
  return make("div", "space-y-1.5", [
    make("p", "font-semibold", [mark.blurb.title]),
    make("p", "max-sm:hidden", [mark.blurb.lead]),
    ...mark.blurb.lines.map(lineElement),
  ]);
}

const STYLE = { WIDTH: "width", LEFT: "left", TOP: "top" } as const;
const pixels = (value: number): string => `${String(value)}px`;

function place(chip: HTMLElement, panel: HTMLElement): void {
  if (!panel.isConnected) return;
  const style = panel.style;
  if (phone.matches) {
    Object.values(STYLE).forEach((property) => style.removeProperty(property));
    return;
  }
  const screen = { width: document.documentElement.clientWidth, height: window.innerHeight };
  const spot = panelSpot(chip.getBoundingClientRect(), panel.offsetHeight, screen);
  style.setProperty(STYLE.WIDTH, pixels(spot.width));
  style.setProperty(STYLE.LEFT, pixels(spot.left));
  style.setProperty(STYLE.TOP, pixels(spot.top));
}

// The chip and its panel, side by side in the page so Tab goes from the chip
// into the panel. `label` is the chip's words: "± 8 in", or the snow depth
// sentence's own "give or take 8 in".
export function markNodes(
  mark: EstimateMark,
  where: MarkPlace,
  label: string = mark.chip,
  idSuffix = "",
): [HTMLButtonElement, HTMLElement] {
  const panel = make("div", PANEL_CLASS);
  panel.id = `estimate-mark-${where}${idSuffix}`;
  panel.popover = POPOVER_AUTO;
  const chip = make("button", CHIP_CLASS[where], [label]);
  chip.type = "button";
  chip.setAttribute("aria-label", mark.name);
  chip.setAttribute("aria-controls", panel.id);
  chip.setAttribute(ARIA_EXPANDED, String(false));
  chip.popoverTargetElement = panel;
  const closeButton = closeButtonFor(() => {
    panel.hidePopover();
    chip.focus();
  });
  panel.append(sheetHead(closeButton), panelBody(mark));
  // beforetoggle comes at once, toggle a moment later, once the panel is drawn.
  panel.addEventListener("beforetoggle", (event) => {
    const isOpen = event.newState === STATE_OPEN;
    chip.setAttribute(ARIA_EXPANDED, String(isOpen));
    if (isOpen) {
      open = { chip, panel };
      place(chip, panel);
    } else if (open?.panel === panel) {
      open = null;
    }
  });
  panel.addEventListener("toggle", (event) => {
    if (event.newState !== STATE_OPEN) return;
    place(chip, panel);
    if (phone.matches) closeButton.focus();
  });
  return [chip, panel];
}
