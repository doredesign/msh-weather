// The script of a sno-park's own page (Lone Butte, plan 04): fetches this run's
// JSON as the main page does, then fills the header, the 7-day, the snow depth
// charts, the reports and the background for that one sno-park.

import { openingDepthStation } from "../lib/baseSnow";
import { pageToday } from "../lib/bivouac";
import type { PageData } from "../lib/dataShapes";
import type { PageMountain } from "../lib/pageMountain";
import { parkByKey } from "../lib/pageMountain";
import { MODE } from "../lib/seasonView";
import { DEPTH_RANGE, PICK } from "../lib/settings";
import { byId, whenWidthChanges } from "./dom";
import { renderHeader, renderLoadError } from "./headerView";
import { renderReports, renderStations } from "./notesView";
import { loadPageData, readPageMountain } from "./pageData";
import { renderSevenDay } from "./sevenDayView";
import {
  drawPastChart,
  drawSeasonChart,
  renderSnowDepthText,
  watchCalibration,
} from "./snowDepthView";
import type { DepthActions } from "./state";
import { currentState, setState, updateState } from "./state";

// The sno-park the page is about: its key is on the header (ParkHeader.astro).
const PARK_ATTRIBUTE = "data-park";

function start(page: PageData, mountain: PageMountain): void {
  const now = new Date();
  const parkKey = document.querySelector(`[${PARK_ATTRIBUTE}]`)?.getAttribute(PARK_ATTRIBUTE);
  if (parkKey == null) throw new Error("The sno-park's page names no sno-park");
  const park = parkByKey(mountain, parkKey);
  // The page has no season switch or mountain chart; these keep the shared
  // state whole and are never changed here.
  setState({
    page,
    mountain,
    mode: MODE.WINTER,
    park,
    pick: PICK.BASE,
    baseChoice: null,
    period: 0,
    depthStation: openingDepthStation(mountain, park),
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
  const drawCalibration = watchCalibration(park);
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

const mountain = readPageMountain();
loadPageData(mountain.id)
  .then((page) => {
    start(page, mountain);
  })
  .catch(renderLoadError);
