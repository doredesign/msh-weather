// The page's one way of checking fetched data: parse it with its schema from
// the data contract (dataContract.ts), and fail loudly naming every field
// that does not fit, with its path and the value found there.

import * as z from "zod/mini";

// zod's issue codes, as it names them.
const ISSUE = {
  INVALID_TYPE: "invalid_type",
  INVALID_VALUE: "invalid_value",
  TOO_SMALL: "too_small",
  TOO_BIG: "too_big",
  INVALID_FORMAT: "invalid_format",
  INVALID_UNION: "invalid_union",
  UNRECOGNIZED_KEYS: "unrecognized_keys",
} as const;
// A message lists at most this many mismatches, then how many more there were.
const MAX_LISTED = 8;
const MAX_VALUE_CHARS = 80;

// "parks.marble.err", "mountain.levels[2].periods[0].tmax".
export function issuePath(path: readonly PropertyKey[]): string {
  const text = path
    .map((step) => (typeof step === "number" ? `[${String(step)}]` : `.${String(step)}`))
    .join("")
    .replace(/^\./, "");
  return text === "" ? "the file" : text;
}

function shown(value: unknown): string {
  if (value === undefined) return "nothing";
  const text = JSON.stringify(value);
  return text.length > MAX_VALUE_CHARS ? `${text.slice(0, MAX_VALUE_CHARS)}...` : text;
}

function expectation(issue: z.core.$ZodIssue): string {
  switch (issue.code) {
    case ISSUE.INVALID_TYPE:
      return `expected ${issue.expected}`;
    case ISSUE.INVALID_VALUE:
      return `expected one of ${issue.values.map((value) => shown(value)).join(", ")}`;
    case ISSUE.TOO_SMALL:
      return `expected at least ${String(issue.minimum)}`;
    case ISSUE.TOO_BIG:
      return `expected at most ${String(issue.maximum)}`;
    case ISSUE.INVALID_FORMAT:
      return `expected the format ${issue.pattern ?? issue.format}`;
    case ISSUE.INVALID_UNION:
      return "matches none of the allowed shapes";
    case ISSUE.UNRECOGNIZED_KEYS:
      return `expected no keys but the contract's, found ${issue.keys.join(", ")}`;
    default:
      return `failed the check ${issue.code}`;
  }
}

export function describeIssue(issue: z.core.$ZodIssue): string {
  if (issue.code === ISSUE.INVALID_TYPE && issue.input === undefined) {
    return `${issuePath(issue.path)}: missing`;
  }
  return `${issuePath(issue.path)}: ${expectation(issue)}, got ${shown(issue.input)}`;
}

// The fetched file, checked and typed by its schema; throws naming the file
// and each field that does not fit.
export function parseContract<Schema extends z.ZodMiniType>(
  schema: Schema,
  raw: unknown,
  file: string,
): z.output<Schema> {
  const result = z.safeParse(schema, raw, { reportInput: true });
  if (result.success) return result.data;
  const issues = result.error.issues;
  const listed = issues.slice(0, MAX_LISTED).map(describeIssue);
  const more = issues.length > MAX_LISTED ? [`and ${String(issues.length - MAX_LISTED)} more`] : [];
  throw new Error(`Reading ${file}: ${[...listed, ...more].join("; ")}`);
}
