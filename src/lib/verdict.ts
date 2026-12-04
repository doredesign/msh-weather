// The verdict an estimate earns. The pipeline decides it from fixed thresholds
// (settings.VERDICT_THRESHOLD_IN, which the page states); the page only names it.

export const VERDICT = {
  GOOD: "good",
  FAIR: "fair",
  THIN: "thin",
  BARE: "bare",
  UNKNOWN: "unknown",
} as const;
export type Verdict = (typeof VERDICT)[keyof typeof VERDICT];

const VERDICTS: readonly string[] = Object.values(VERDICT);

export function toVerdict(raw: string): Verdict {
  return VERDICTS.includes(raw) ? (raw as Verdict) : VERDICT.UNKNOWN;
}

// The verdict as one short word or phrase, as the header shows it.
export const VERDICT_SHORT: Record<Verdict, string> = {
  [VERDICT.GOOD]: "Good",
  [VERDICT.FAIR]: "Fair",
  [VERDICT.THIN]: "Thin",
  [VERDICT.BARE]: "Not enough",
  [VERDICT.UNKNOWN]: "No data",
};

export const VERDICT_LABEL: Record<Verdict, string> = {
  [VERDICT.GOOD]: "Good",
  [VERDICT.FAIR]: "Fair",
  [VERDICT.THIN]: "Thin",
  [VERDICT.BARE]: "Not enough snow",
  [VERDICT.UNKNOWN]: "No data",
};
