// The fixed sets of values the refresh writes into the published data, each
// read from the code that writes it (pipeline/src/pipeline/forecast.py). The
// data contract (dataContract.ts) allows only these, and the page names them
// from here, so a value outside a set is caught where the data is checked,
// not where it is drawn.

// A mountain level's period: the sun's day or night (forecast.py's periods_summit).
export const PERIOD_HALF = { DAY: "Day", NIGHT: "Night" } as const;
// A sno-park's or station's daily period: midnight to midnight, Pacific (periods_daily).
export const DAILY_PERIOD = "day";

// How a level's period falls, from the middle model's share of snow (precip_type).
export const PERIOD_TYPE = { SNOW: "snow", MIX: "mix", RAIN: "rain", NONE: "none" } as const;
export type PeriodType = (typeof PERIOD_TYPE)[keyof typeof PERIOD_TYPE];

// How far the models agree on a period (agreement): "single" when fewer than
// two models give a high temperature.
export const AGREEMENT = {
  SINGLE: "single",
  HIGH: "high",
  MEDIUM: "medium",
  LOW: "low",
} as const;

// The sixteen points a wind direction is named by (forecast.py's compass, and
// the page's own for the chart's wind arrows).
export const COMPASS_POINTS = [
  "N",
  "NNE",
  "NE",
  "ENE",
  "E",
  "ESE",
  "SE",
  "SSE",
  "S",
  "SSW",
  "SW",
  "WSW",
  "W",
  "WNW",
  "NW",
  "NNW",
] as const;

// The key of the Forest Service's Climbers Bivouac status in forecast.json's
// `access` (the mountain config's access key).
export const BIVOUAC_ACCESS_KEY = "bivouac";

// The Bivouac status's field for whether it is open, named here because the
// lint's naming rule wants a boolean type property to read as an assertion.
export const OPEN_FIELD = "open";
