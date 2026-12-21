// The page script: fetches this run's parts from data/ at load, then fills
// every section from its own parts and answers the reader's picks. A section
// whose part could not be read shows a short line instead (freshnessView.ts).

import { pageToday } from "../lib/bivouac";
import { problemLine } from "../lib/freshness";
import { PAGE_PART, PART_PROBLEM } from "../lib/pageParts";
import { discussionText, discussionUnavailable } from "../lib/pageText";
import type { Mode } from "../lib/seasonView";
import { hashForMode, isLoneButteHash, MODE, readHash, SECTION, SECTIONS } from "../lib/seasonView";
import type { Pick } from "../lib/settings";
import { DEPTH_RANGE, LONE_BUTTE_PATH, MAIN_PARK, PICK } from "../lib/settings";
import { drawMeteogram, drawPeak, renderPeriodTable } from "./chartView";
import { byId, whenWidthChanges } from "./dom";
import { addSectionNote, renderFreshness, showUnreadSections } from "./freshnessView";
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
import {
  renderDiscussion,
  renderForecasterNotes,
  renderParksLine,
  renderReports,
  renderStations,
} from "./notesView";
import type { PageData } from "./pageData";
import { loadPageData, readOf } from "./pageData";
import { loadSatelliteView } from "./satelliteView";
import { renderSevenDay, renderSevenDayHeading } from "./sevenDayView";
import {
  drawCalibrationChart,
  drawPastChart,
  drawSeasonChart,
  renderSnowDepthText,
} from "./snowDepthView";
import type { EstimateState, ForecastState, PageActions, PageState, ReadParts } from "./state";
import { currentState, setState, updateState } from "./state";
import { startStationsSection } from "./stationsSection";

const pickForMode = (mode: Mode): Pick => (mode === MODE.CLIMBING ? PICK.SUMMIT : PICK.BASE);

// The sections whose words and charts follow the reader's picks, each drawn
// from the current state; each does nothing when its part could not be read.
interface Drawing {
  mountain: () => void;
  depthText: () => void;
  season: () => void;
  pastAndCalibration: () => void;
}

const NOTHING_TO_DRAW = (): void => {
  // The section shows why it has nothing instead (freshnessView.ts).
};

function renderMountain(state: ForecastState, actions: PageActions, redraw: MountainRedraws): void {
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

interface MountainRedraws {
  peak: () => void;
  meteogram: () => void;
}

function mountainDrawing(read: ReadParts, actions: () => PageActions): () => void {
  const { forecast, bivouac } = read;
  if (forecast === null) return NOTHING_TO_DRAW;
  const view = (): ForecastState => ({ ...currentState(), forecast, bivouac });
  const redraw: MountainRedraws = {
    peak: whenWidthChanges(byId("peak"), (width) => {
      drawPeak(view(), actions(), width);
    }),
    meteogram: whenWidthChanges(byId("meteo"), (width) => {
      drawMeteogram(view(), actions(), width);
    }),
  };
  return () => {
    renderMountain(view(), actions(), redraw);
  };
}

// The snow depth section and the past seasons and calibration in "More",
// all from the estimate.
function depthDrawing(read: ReadParts, actions: () => PageActions): Omit<Drawing, "mountain"> {
  const { estimate } = read;
  if (estimate === null) {
    return {
      depthText: NOTHING_TO_DRAW,
      season: NOTHING_TO_DRAW,
      pastAndCalibration: NOTHING_TO_DRAW,
    };
  }
  const view = (): EstimateState => ({ ...currentState(), estimate });
  const season = whenWidthChanges(byId("season"), (width) => {
    drawSeasonChart(view(), width);
  });
  const past = whenWidthChanges(byId("past"), (width) => {
    drawPastChart(view(), width);
  });
  const calibration = whenWidthChanges(byId("cal"), (width) => {
    drawCalibrationChart(view(), width);
  });
  return {
    depthText: () => {
      renderSnowDepthText(view(), actions());
    },
    season,
    pastAndCalibration: () => {
      past();
      calibration();
    },
  };
}

function renderMode(state: PageState, read: ReadParts, draw: Drawing): void {
  applyOrder(state.mode);
  renderHeader(state, read);
  renderMenus(state.mode);
  draw.mountain();
  fitLastSection(state.mode);
  spy(state.mode);
}

function makeActions(read: ReadParts, draw: Drawing): PageActions {
  return {
    setMode(mode) {
      const state = updateState({ mode, pick: pickForMode(mode), period: 0 });
      history.replaceState(null, "", `${location.pathname}${location.search}${hashForMode(mode)}`);
      renderMode(state, read, draw);
    },
    pickDepthStation(depthStation) {
      updateState({ depthStation });
      draw.depthText();
      draw.season();
    },
    pickDepthRange(depthRange) {
      updateState({ depthRange });
      draw.depthText();
      draw.season();
    },
    pickLevel(pick) {
      updateState({ pick, period: 0 });
      draw.mountain();
    },
    pickBase(base) {
      updateState({ baseChoice: base, pick: PICK.BASE, period: 0 });
      draw.mountain();
    },
    pickPeriod(period) {
      updateState({ period });
      draw.mountain();
    },
  };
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

// The sections that do not follow the reader's picks, each from its parts.
function renderStill(state: PageState, read: ReadParts): void {
  const { estimate, forecast, notes } = read;
  const forecastRead = state.parts[PAGE_PART.FORECAST];
  renderDiscussion(
    forecastRead.problem === null
      ? discussionText(forecastRead.part)
      : discussionUnavailable(problemLine(forecastRead)),
  );
  const notesRead = state.parts[PAGE_PART.NOTES];
  renderForecasterNotes(notesRead.problem === null ? notesRead.part : problemLine(notesRead));
  if (estimate === null) return;
  const view: EstimateState = { ...state, estimate };
  if (notes !== null) renderReports(view, notes);
  renderStations(view);
  renderParksLine(view);
  renderSevenDayHeading(view);
  if (forecast !== null) renderSevenDay({ ...view, forecast, bivouac: read.bivouac });
}

function start(page: PageData): void {
  const mode = readHash(location.hash);
  const now = new Date();
  setState({
    parts: page.parts,
    climo: page.climo,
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
  const read = readOf(page.parts);
  renderFreshness(page.parts, now);
  showUnreadSections(page.parts, SECTIONS);
  const bivouac = page.parts[PAGE_PART.BIVOUAC];
  if (bivouac.problem === PART_PROBLEM.UNREADABLE) addSectionNote(SECTION.MOUNTAIN, bivouac);
  const actions = (): PageActions => pageActions;
  const draw: Drawing = {
    mountain: mountainDrawing(read, actions),
    ...depthDrawing(read, actions),
  };
  const pageActions = makeActions(read, draw);
  wireModeSwitch(pageActions);
  wireMoreSheet();
  byId("to-winter").addEventListener("click", () => {
    pageActions.setMode(MODE.WINTER);
    window.scrollTo({ top: 0 });
  });
  const state = currentState();
  renderStill(state, read);
  if (read.stations !== null) {
    startStationsSection({ part: read.stations, estimate: read.estimate, park: MAIN_PARK });
  }
  draw.depthText();
  draw.season();
  draw.pastAndCalibration();
  renderMode(state, read, draw);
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
