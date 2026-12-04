// Reads a record file (YAML frontmatter between --- lines, then Markdown) and
// checks it against its register's rules. Pure: file contents in, problems out.

import { parse as parseYaml } from "yaml";

import {
  FIELD_KIND,
  type FieldRule,
  FIELDS,
  ID_PATTERN,
  QUESTION_ANSWERED,
  REGISTER,
  type Register,
} from "./hubSchema";

export interface HubRecord {
  register: Register;
  fileName: string;
  fields: Record<string, unknown>;
  body: string;
}

const FRONTMATTER = /^---\n([\s\S]*?)\n---\n?([\s\S]*)$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

export function parseRecord(register: Register, fileName: string, text: string): HubRecord {
  const match = FRONTMATTER.exec(text);
  if (match === null) {
    throw new Error(`${fileName}: no frontmatter between --- lines at the top`);
  }
  const parsed: unknown = parseYaml(match[1] ?? "", { schema: "failsafe" });
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
    throw new Error(`${fileName}: frontmatter is not a mapping of fields`);
  }
  // Checked to be a non-null, non-array object just above.
  return { register, fileName, fields: parsed as Record<string, unknown>, body: match[2] ?? "" };
}

function checkText(name: string, value: unknown, rule: FieldRule): string | null {
  if (typeof value !== "string" || value.trim().length === 0) {
    return `${name} must be non-empty text`;
  }
  return rule.allowed === undefined || rule.allowed.includes(value)
    ? null
    : `${name} is "${value}", expected one of ${rule.allowed.join(", ")}`;
}

function checkField(name: string, value: unknown, rule: FieldRule): string | null {
  switch (rule.kind) {
    case FIELD_KIND.LIST:
      return Array.isArray(value) ? null : `${name} must be a list, e.g. [a, b] or []`;
    case FIELD_KIND.DATE:
      return typeof value === "string" && ISO_DATE.test(value)
        ? null
        : `${name} must be a date, YYYY-MM-DD`;
    case FIELD_KIND.NUMBER:
      return typeof value === "string" && !Number.isNaN(Number(value))
        ? null
        : `${name} must be a number`;
    case FIELD_KIND.TEXT:
      return checkText(name, value, rule);
  }
}

function checkFields(record: HubRecord): string[] {
  const rules = FIELDS[record.register];
  const problems: string[] = [];
  for (const [name, rule] of Object.entries(rules)) {
    const value = record.fields[name];
    if (value === undefined || value === null) {
      if (rule.isRequired) {
        problems.push(`missing required field ${name}`);
      }
      continue;
    }
    const problem = checkField(name, value, rule);
    if (problem !== null) {
      problems.push(problem);
    }
  }
  for (const name of Object.keys(record.fields)) {
    if (!(name in rules)) {
      problems.push(`unknown field ${name}`);
    }
  }
  return problems;
}

function checkIdentity(record: HubRecord): string[] {
  const id = record.fields["id"];
  if (typeof id !== "string") {
    return [];
  }
  const problems: string[] = [];
  if (!ID_PATTERN[record.register].test(id)) {
    problems.push(`id ${id} does not match the ${record.register} pattern`);
  }
  if (!record.fileName.startsWith(id)) {
    problems.push(`file name must start with its id ${id}`);
  }
  return problems;
}

function checkAnswered(record: HubRecord): string[] {
  const isAnswered =
    record.register === REGISTER.QUESTIONS && record.fields["status"] === QUESTION_ANSWERED;
  if (!isAnswered) {
    return [];
  }
  const hasAnswer =
    typeof record.fields["answer"] === "string" && typeof record.fields["answered"] === "string";
  return hasAnswer ? [] : ["an answered question needs both answer and answered (the date)"];
}

export function checkRecord(record: HubRecord): string[] {
  return [...checkFields(record), ...checkIdentity(record), ...checkAnswered(record)].map(
    (problem) => `${record.register}/${record.fileName}: ${problem}`,
  );
}

// Ids must be unique across the whole record.
export function checkUniqueIds(records: readonly HubRecord[]): string[] {
  const seen = new Map<string, string>();
  const problems: string[] = [];
  for (const record of records) {
    const id = record.fields["id"];
    if (typeof id !== "string") {
      continue;
    }
    const earlier = seen.get(id);
    if (earlier !== undefined) {
      problems.push(`${record.register}/${record.fileName}: id ${id} is also used by ${earlier}`);
    }
    seen.set(id, `${record.register}/${record.fileName}`);
  }
  return problems;
}
