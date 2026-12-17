// The main page's two header readouts (plan 05). The first is the season's
// anchor and stays put: Marble Mountain's depth in winter; the Climbers
// Bivouac while it is news, otherwise the summit wind, in climbing season.
// The second is the most pressing condition, by fixed rules tried in priority
// order (safety first, then the good news); when none applies, the season's
// quiet default. Every threshold is in READOUT_RULE (settings.ts).

import type { BivouacStatus } from "./bivouac";
import { bivouacStatus } from "./bivouac";
import { PERIOD_TYPE } from "./contractValues";
import type {
  BivouacAccess,
  DatedValue,
  EstimatePart,
  ForecastPart,
  LevelPeriod,
  MountainLevel,
  ParkModelDay,
} from "./dataShapes";
import { estimateMark } from "./estimateBasis";
import { DASH, DATE_STYLE, formatDate, formatNumber, formatSnow, sum } from "./format";
import type { NextDay } from "./mountain";
import { levelById, nextDay, rainSpread, TRACE_IN } from "./mountain";
import { parkShortName } from "./pageText";
import type { Mode, ParkReadoutInput, Readout } from "./seasonView";
import { MODE, parkReadout, snowComingInches, snowComingReadout } from "./seasonView";
import { LEVEL, MAIN_PARK, MAIN_PARK_LEVEL, READOUT_RULE as RULE } from "./settings";
import { toVerdict } from "./verdict";

// What the rules look at, worked out from this run's data.
export interface Conditions {
  park: ParkReadoutInput;
  // The estimate's daily series at the sno-park, oldest first.
  series: readonly DatedValue[];
  parkDays: readonly ParkModelDay[];
  // The weather at the sno-park's elevation, by half day.
  parkLevel: MountainLevel;
  summit: NextDay;
  summitElevFt: number;
  bivouac: BivouacStatus | null;
  today: string;
}

interface Rain {
  inches: number;
  // The first day with rain, or null when there is none.
  date: string | null;
}

const isWet = (period: LevelPeriod): boolean =>
  period.type === PERIOD_TYPE.RAIN || period.type === PERIOD_TYPE.MIX;

// Rain at the sno-park over the next RAIN_DAYS days: the middle of the models'
// rain in each wet half day.
export function rainAhead(level: MountainLevel, today: string): Rain {
  const periods = level.periods
    .filter((period) => period.date >= today)
    .slice(0, RULE.RAIN_DAYS * 2)
    .filter(isWet)
    .map((period) => ({ date: period.date, inches: rainSpread(period).mid }));
  const first = periods.find((period) => period.inches >= RULE.RAIN_DAY_IN);
  return { inches: sum(periods.map((period) => period.inches)), date: first?.date ?? null };
}

// How much the estimate rose over the last FRESH_SNOW_DAYS days.
export function freshSnow(series: readonly DatedValue[]): number {
  const last = series.at(-1);
  const before = series.at(-1 - RULE.FRESH_SNOW_DAYS);
  if (last === undefined || before === undefined) return 0;
  return Math.max(0, last[1] - before[1]);
}

type Rule = (conditions: Conditions) => Readout | null;

const wordedDay = (date: string, today: string): string =>
  date === today ? "Today" : formatDate(date, DATE_STYLE.WEEKDAY_LONG);

const rainOnSnow: Rule = (conditions) => {
  const rain = rainAhead(conditions.parkLevel, conditions.today);
  if (rain.inches < RULE.RAIN_IN || rain.date === null) return null;
  if ((conditions.park.now ?? 0) < RULE.SNOW_ON_GROUND_IN) return null;
  return {
    name: `Rain at ${conditions.park.shortName}`,
    big: rain.inches.toFixed(1),
    unit: "in",
    note: `${wordedDay(rain.date, conditions.today)}, on the snow`,
    isLoud: true,
    mark: null,
  };
};

const summitWindReadout = (summit: NextDay, isLoud: boolean): Readout => ({
  name: "Summit wind",
  big: summit.wind === null ? DASH : String(summit.wind),
  unit: "mph",
  note: "Next 24 hours",
  isLoud,
  mark: null,
});

const highWind: Rule = (conditions) =>
  (conditions.summit.wind ?? 0) >= RULE.HIGH_WIND_MPH
    ? summitWindReadout(conditions.summit, true)
    : null;

const bigSnow: Rule = (conditions) => {
  if (snowComingInches(conditions.parkDays, conditions.today) < RULE.BIG_SNOW_IN) return null;
  return { ...snowComingReadout(conditions.parkDays, conditions.today), isLoud: true };
};

const freshSnowRule: Rule = (conditions) => {
  const rise = freshSnow(conditions.series);
  if (rise < RULE.FRESH_SNOW_IN) return null;
  return {
    name: "New snow",
    big: formatSnow(rise),
    unit: "in",
    note: `Last ${String(RULE.FRESH_SNOW_DAYS)} days at ${conditions.park.shortName}`,
    isLoud: true,
    mark: null,
  };
};

const roundedFeet = (feet: number): string => formatNumber(Math.round(feet / 100) * 100);

const warmUp: Rule = (conditions) => {
  const freezing = conditions.summit.freezing;
  if (freezing === null || freezing < conditions.summitElevFt) return null;
  return {
    name: "Freezing level",
    big: roundedFeet(freezing),
    unit: "ft",
    note: "Above the summit, next 24 hours",
    isLoud: true,
    mark: null,
  };
};

const stormUpHigh: Rule = ({ summit }) => {
  if (summit.snow >= RULE.STORM_SNOW_IN) {
    return {
      name: "New snow up top",
      big: formatSnow(summit.snow),
      unit: "in",
      note: "Next 24 hours",
      isLoud: true,
      mark: null,
    };
  }
  if (summit.rain >= RULE.STORM_RAIN_IN) {
    return {
      name: "Rain up top",
      big: summit.rain.toFixed(1),
      unit: "in",
      note: "Next 24 hours",
      isLoud: true,
      mark: null,
    };
  }
  return null;
};

const summitWindow: Rule = ({ summit }) => {
  const isDry = summit.snow < RULE.STORM_SNOW_IN && summit.rain < RULE.STORM_RAIN_IN;
  if (!isDry || summit.wind === null || summit.wind >= RULE.CALM_WIND_MPH) return null;
  return {
    name: "Summit",
    big: "Dry",
    unit: null,
    note: `Wind to ${String(summit.wind)} mph, next 24 hours`,
    isLoud: false,
    mark: null,
  };
};

const freezingLevel = ({ summit }: Conditions): Readout => ({
  name: "Freezing level",
  big: summit.freezing === null ? DASH : roundedFeet(summit.freezing),
  unit: "ft",
  note:
    summit.snow >= TRACE_IN
      ? `${formatSnow(summit.snow)} in new snow up top`
      : "No new snow up top",
  isLoud: false,
  mark: null,
});

const bivouacReadout = (bivouac: BivouacStatus): Readout => ({
  name: "Climbers Bivouac",
  big: bivouac.isOpen ? "Open" : "Closed",
  unit: null,
  note: bivouac.since === null ? "Forest Service" : `Since ${bivouac.since}`,
  isLoud: true,
  mark: null,
});

const firstThatApplies = (rules: readonly Rule[], conditions: Conditions): Readout | null => {
  for (const rule of rules) {
    const readout = rule(conditions);
    if (readout !== null) return readout;
  }
  return null;
};

// Winter: rain on the snow, high wind, big snow coming, fresh snow, a warm-up.
export const WINTER_RULES: readonly Rule[] = [rainOnSnow, highWind, bigSnow, freshSnowRule, warmUp];
// Climbing season, beside the summit wind: weather up high, a warm-up, a calm dry day.
export const CLIMBING_RULES: readonly Rule[] = [stormUpHigh, warmUp, summitWindow];

export function pickReadouts(mode: Mode, conditions: Conditions): [Readout, Readout] {
  if (mode === MODE.WINTER) {
    return [
      parkReadout(conditions.park),
      firstThatApplies(WINTER_RULES, conditions) ??
        snowComingReadout(conditions.parkDays, conditions.today),
    ];
  }
  const { bivouac, summit } = conditions;
  if (bivouac?.isNews === true) {
    return [
      bivouacReadout(bivouac),
      firstThatApplies([highWind, ...CLIMBING_RULES], conditions) ??
        summitWindReadout(summit, false),
    ];
  }
  return [
    summitWindReadout(summit, (summit.wind ?? 0) >= RULE.HIGH_WIND_MPH),
    firstThatApplies(CLIMBING_RULES, conditions) ?? freezingLevel(conditions),
  ];
}

// What the rules read: the estimate, the forecast and the Bivouac status
// (null when the page has no Bivouac part).
export interface ConditionsSource {
  estimate: EstimatePart;
  forecast: ForecastPart;
  bivouac: BivouacAccess | null;
}

// The conditions at the main page's sno-park and on the mountain, from this run's data.
export function readConditions(source: ConditionsSource, today: string): Conditions {
  const { forecast, bivouac: access } = source;
  const estimate = source.estimate.parks[MAIN_PARK];
  const summit = levelById(forecast, LEVEL.SUMMIT);
  return {
    park: {
      shortName: parkShortName(estimate),
      now: estimate.now,
      verdict: toVerdict(estimate.verdict),
      mark: estimateMark(estimate),
    },
    series: estimate.series,
    parkDays: forecast.parks[MAIN_PARK].days,
    parkLevel: levelById(forecast, MAIN_PARK_LEVEL),
    summit: nextDay(summit),
    summitElevFt: summit.elev_ft,
    bivouac: access === null ? null : bivouacStatus(access, today),
    today,
  };
}
