// The page script: fetches this run's JSON from data/ at load, as the old page
// did, then fills every section and answers the reader's picks.

import { pageToday } from "../lib/bivouac";
import type { PageData } from "../lib/dataShapes";
import type { Mode } from "../lib/seasonView";
import { hashForMode, isLoneButteHash, MODE, readHash } from "../lib/seasonView";
import type { Pick } from "../lib/settings";
import { DEPTH_RANGE, LONE_BUTTE_PATH, MAIN_PARK, PICK } from "../lib/settings";
import { drawMeteogram, drawPeak, renderPeriodTable } from "./chartView";
import { byId, whenWidthChanges } from "./dom";
import { renderHeader, renderLoadError, wireModeSwitch } from "./headerView";
import { applyOrder, fitLastSection, renderMenus, spy, wireMoreSheet } from "./menus";
import { startMountain3d } from "./mountain3dStart";
import {
  currentLevel,
  renderBaseLine,
  renderBivouacCallout,
  renderChartHead,
  renderFreezing,
  renderModelRuns,
  renderPicker,
} from "./mountainView";
import { renderForecasters, renderParksLine, renderReports, renderStations } from "./notesView";
import { loadPageData } from "./pageData";
import { loadSatelliteView } from "./satelliteView";
import { renderSevenDay } from "./sevenDayView";
import {
  drawCalibrationChart,
  drawPastChart,
  drawSeasonChart,
  renderSnowDepthText,
} from "./snowDepthView";
import type { PageActions, PageState } from "./state";
import { currentState, setState, updateState } from "./state";

const pickForMode = (mode: Mode): Pick => (mode === MODE.CLIMBING ? PICK.SUMMIT : PICK.BASE);

interface Redraws {
  peak: () => void;
  meteogram: () => void;
  season: () => void;
  past: () => void;
  calibration: () => void;
}

function renderMountain(state: PageState, actions: PageActions, redraw: Redraws): void {
  renderBivouacCallout(state);
  renderPicker(state, actions);
  renderFreezing(state);
  renderBaseLine(state, actions);
  renderChartHead(currentLevel(state));
  renderPeriodTable(state);
  renderModelRuns(state);
  redraw.peak();
  redraw.meteogram();
}

function renderPark(state: PageState, actions: PageActions, redraw: Redraws): void {
  renderSevenDay(state);
  renderSnowDepthText(state, actions);
  redraw.season();
  redraw.past();
  redraw.calibration();
}

function renderMode(state: PageState, actions: PageActions, redraw: Redraws): void {
  applyOrder(state.mode);
  renderHeader(state);
  renderMenus(state.mode);
  renderMountain(state, actions, redraw);
  fitLastSection(state.mode);
  spy(state.mode);
}

function makeActions(redraw: Redraws): PageActions {
  const actions: PageActions = {
    setMode(mode) {
      const state = updateState({ mode, pick: pickForMode(mode), period: 0 });
      history.replaceState(null, "", `${location.pathname}${location.search}${hashForMode(mode)}`);
      renderMode(state, actions, redraw);
    },
    pickDepthStation(depthStation) {
      renderSnowDepthText(updateState({ depthStation }), actions);
      redraw.season();
    },
    pickDepthRange(depthRange) {
      renderSnowDepthText(updateState({ depthRange }), actions);
      redraw.season();
    },
    pickLevel(pick) {
      renderMountain(updateState({ pick, period: 0 }), actions, redraw);
    },
    pickBase(base) {
      renderMountain(
        updateState({ baseChoice: base, pick: PICK.BASE, period: 0 }),
        actions,
        redraw,
      );
    },
    pickPeriod(period) {
      renderMountain(updateState({ period }), actions, redraw);
    },
  };
  return actions;
}

function watchScroll(): void {
  let isQueued = false;
  const queue = (): void => {
    if (isQueued) return;
    isQueued = true;
    requestAnimationFrame(() => {
      isQueued = false;
      spy(currentState().mode);
    });
  };
  window.addEventListener("scroll", queue, { passive: true });
  window.addEventListener("resize", () => {
    fitLastSection(currentState().mode);
    queue();
  });
}

function start(page: PageData): void {
  const mode = readHash(location.hash);
  const now = new Date();
  setState({
    page,
    mode,
    park: MAIN_PARK,
    pick: pickForMode(mode),
    baseChoice: null,
    period: 0,
    depthStation: null,
    depthRange: DEPTH_RANGE.RECENT,
    today: pageToday(location.search, now),
    now,
  });
  const redraw: Redraws = {
    peak: whenWidthChanges(byId("peak"), (width) => {
      drawPeak(currentState(), actions, width);
    }),
    meteogram: whenWidthChanges(byId("meteo"), (width) => {
      drawMeteogram(currentState(), actions, width);
    }),
    season: whenWidthChanges(byId("season"), (width) => {
      drawSeasonChart(currentState(), width);
    }),
    past: whenWidthChanges(byId("past"), (width) => {
      drawPastChart(currentState(), width);
    }),
    calibration: whenWidthChanges(byId("cal"), (width) => {
      drawCalibrationChart(currentState(), width);
    }),
  };
  const actions = makeActions(redraw);
  wireModeSwitch(actions);
  wireMoreSheet();
  byId("to-winter").addEventListener("click", () => {
    actions.setMode(MODE.WINTER);
    window.scrollTo({ top: 0 });
  });
  const state = currentState();
  renderForecasters(state);
  renderReports(state);
  renderStations(state);
  renderParksLine(state);
  renderPark(state, actions, redraw);
  renderMode(state, actions, redraw);
  watchScroll();
}

// The old page's "#lone-butte" link now opens Lone Butte's own page.
if (isLoneButteHash(location.hash)) {
  location.replace(`${import.meta.env.BASE_URL}${LONE_BUTTE_PATH}`);
} else {
  const satellite = loadSatelliteView(import.meta.env.BASE_URL, new Date());
  const pageDrawn = loadPageData().then(start);
  pageDrawn.catch(renderLoadError);
  // The 3D view loads after the page's data has drawn, so it never holds it up.
  Promise.all([satellite, pageDrawn])
    .then(([summary]) => {
      startMountain3d(import.meta.env.BASE_URL, summary);
    })
    .catch(() => {
      // The page's own failure is shown by renderLoadError; the still stays.
    });
}
