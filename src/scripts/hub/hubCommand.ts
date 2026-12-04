// npm run hub -- lint                         check every record in docs/hub
// npm run hub -- q <register> [--field value]  list records matching fields
//
//   npm run hub -- q questions --status open --ask peter
//   npm run hub -- q decisions --topics hosting
//
// A list field matches when it contains the value; a text field when it equals it.

import { readdir, readFile } from "node:fs/promises";
import { join } from "node:path";

import { checkRecord, checkUniqueIds, type HubRecord, parseRecord } from "./hubRecord";
import { type Register, REGISTERS } from "./hubSchema";

const HUB_DIRECTORY = join("docs", "hub");
const MARKDOWN_EXTENSION = ".md";

const COMMAND = { LINT: "lint", QUERY: "q" } as const;

interface LoadedRegister {
  records: HubRecord[];
  // Files that could not be read as records at all, with the reason.
  unreadable: string[];
}

async function loadRegister(register: Register): Promise<LoadedRegister> {
  const directory = join(HUB_DIRECTORY, register);
  const files = (await readdir(directory))
    .filter((file) => file.endsWith(MARKDOWN_EXTENSION))
    .sort();
  const loaded: LoadedRegister = { records: [], unreadable: [] };
  for (const file of files) {
    const text = await readFile(join(directory, file), "utf8");
    try {
      loaded.records.push(parseRecord(register, file, text));
    } catch (error) {
      loaded.unreadable.push(
        `${register}/${file}: ${error instanceof Error ? error.message : String(error)}`,
      );
    }
  }
  return loaded;
}

async function lint(): Promise<number> {
  const loaded = await Promise.all(REGISTERS.map(loadRegister));
  const records = loaded.flatMap((register) => register.records);
  const problems = [
    ...loaded.flatMap((register) => register.unreadable),
    ...records.flatMap(checkRecord),
    ...checkUniqueIds(records),
  ];
  for (const problem of problems) {
    console.error(problem);
  }
  console.log(`${String(records.length)} records, ${String(problems.length)} problems`);
  return problems.length === 0 ? 0 : 1;
}

function matches(record: HubRecord, filters: Record<string, string>): boolean {
  return Object.entries(filters).every(([name, wanted]) => {
    const value = record.fields[name];
    return Array.isArray(value) ? value.includes(wanted) : value === wanted;
  });
}

function textField(record: HubRecord, name: string): string {
  const value = record.fields[name];
  return typeof value === "string" ? value : "";
}

function toFilters(tokens: readonly string[]): Record<string, string> {
  const filters: Record<string, string> = {};
  for (let index = 0; index < tokens.length; index += 2) {
    const name = tokens[index];
    const value = tokens[index + 1];
    if (name?.startsWith("--") !== true || value === undefined) {
      throw new Error(`Expected --field value pairs, got: ${tokens.join(" ")}`);
    }
    filters[name.slice(2)] = value;
  }
  return filters;
}

async function query(register: string | undefined, tokens: readonly string[]): Promise<number> {
  const known: readonly string[] = REGISTERS;
  if (register === undefined || !known.includes(register)) {
    throw new Error(`Name a register: ${REGISTERS.join(", ")}`);
  }
  const filters = toFilters(tokens);
  // Checked against REGISTERS just above.
  const { records: all, unreadable } = await loadRegister(register as Register);
  for (const problem of unreadable) {
    console.error(problem);
  }
  const records = all.filter((record) => matches(record, filters));
  for (const record of records) {
    const title = textField(record, "title") || textField(record, "summary");
    console.log(`${textField(record, "id")}  [${textField(record, "status")}]  ${title}`);
  }
  return 0;
}

async function main(): Promise<number> {
  const [command, register, ...pairs] = process.argv.slice(2);
  if (command === COMMAND.LINT) {
    return await lint();
  }
  if (command === COMMAND.QUERY) {
    return await query(register, pairs);
  }
  throw new Error(
    `Usage: npm run hub -- ${COMMAND.LINT} | ${COMMAND.QUERY} <register> [--field value]`,
  );
}

main()
  .then((code) => {
    process.exitCode = code;
  })
  .catch((error: unknown) => {
    console.error(error instanceof Error ? error.message : error);
    process.exitCode = 1;
  });
