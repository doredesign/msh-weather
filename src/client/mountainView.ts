// Weather on the mountain, around the chart: the Bivouac callout while it is
// news, the skyline picker and its level rows, the freezing level, the base
// line, the chart's heading and key, and the model runs.

import type { BivouacStatus } from "../lib/bivouac";
import { bivouacStatus } from "../lib/bivouac";
import type { MountainLevel } from "../lib/dataShapes";
import { formatNumber } from "../lib/format";
import {
  accessStatus,
  chartHeading,
  freezingText,
  levelById,
  levelTitle,
  newSnowText,
  nextDay,
  otherBase,
  PERIOD_TYPE,
  pickedLevelId,
  seasonBase,
  temperatureRangeText,
  TRACE_IN,
  windText,
} from "../lib/mountain";
import { MODEL_RUNS_TAIL, modelRunsLead } from "../lib/pageText";
import type { Pick } from "../lib/settings";
import { MOUNTAIN_FORECAST_URL, PICK, TREELINE_BAND } from "../lib/settings";
import { byId, externalLink, LINK_CLASS, make, replaceChildren } from "./dom";
import type { PageActions, PageState } from "./state";

const seasonsBase = (state: PageState): string =>
  seasonBase(state.mountain, accessStatus(state.mountain, state.page.forecast), state.today);

export function baseLevel(state: PageState): string {
  return state.baseChoice ?? seasonsBase(state);
}

export function currentLevel(state: PageState): MountainLevel {
  return levelById(
    state.page.forecast,
    pickedLevelId(state.mountain, state.pick, baseLevel(state)),
  );
}

export function currentBivouac(state: PageState): BivouacStatus | null {
  const access = accessStatus(state.mountain, state.page.forecast);
  return access === undefined ? null : bivouacStatus(access, state.today);
}

function calloutElement(status: BivouacStatus): HTMLElement {
  const tone = status.isOpen ? "border-cyan-dim/40 bg-ice" : "border-rose/50 bg-rose-wash";
  const ink = status.isOpen ? "text-cyan-dim" : "text-rose-dim";
  const lead = status.since === null ? "Forest Service:" : `Forest Service, ${status.since}:`;
  return make(
    "div",
    `rounded-xl border ${tone} p-5 text-ink sm:flex sm:items-start sm:gap-6 sm:p-6`,
    [
      make("p", `shrink-0 font-display text-xl font-extrabold sm:text-2xl ${ink}`, [
        `Climbers Bivouac is ${status.isOpen ? "open" : "closed"}`,
      ]),
      make("p", "mt-2 leading-relaxed sm:mt-0.5", [
        make("b", `font-semibold ${ink}`, [lead]),
        ` “${status.line}” `,
        make("span", "text-mute", [`Checked ${status.checked}.`]),
        " ",
        externalLink(
          status.url,
          "Forest Service page",
          `${LINK_CLASS} whitespace-nowrap text-cyan-dim`,
        ),
      ]),
    ],
  );
}

export function renderBivouacCallout(state: PageState): void {
  const status = currentBivouac(state);
  replaceChildren(byId("biv-callout"), status?.isNews === true ? [calloutElement(status)] : []);
}

// The levels in the order you climb them, which is also left to right on the drawing.
function pickerLevels(state: PageState): [Pick, MountainLevel][] {
  const forecast = state.page.forecast;
  return [
    [PICK.BASE, levelById(forecast, baseLevel(state))],
    [PICK.MID, levelById(forecast, state.mountain.midLevel)],
    [PICK.SUMMIT, levelById(forecast, state.mountain.summitLevel)],
  ];
}

const PICKER_BUTTON =
  "group grid grid-cols-[1fr_3rem] items-start gap-2 border-b border-line px-4 py-3 text-left last:border-b-0 hover:bg-ice/50 aria-pressed:bg-ice aria-pressed:shadow-[inset_4px_0_0_var(--color-cyan-dim)] sm:px-5 md:border-b-0 md:border-l md:py-4 md:first:border-l-0 md:aria-pressed:shadow-[inset_0_4px_0_var(--color-cyan-dim)]";

function pickerButton(
  pick: Pick,
  level: MountainLevel,
  state: PageState,
  actions: PageActions,
): HTMLButtonElement {
  const day = nextDay(level);
  const snowClass = day.snow >= TRACE_IN ? "font-semibold text-cyan-dim" : "text-mute";
  const button = make("button", PICKER_BUTTON, [
    make("span", "min-w-0", [
      make("span", "block leading-tight", [
        make("b", "font-display text-lg font-bold", [levelTitle(state.mountain, level)]),
        " ",
        make("span", "text-sm whitespace-nowrap text-mute", [`${formatNumber(level.elev_ft)} ft`]),
      ]),
      make("span", "block text-sm text-mute", [level.place]),
      make("span", "mt-2 flex flex-wrap gap-x-4 gap-y-0.5 text-[0.95rem] tabular-nums md:grid", [
        make("span", "whitespace-nowrap", [temperatureRangeText(day)]),
        make("span", "whitespace-nowrap", [windText(day)]),
        make("span", `whitespace-nowrap ${snowClass}`, [newSnowText(day)]),
      ]),
    ]),
  ]);
  const slot = make("span", "self-stretch");
  slot.dataset["dangerSlot"] = TREELINE_BAND[pick];
  slot.setAttribute("aria-hidden", "true");
  button.append(slot);
  button.type = "button";
  button.dataset["level"] = pick;
  button.setAttribute("aria-pressed", String(state.pick === pick));
  button.addEventListener("click", () => {
    actions.pickLevel(pick);
  });
  return button;
}

export function renderPicker(state: PageState, actions: PageActions): void {
  replaceChildren(
    byId("elev-pick"),
    pickerLevels(state).map(([pick, level]) => pickerButton(pick, level, state, actions)),
  );
}

function baseReason(state: PageState, base: string): (Node | string)[] {
  const status = currentBivouac(state);
  if (status === null)
    return ["Couldn't read the Forest Service status, so the base follows the usual season"];
  const word = status.isOpen ? "open" : "closed";
  const source: (Node | string)[] =
    status.since === null
      ? []
      : [" (", externalLink(status.url, "Forest Service", LINK_CLASS), `, ${status.since})`];
  const { seasonal } = state.mountain;
  if (seasonal === null) return [];
  const winter = levelById(state.page.forecast, seasonal.winter).place;
  const summer = levelById(state.page.forecast, seasonal.summer).place;
  return base === seasonal.winter
    ? [`${summer} is ${word}`, ...source, `, so the base is ${winter}`]
    : [`The base is ${summer}, which is ${word}`, ...source];
}

// Only a mountain with a winter and a climbing season's base says which it
// uses and offers the other.
export function renderBaseLine(state: PageState, actions: PageActions): void {
  const base = baseLevel(state);
  const other = otherBase(state.mountain, base);
  if (other === null) {
    replaceChildren(byId("basesw"), []);
    return;
  }
  const isPicked = base !== seasonsBase(state);
  const button = make("button", "text-cyan-dim underline underline-offset-3 hover:decoration-2", [
    `Use ${levelById(state.page.forecast, other).place} instead`,
  ]);
  button.type = "button";
  button.addEventListener("click", () => {
    actions.pickBase(other);
  });
  replaceChildren(byId("basesw"), [
    ...baseReason(state, base),
    isPicked ? "; showing your pick. " : ". ",
    button,
  ]);
}

export function renderFreezing(state: PageState): void {
  const freezing = freezingText(levelById(state.page.forecast, state.mountain.summitLevel));
  replaceChildren(
    byId("mtn-frz"),
    freezing === null
      ? []
      : [
          "Freezing level near ",
          make("b", "font-semibold", [freezing]),
          " over the next 24 hours.",
        ],
  );
}

const KEY_ITEM = "inline-flex items-center gap-1.5";
const PRECIP_KEY: [string, string, string][] = [
  [PERIOD_TYPE.SNOW, "bg-precip-snow", "Snow"],
  [PERIOD_TYPE.MIX, "bg-precip-mix", "Rain/snow mix"],
  [PERIOD_TYPE.RAIN, "bg-precip-rain", "Rain"],
];

export function renderChartHead(state: PageState, level: MountainLevel): void {
  const heading = chartHeading(state.mountain, level);
  byId("chart-title").textContent = heading.title;
  byId("chart-detail").textContent = heading.detail;
  const types = new Set(level.periods.map((period) => period.type));
  const swatch = (className: string, text: string): HTMLElement =>
    make("span", KEY_ITEM, [make("i", className), text]);
  replaceChildren(byId("mkey"), [
    swatch("w-[18px] border-t-2 border-cyan-dim", "Middle forecast"),
    swatch("h-2.5 w-[18px] rounded-sm bg-cyan-band", "Range across models"),
    swatch(
      "w-[18px] border-t-[1.5px] border-freezing",
      `Freezing level, right scale (▸ marks ${formatNumber(level.elev_ft)} ft)`,
    ),
    swatch("h-2.5 w-3.5 rounded-sm border border-line bg-night-shade", "Night (sunset to sunrise)"),
    ...PRECIP_KEY.filter(([type]) => type === PERIOD_TYPE.SNOW || types.has(type)).map(
      ([, color, label]) =>
        swatch(`h-3.5 w-3.5 rounded-[3px] border-[3px] border-night ${color}`, label),
    ),
  ]);
}

export function renderModelRuns(state: PageState): void {
  replaceChildren(byId("mtn-runs"), [
    modelRunsLead(state.page.forecast),
    externalLink(MOUNTAIN_FORECAST_URL, "Mountain-Forecast", `${LINK_CLASS} text-cyan-dim`),
    MODEL_RUNS_TAIL,
  ]);
}
