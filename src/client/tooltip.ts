// The page's one chart readout box, beside the pointer and inside the chart:
// the mountain chart and the three snow charts all use it.

import type { Tip } from "../lib/chartTip";
import { make, replaceChildren } from "./dom";

// The box's look, shared with the panel on how an estimate was worked out
// (estimateMarkView.ts), so the page has one look for "more about this number".
export const READOUT_BOX =
  "rounded-lg border border-line bg-sheet px-2.5 py-2 text-[13px] leading-snug text-ink shadow-[0_6px_18px_rgba(13,27,42,.16)]";
const TOOLTIP_CLASS = `pointer-events-none absolute z-10 hidden max-w-[240px] min-w-[180px] ${READOUT_BOX}`;
const HIDDEN = "hidden";
const OFFSET = 14;

// A lifted finger counts as the pointer leaving the chart, so a readout
// opened by a tap stays until the next tap or scroll; a mouse leaving hides it.
const POINTER_TOUCH = "touch";
export function isTouch(event: PointerEvent): boolean {
  return event.pointerType === POINTER_TOUCH;
}

export interface Tooltip {
  element: HTMLElement;
  show: (tip: Tip, event: PointerEvent) => void;
  hide: () => void;
}

function tipTable(table: NonNullable<Tip["table"]>): HTMLElement {
  const head = make(
    "tr",
    "",
    table.head.map((cell, index) =>
      make("th", `px-1 py-0.5 text-[11px] font-medium text-mute ${index > 0 ? "text-right" : ""}`, [
        cell,
      ]),
    ),
  );
  const rows = table.rows.map((row) =>
    make(
      "tr",
      "",
      row.map((cell, index) =>
        make("td", `px-1 py-0.5 ${index > 0 ? "text-right tabular-nums" : ""}`, [cell]),
      ),
    ),
  );
  return make("table", "mt-1.5 w-full text-xs", [
    make("thead", "", [head]),
    make("tbody", "", rows),
  ]);
}

function tipContent(tip: Tip): HTMLElement[] {
  const content: HTMLElement[] = [
    make("b", "font-semibold", [tip.title]),
    ...tip.notes.map((note) => make("p", "text-xs text-mute", [note])),
    ...tip.rows.map((row) =>
      make("p", "flex justify-between gap-3.5 text-mute", [
        make("span", "", [row.label]),
        make("span", "shrink-0 whitespace-nowrap text-ink tabular-nums", [row.value]),
      ]),
    ),
  ];
  if (tip.table !== null) content.push(tipTable(tip.table));
  return content;
}

export function makeTooltip(host: HTMLElement): Tooltip {
  const element = make("div", TOOLTIP_CLASS);
  element.setAttribute("role", "status");
  return {
    element,
    show(tip, event) {
      replaceChildren(element, tipContent(tip));
      element.classList.remove(HIDDEN);
      const box = host.getBoundingClientRect();
      const pointerX = event.clientX - box.left;
      const pointerY = event.clientY - box.top;
      let left = pointerX + OFFSET;
      if (left + element.offsetWidth > host.clientWidth)
        left = pointerX - element.offsetWidth - OFFSET;
      element.style.left = `${String(Math.max(0, left))}px`;
      element.style.top = `${String(Math.max(0, pointerY - 20))}px`;
    },
    hide() {
      element.classList.add(HIDDEN);
    },
  };
}
