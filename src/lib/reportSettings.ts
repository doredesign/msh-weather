// Reported depths (plan 09): a depth at the sno-park that the Forest Service
// or the Mount St. Helens Institute writes on its page, which the pipeline
// reads and may start the estimate from. In a module of their own because
// settings.ts is at its length limit. The names below are the pipeline's
// field values in data.json (parks.<key>.basis and reported_depths).

// Which way the shown number was worked out.
export const ESTIMATE_WAY = { REPORT: "report", FORMULA: "formula" } as const;
export type EstimateWay = (typeof ESTIMATE_WAY)[keyof typeof ESTIMATE_WAY];

// Whether a report was used, and if not, why.
export const REPORT_STATUS = {
  USED: "used",
  // A newer usable report won.
  OLDER: "older",
  TOO_OLD: "too_old",
  // No formula value on the report's day to carry it forward from.
  NO_FORMULA: "no_formula",
  // The formula moved REPORT_MAX_CHANGE_IN or more since the report.
  CHANGED: "changed",
} as const;
export type ReportStatus = (typeof REPORT_STATUS)[keyof typeof REPORT_STATUS];

export const REPORT_SOURCE = { FOREST_SERVICE: "forest_service", MSHI: "mshi" } as const;
export type ReportSource = (typeof REPORT_SOURCE)[keyof typeof REPORT_SOURCE];

// How each source is named on the page.
export const REPORT_SOURCE_NAME: Record<ReportSource, string> = {
  [REPORT_SOURCE.FOREST_SERVICE]: "Forest Service",
  [REPORT_SOURCE.MSHI]: "Mount St. Helens Institute",
};

// The pipeline's rule (REPORT_MAX_AGE_DAYS and REPORT_MAX_CHANGE_IN in
// pipeline/src/pipeline/settings.py), repeated here only for the page's words
// about it.
export const REPORT_MAX_AGE_WORDS = "a week";
export const REPORT_MAX_CHANGE_IN = 6;
