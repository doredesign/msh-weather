// Building the page from code, safely: elements from createElement and
// createElementNS, words through textContent. Nothing here parses markup, so
// text from another site (a forecaster's note, a park report) stays text.

import type { SvgNode } from "../lib/svgNode";

const SVG_NAMESPACE = "http://www.w3.org/2000/svg";

export function byId(id: string): HTMLElement {
  const element = document.getElementById(id);
  if (element === null) throw new Error(`The page has no element #${id}`);
  return element;
}

// An element that must be of one kind, checked rather than assumed.
export function byIdOf<T extends HTMLElement>(id: string, kind: new () => T): T {
  const element = byId(id);
  if (!(element instanceof kind)) throw new Error(`#${id} is not a ${kind.name}`);
  return element;
}

type Child = Node | string;

export function make<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className = "",
  children: readonly Child[] = [],
): HTMLElementTagNameMap[K] {
  const element = document.createElement(tag);
  if (className !== "") element.className = className;
  element.append(...children);
  return element;
}

export function externalLink(href: string, text: string, className: string): HTMLAnchorElement {
  const anchor = make("a", className, [text]);
  anchor.href = href;
  anchor.target = "_blank";
  anchor.rel = "noopener";
  return anchor;
}

export function replaceChildren(host: Element, children: readonly Child[]): void {
  host.replaceChildren(...children);
}

export function renderSvg(node: SvgNode): SVGElement {
  const element = document.createElementNS(SVG_NAMESPACE, node.tag);
  for (const [name, value] of Object.entries(node.attrs)) {
    element.setAttribute(name, String(value));
  }
  if (node.text !== undefined) element.textContent = node.text;
  for (const child of node.children) element.appendChild(renderSvg(child));
  return element;
}

export function setPressed(element: Element, isPressed: boolean): void {
  element.setAttribute("aria-pressed", String(isPressed));
}

// Redraws a chart whenever its box changes width; returns a redraw for data changes.
export function whenWidthChanges(host: HTMLElement, draw: (width: number) => void): () => void {
  let lastWidth = 0;
  // The redraw waits for the next frame: drawing inside the observer's own
  // callback changed other observed boxes in the same frame, which WebKit
  // reports as a page error ("ResizeObserver loop completed with undelivered
  // notifications", seen on Mount Adams' page at iPad width, 2026-12-07).
  const observer = new ResizeObserver(() => {
    requestAnimationFrame(() => {
      const width = Math.round(host.clientWidth);
      if (width > 0 && width !== lastWidth) {
        lastWidth = width;
        draw(width);
      }
    });
  });
  observer.observe(host);
  return () => {
    lastWidth = Math.round(host.clientWidth);
    draw(lastWidth > 0 ? lastWidth : 320);
  };
}

export const LINK_CLASS = "underline decoration-line underline-offset-3 hover:decoration-cyan-dim";

// One button in a pill switch (the sno-park switch, the snow depth chart's range).
export const PILL_CLASS =
  "rounded-full px-3.5 py-1.5 whitespace-nowrap text-mute hover:text-ink aria-pressed:bg-ink aria-pressed:text-sheet";
