// What a chart's hover or tap readout says, as data: a title, short notes,
// label and value rows, and an optional table. The browser script lays it out
// as text in the page's one readout box (src/client/tooltip.ts).

export interface TipRow {
  label: string;
  value: string;
}

export interface Tip {
  title: string;
  notes: string[];
  rows: TipRow[];
  table: { head: string[]; rows: string[][] } | null;
}

export function rowsTip(title: string, rows: TipRow[]): Tip {
  return { title, notes: [], rows, table: null };
}

// The marks a snow chart draws for its readout, found by DATA_ROLE: the area
// that listens, the line and dot that follow the pointer, and the shapes that
// each stand for one item, numbered by HIT_INDEX.
export const READOUT_ROLE = {
  AREA: "readout-area",
  CROSS: "readout-cross",
  DOT: "readout-dot",
  HIT: "readout-hit",
} as const;
export const HIT_INDEX = "data-index";
