import { describe, expect, it } from "vitest";

import { checkRecord, checkUniqueIds, parseRecord } from "./hubRecord";
import { REGISTER } from "./hubSchema";

const QUESTION = `---
id: Q-0001
title: How does fresh data reach the Worker?
status: open
ask: [peter]
raised: 2026-09-29
topics: [hosting]
---

Body text.
`;

describe("hub records", () => {
  it("accepts a well formed record", () => {
    const record = parseRecord(REGISTER.QUESTIONS, "Q-0001-data-delivery.md", QUESTION);
    expect(checkRecord(record)).toEqual([]);
    expect(record.body.trim()).toBe("Body text.");
  });

  it("names missing, unknown and badly typed fields", () => {
    const text = QUESTION.replace("status: open", "status: pondering")
      .replace("ask: [peter]", "ask: peter")
      .replace("raised: 2026-09-29", "raised: yesterday")
      .replace("topics: [hosting]\n", "color: blue\n");
    const problems = checkRecord(parseRecord(REGISTER.QUESTIONS, "Q-0001-data-delivery.md", text));
    expect(problems).toEqual([
      'questions/Q-0001-data-delivery.md: status is "pondering", expected one of open, answered, dropped',
      "questions/Q-0001-data-delivery.md: ask must be a list, e.g. [a, b] or []",
      "questions/Q-0001-data-delivery.md: raised must be a date, YYYY-MM-DD",
      "questions/Q-0001-data-delivery.md: missing required field topics",
      "questions/Q-0001-data-delivery.md: unknown field color",
    ]);
  });

  it("requires the answer and its date once a question is answered", () => {
    const text = QUESTION.replace("status: open", "status: answered");
    expect(checkRecord(parseRecord(REGISTER.QUESTIONS, "Q-0001-data-delivery.md", text))).toEqual([
      "questions/Q-0001-data-delivery.md: an answered question needs both answer and answered (the date)",
    ]);
  });

  it("checks the id pattern and that the file name starts with it", () => {
    const problems = checkRecord(
      parseRecord(REGISTER.QUESTIONS, "data-delivery.md", QUESTION.replace("Q-0001", "Q-1")),
    );
    expect(problems).toEqual([
      "questions/data-delivery.md: id Q-1 does not match the questions pattern",
      "questions/data-delivery.md: file name must start with its id Q-1",
    ]);
  });

  it("refuses a file without frontmatter", () => {
    expect(() => parseRecord(REGISTER.RISKS, "R-0001.md", "# no frontmatter")).toThrow(
      /no frontmatter/,
    );
  });

  it("finds ids used twice across the record", () => {
    const first = parseRecord(REGISTER.QUESTIONS, "Q-0001-a.md", QUESTION);
    const second = parseRecord(REGISTER.QUESTIONS, "Q-0001-b.md", QUESTION);
    expect(checkUniqueIds([first, second])).toEqual([
      "questions/Q-0001-b.md: id Q-0001 is also used by questions/Q-0001-a.md",
    ]);
  });
});
