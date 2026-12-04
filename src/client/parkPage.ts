// The script of a sno-park's own page (Lone Butte, plan 04): fetches this run's
// JSON as the main page does, then fills the header, the 7-day, the snow depth
// charts, the reports and the background for that one sno-park.

import { pageToday } from "../lib/bivouac";
import type { PageData } from "../lib/dataShapes";
import { MODE } from "../lib/seasonView";
import { DEPTH_RANGE, PARK, PICK } from "../lib/settings";
import { byId, whenWidthChanges } from "./dom";
import { renderHeader, renderLoadError } from "./headerView";
import { renderReports, renderStations } from "./notesView";
import { loadPageData } from "./pageData";
import { renderSevenDay } from "./sevenDayView";
import {
  drawCalibrationChart,
  drawPastChart,
  drawSeasonChart,
  renderSnowDepthText,
} from "./snowDepthView";
import type { DepthActions } from "./state";
import { currentState, setState, updateState } from "./state";

function start(page: PageData): void {
  const now = new Date();
  // The page has no season switch or mountain chart; these keep the shared
  // state whole and are never changed here.
  setState({
    page,
    mode: MODE.WINTER,
    park: PARK.LONE_BUTTE,
    pick: PICK.BASE,
    baseChoice: null,
    period: 0,
    depthStation: null,
    depthRange: DEPTH_RANGE.RECENT,
    today: pageToday(location.search, now),
    now,
  });
  const drawSeason = whenWidthChanges(byId("season"), (width) => {
    drawSeasonChart(currentState(), width);
  });
  const drawPast = whenWidthChanges(byId("past"), (width) => {
    drawPastChart(currentState(), width);
  });
  const drawCalibration = whenWidthChanges(byId("cal"), (width) => {
    drawCalibrationChart(currentState(), width);
  });
  const actions: DepthActions = {
    pickDepthStation(depthStation) {
      renderSnowDepthText(updateState({ depthStation }), actions);
      drawSeason();
    },
    pickDepthRange(depthRange) {
      renderSnowDepthText(updateState({ depthRange }), actions);
      drawSeason();
    },
  };
  const state = currentState();
  renderHeader(state);
  renderSevenDay(state);
  renderSnowDepthText(state, actions);
  renderReports(state);
  renderStations(state);
  drawSeason();
  drawPast();
  drawCalibration();
}

loadPageData().then(start).catch(renderLoadError);
