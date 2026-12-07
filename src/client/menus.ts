// The sections in this season's order, and the two menus that follow it: the
// desktop list beside the page and the phone's bottom tabs with More. Both are
// marked by one scroll spy. The first bottom tab is the mountain the page is
// about, and opens the sheet of mountains (ADR-0020); the sheet itself is
// built with the page (MountainSheet.astro).

import { MORE_ICON, SWITCH_MOUNTAIN_ICON, tabIcon } from "../lib/icons";
import type { Mode, Section } from "../lib/seasonView";
import { SECTION_NAMES, SECTION_ORDER, sectionAnchor, SECTIONS } from "../lib/seasonView";
import type { SvgNode } from "../lib/svgNode";
import { byId, byIdOf, make, renderSvg, replaceChildren } from "./dom";

// Five tabs: the mountain, three sections, and More for the rest.
const MAIN_TABS = 3;
const MOUNTAIN_SHEET = "mountain-sheet";
const MORE_SHEET = "more-sheet";
const CURRENT = "aria-current";
const LOCATION = "location";
const SECTION_KEY = "data-k";
const TAB_CLASS =
  "relative flex h-16 flex-col items-center justify-center gap-1 text-[0.7rem] font-medium text-mute before:absolute before:inset-x-3 before:top-0 before:h-[3px] before:rounded-b-full hover:text-ink aria-[current]:font-semibold aria-[current]:text-cyan-dim aria-[current]:before:bg-cyan-dim";
const TOC_CLASS =
  "-ml-px block border-l-2 border-transparent py-1.5 pl-4 text-mute hover:border-line hover:text-ink aria-[current=location]:border-cyan-dim aria-[current=location]:font-semibold aria-[current=location]:text-ink";
const SHEET_LINK_CLASS =
  "flex items-center gap-3 border-b border-line py-3.5 text-base hover:text-cyan-dim aria-[current=location]:font-semibold aria-[current=location]:text-cyan-dim";

function sectionElement(section: Section): HTMLElement {
  return byId(sectionAnchor(section));
}

// Moves the sections into the season's order; a section not in it is hidden.
// The first sits close to the header; the rest get a rule above.
export function applyOrder(mode: Mode): void {
  const order = SECTION_ORDER[mode];
  const flow = byId("flow");
  for (const section of SECTIONS) sectionElement(section).hidden = !order.includes(section);
  order.forEach((section, index) => {
    const element = sectionElement(section);
    flow.appendChild(element);
    element.classList.toggle("border-t", index > 0);
    element.classList.toggle("pt-8", index === 0);
    element.classList.toggle("py-12", index > 0);
    element.classList.add("pb-12");
  });
  document.documentElement.dataset["mode"] = mode;
}

function sectionLink(
  section: Section,
  className: string,
  children: readonly (Node | string)[],
): HTMLAnchorElement {
  const anchor = make("a", className, children);
  anchor.href = `#${sectionAnchor(section)}`;
  anchor.setAttribute(SECTION_KEY, section);
  return anchor;
}

// A tab that opens a sheet, as the mountain tab and More do.
function sheetTab(icon: SvgNode, label: string, sheetId: string): HTMLButtonElement {
  const tab = make("button", `${TAB_CLASS} w-full`, [renderSvg(icon), make("span", "", [label])]);
  tab.type = "button";
  tab.setAttribute("aria-haspopup", "dialog");
  tab.setAttribute("aria-controls", sheetId);
  tab.addEventListener("click", () => {
    byIdOf(sheetId, HTMLDialogElement).showModal();
  });
  return tab;
}

// `mountainName` is the tab's short name for the page's mountain ("St. Helens").
export function renderMenus(mode: Mode, mountainName: string): void {
  const order = SECTION_ORDER[mode];
  replaceChildren(
    byId("toc"),
    order.map((section) =>
      make("li", "", [sectionLink(section, TOC_CLASS, [SECTION_NAMES[section].title])]),
    ),
  );
  const tabs = byId("tabs");
  const mountainTab = sheetTab(tabIcon(SWITCH_MOUNTAIN_ICON), mountainName, MOUNTAIN_SHEET);
  mountainTab.setAttribute("aria-label", `Mountains, on ${mountainName}`);
  const moreTab = sheetTab(tabIcon(MORE_ICON), "More", MORE_SHEET);
  moreTab.id = "more-tab";
  replaceChildren(tabs, [
    make("li", "", [mountainTab]),
    ...order
      .slice(0, MAIN_TABS)
      .map((section) =>
        make("li", "", [
          sectionLink(section, TAB_CLASS, [
            renderSvg(tabIcon(section)),
            make("span", "", [SECTION_NAMES[section].tab]),
          ]),
        ]),
      ),
    make("li", "", [moreTab]),
  ]);
  replaceChildren(
    byId("more-list-nav"),
    order.slice(MAIN_TABS).map((section) => {
      const here = make("span", "hidden text-sm font-medium", ["You're here"]);
      here.dataset["here"] = "";
      const link = sectionLink(section, SHEET_LINK_CLASS, [
        renderSvg(tabIcon(section)),
        make("span", "grow", [SECTION_NAMES[section].title]),
        here,
      ]);
      link.addEventListener("click", () => {
        byIdOf(MORE_SHEET, HTMLDialogElement).close();
      });
      return make("li", "", [link]);
    }),
  );
}

// The bottom sheets close from their Close button or a tap outside them.
export function wireSheets(): void {
  for (const id of [MORE_SHEET, MOUNTAIN_SHEET]) {
    const sheet = byIdOf(id, HTMLDialogElement);
    sheet.querySelector("[data-close]")?.addEventListener("click", () => {
      sheet.close();
    });
    sheet.addEventListener("click", (event) => {
      if (event.target === sheet) sheet.close();
    });
  }
}

function markCurrent(current: Section | null, mode: Mode): void {
  for (const link of document.querySelectorAll(`#toc a, #tabs a, #more-list-nav a`)) {
    const isCurrent = link.getAttribute(SECTION_KEY) === current;
    if (isCurrent) link.setAttribute(CURRENT, LOCATION);
    else link.removeAttribute(CURRENT);
    link.querySelector("[data-here]")?.classList.toggle("hidden", !isCurrent);
  }
  const isInMore = current !== null && SECTION_ORDER[mode].slice(MAIN_TABS).includes(current);
  const moreTab = byId("more-tab");
  if (isInMore) moreTab.setAttribute(CURRENT, "true");
  else moreTab.removeAttribute(CURRENT);
}

// The section whose top has passed a line a little under where a menu jump
// puts it, so a short section reached by its link is the one marked.
export function currentSection(mode: Mode): Section | null {
  const order = SECTION_ORDER[mode];
  const first = order[0];
  if (first === undefined) return null;
  const jump = Number.parseFloat(getComputedStyle(sectionElement(first)).scrollMarginTop) || 0;
  const line = Math.min(window.innerHeight * 0.3, jump + 120);
  let current: Section | null = null;
  for (const section of order) {
    if (sectionElement(section).getBoundingClientRect().top <= line) current = section;
  }
  return current;
}

export function spy(mode: Mode): void {
  markCurrent(currentSection(mode), mode);
}

// Room under the last section so it, like the others, can scroll to the top
// and be marked by the scroll spy.
export function fitLastSection(mode: Mode): void {
  const order = SECTION_ORDER[mode];
  for (const section of order) sectionElement(section).style.minHeight = "";
  const last = order.at(-1);
  if (last === undefined) return;
  const element = sectionElement(last);
  const footer = document.querySelector("footer");
  const below =
    (footer?.offsetHeight ?? 0) +
    Number.parseFloat(footer === null ? "0" : getComputedStyle(footer).marginTop) +
    Number.parseFloat(getComputedStyle(document.body).paddingBottom);
  const top = Number.parseFloat(getComputedStyle(element).scrollMarginTop) || 0;
  element.style.minHeight = `${String(Math.max(0, window.innerHeight - below - top))}px`;
}
