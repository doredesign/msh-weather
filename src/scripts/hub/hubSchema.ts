// The project record's registers and the fields each record must carry. The
// one home of the record's enums: the lint reads them from here, and
// docs/hub/README.md describes them. See docs/hub/README.md for how the record
// is written.

export const REGISTER = {
  DECISIONS: "decisions",
  QUESTIONS: "questions",
  RISKS: "risks",
  SESSIONS: "sessions",
} as const;
export type Register = (typeof REGISTER)[keyof typeof REGISTER];

export const REGISTERS: readonly Register[] = Object.values(REGISTER);

export const FIELD_KIND = {
  TEXT: "text",
  DATE: "date",
  LIST: "list",
  NUMBER: "number",
} as const;
export type FieldKind = (typeof FIELD_KIND)[keyof typeof FIELD_KIND];

export interface FieldRule {
  kind: FieldKind;
  isRequired: boolean;
  // For text fields with a closed set of values.
  allowed?: readonly string[];
}

export const DECISION_STATUS = ["proposed", "accepted", "superseded", "rejected"] as const;
export const QUESTION_STATUS = ["open", "answered", "dropped"] as const;
export const QUESTION_ANSWERED = "answered";
export const RISK_STATUS = ["open", "mitigating", "realized", "closed"] as const;
export const RISK_LEVEL = ["low", "medium", "high"] as const;

const required = (kind: FieldKind, allowed?: readonly string[]): FieldRule =>
  allowed === undefined ? { kind, isRequired: true } : { kind, isRequired: true, allowed };
const optional = (kind: FieldKind): FieldRule => ({ kind, isRequired: false });

// Record ids by register, and the file name each must start with.
export const ID_PATTERN: Record<Register, RegExp> = {
  [REGISTER.DECISIONS]: /^ADR-\d{4}$/,
  [REGISTER.QUESTIONS]: /^Q-\d{4}$/,
  [REGISTER.RISKS]: /^R-\d{4}$/,
  [REGISTER.SESSIONS]: /^\d{4}-\d{2}-\d{2}-\d{2}$/,
};

export const FIELDS: Record<Register, Record<string, FieldRule>> = {
  [REGISTER.DECISIONS]: {
    id: required(FIELD_KIND.TEXT),
    title: required(FIELD_KIND.TEXT),
    status: required(FIELD_KIND.TEXT, DECISION_STATUS),
    date: required(FIELD_KIND.DATE),
    "decision-makers": required(FIELD_KIND.LIST),
    topics: required(FIELD_KIND.LIST),
    supersedes: optional(FIELD_KIND.TEXT),
    "superseded-by": optional(FIELD_KIND.TEXT),
  },
  [REGISTER.QUESTIONS]: {
    id: required(FIELD_KIND.TEXT),
    title: required(FIELD_KIND.TEXT),
    status: required(FIELD_KIND.TEXT, QUESTION_STATUS),
    ask: required(FIELD_KIND.LIST),
    raised: required(FIELD_KIND.DATE),
    topics: required(FIELD_KIND.LIST),
    answered: optional(FIELD_KIND.DATE),
    answer: optional(FIELD_KIND.TEXT),
  },
  [REGISTER.RISKS]: {
    id: required(FIELD_KIND.TEXT),
    title: required(FIELD_KIND.TEXT),
    status: required(FIELD_KIND.TEXT, RISK_STATUS),
    likelihood: required(FIELD_KIND.TEXT, RISK_LEVEL),
    impact: required(FIELD_KIND.TEXT, RISK_LEVEL),
    topics: required(FIELD_KIND.LIST),
    mitigation: required(FIELD_KIND.TEXT),
  },
  [REGISTER.SESSIONS]: {
    id: required(FIELD_KIND.TEXT),
    date: required(FIELD_KIND.DATE),
    summary: required(FIELD_KIND.TEXT),
    hours: optional(FIELD_KIND.NUMBER),
    decisions: required(FIELD_KIND.LIST),
    "questions-opened": required(FIELD_KIND.LIST),
    "questions-closed": required(FIELD_KIND.LIST),
    risks: required(FIELD_KIND.LIST),
  },
};
