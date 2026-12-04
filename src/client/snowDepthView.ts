// Snow depth this season, and this date in past seasons, at the picked sno-park.

import { pastSeasonValues, pastSummary, seasonDayIndex } from "../lib/climo";
import { lastOf } from "../lib/dataShapes";
import { DATE_STYLE, formatDate } from "../lib/format";
import { pastIntro, pastPeek, snowDepthIntro } from "../lib/pageText";
import { pastChart, pastRows } from "../lib/pastChart";
import { seasonChart } from "../lib/seasonChart";
import { byId, renderSvg, replaceChildren } from "./dom";
import type { PageState } from "./state";

function pastValues(state: PageState): {
  date: string;
  values: ReturnType<typeof pastSeasonValues>;
} {
  const park = state.page.data.parks[state.park];
  const today = lastOf(park.series, "snow depth reading")[0];
  const values = pastSeasonValues(
    state.page.climo.parks[state.park],
    Math.max(0, seasonDayIndex(today)),
  );
  return { date: formatDate(today, DATE_STYLE.SHORT), values };
}

export function renderSnowDepthText(state: PageState): void {
  const park = state.page.data.parks[state.park];
  const { date, values } = pastValues(state);
  const summary = pastSummary(values);
  byId("season-sub").textContent = snowDepthIntro(park, summary.count);
  byId("past-peek").textContent = pastPeek(summary.enough, summary.count, date, park);
  byId("past-sub").textContent = pastIntro(date, summary);
}

export function drawSeasonChart(state: PageState, width: number): void {
  const park = state.page.data.parks[state.park];
  const chart = seasonChart(
    {
      name: park.name,
      series: park.series,
      projection: park.projection,
      projectionRange: park.projection_range,
      climo: state.page.climo.parks[state.park],
    },
    width,
  );
  replaceChildren(byId("season"), [renderSvg(chart)]);
}

export function drawPastChart(state: PageState, width: number): void {
  const { date, values } = pastValues(state);
  const rows = pastRows(values, state.page.data.parks[state.park].now);
  replaceChildren(byId("past"), [renderSvg(pastChart(rows, width, date))]);
}
