// Chart colors, as the theme's CSS variables (src/styles/global.css, @theme),
// so every color on the page has one home. The charts are SVG, so they name
// the variable rather than a Tailwind class.

const token = (name: string): string => `var(--color-${name})`;

export const CHART_COLOR = {
  INK: token("ink"),
  INK_SOFT: token("ink-soft"),
  MUTE: token("mute"),
  GRID: token("grid"),
  LINE: token("line"),
  SHEET: token("sheet"),
  NIGHT_SHADE: token("night-shade"),
  SERIES: token("cyan-dim"),
  BAND: token("cyan-band"),
  FREEZING: token("freezing"),
  FREEZING_BAND: token("freezing-band"),
  PAST_BAND: token("past-band"),
  MEDIAN: token("median"),
  TODAY: token("today"),
  THRESHOLD: token("rose"),
  THRESHOLD_TEXT: token("rose-dim"),
  PAST_BAR: token("past-bar"),
  NOW_BAR: token("rose-dim"),
  PEAK_TOP: token("peak-top"),
  PEAK_FOOT: token("peak-foot"),
  // The precipitation panel stays dark, as on the old page, in the header's night indigo.
  PRECIP_BACKGROUND: token("night"),
  PRECIP_NIGHT: token("precip-night"),
  PRECIP_GRID: token("precip-grid"),
  PRECIP_TEXT: token("precip-text"),
  PRECIP_SELECTED: token("precip-selected"),
  PRECIP_SNOW: token("precip-snow"),
  PRECIP_MIX: token("precip-mix"),
  PRECIP_RAIN: token("precip-rain"),
  PRECIP_RAIN_TEXT: token("precip-rain-text"),
  SUN: token("sun"),
  SUN_RAY: token("sun-ray"),
  RAIN: token("rain"),
} as const;
