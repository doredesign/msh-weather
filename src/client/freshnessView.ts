// Saying when (plan 11, stage F; the words are src/lib/freshness.ts): the
// header's one line, the words under the mountain (or atop a sno-park's own
// page) while a part is held back, and each section's quiet tag. And, for a
// section that cannot draw a part it needs, the short line in its place.

import {
  freshLine,
  heldNote,
  partFreshness,
  problemLine,
  SECTION_NEEDS,
  sectionStamp,
  STAMP_ATTRIBUTE,
} from "../lib/freshness";
import type { PageParts, UnreadPart } from "../lib/pageParts";
import { partTimes, unreadAmong } from "../lib/pageParts";
import type { Section } from "../lib/seasonView";
import { sectionAnchor, SECTIONS } from "../lib/seasonView";
import { byId, make } from "./dom";

const HELD_NOTE_ID = "held-note";

function stampOf(section: HTMLElement): HTMLElement | null {
  return section.querySelector<HTMLElement>(`[${STAMP_ATTRIBUTE}]`);
}

export function renderFreshness(parts: PageParts, now: Date): void {
  const freshness = partFreshness(partTimes(parts));
  byId("fresh").textContent = freshLine(freshness, now);
  const note = byId(HELD_NOTE_ID);
  const words = heldNote(freshness, now);
  note.textContent = words ?? "";
  note.hidden = words === null;
  for (const section of SECTIONS) {
    const element = document.getElementById(sectionAnchor(section));
    const stamp = element === null ? null : stampOf(element);
    if (stamp === null) continue;
    const text = sectionStamp(freshness, section);
    stamp.textContent = text ?? "";
    stamp.hidden = text === null;
  }
}

const PROBLEM_LINE = "mt-4 max-w-3xl leading-relaxed text-mute";

// A section that cannot draw: everything under its heading gives way to one
// line for each distinct reason, and its tag goes, since nothing it dates shows.
export function showSectionProblem(section: Section, unread: readonly UnreadPart[]): void {
  const element = byId(sectionAnchor(section));
  const heading = element.querySelector("h2");
  for (const child of element.children) {
    if (child instanceof HTMLElement && (heading === null || !child.contains(heading))) {
      child.hidden = true;
    }
  }
  const stamp = stampOf(element);
  if (stamp !== null) stamp.hidden = true;
  const lines = [...new Set(unread.map(problemLine))];
  element.append(...lines.map((line) => make("p", PROBLEM_LINE, [line])));
}

// A part the section can do without, read wrong: the line, and the rest stays.
export function addSectionNote(section: Section, unread: UnreadPart): void {
  byId(sectionAnchor(section)).append(make("p", PROBLEM_LINE, [problemLine(unread)]));
}

// Every section on this page that is missing a part it needs.
export function showUnreadSections(parts: PageParts, sections: readonly Section[]): void {
  for (const section of sections) {
    const unread = unreadAmong(parts, SECTION_NEEDS[section]);
    if (unread.length > 0) showSectionProblem(section, unread);
  }
}
