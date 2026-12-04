// A chart as plain data: the pure chart code returns a tree of these, and the
// browser script (src/client/dom.ts) turns it into SVG elements with
// createElementNS and textContent. Text is always text, never markup.

export type SvgAttributes = Record<string, string | number>;

export interface SvgNode {
  tag: string;
  attrs: SvgAttributes;
  text?: string;
  children: SvgNode[];
}

export function svg(tag: string, attrs: SvgAttributes, children: SvgNode[] = []): SvgNode {
  return { tag, attrs, children };
}

export function svgText(attrs: SvgAttributes, text: string): SvgNode {
  return { tag: "text", attrs, text, children: [] };
}

// A point list as an SVG path, "M x,y L x,y ...".
export function linePath(points: readonly (readonly [number, number])[]): string {
  return points
    .map(([x, y], index) => `${index === 0 ? "M" : "L"}${String(round(x))},${String(round(y))}`)
    .join("");
}

// A closed band between an upper and a lower edge that share their x values.
export function bandPath(
  upper: readonly (readonly [number, number])[],
  lower: readonly (readonly [number, number])[],
): string {
  return `${linePath([...upper, ...[...lower].reverse()])}Z`;
}

export function round(value: number): number {
  return Math.round(value * 100) / 100;
}

// Every node in a tree, depth first, for tests and lookups.
export function flatten(node: SvgNode): SvgNode[] {
  return [node, ...node.children.flatMap(flatten)];
}

export const DATA_ROLE = "data-role";
