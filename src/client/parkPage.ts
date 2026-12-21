// The script of a sno-park's own page (Lone Butte, plan 04): fetches this run's
// parts as the main page does, then fills the header, the 7-day, the snow depth
// charts, the reports and the background for that one sno-park, each from its
// own parts.

import { pageToday } from "../lib/bivouac";
import { MODE, SECTION, type Section } from "../lib/seasonView";
import { DEPTH_RANGE, PARK, PICK } from "../lib/settings";
import { byId, whenWidthChanges } from "./dom";
import { renderFreshness, showUnreadSections } from "./freshnessView";
import { renderHeader, renderLoadError } from "./headerView";
import { renderReports, renderStations } from "./notesView";
import type { PageData } from "./pageData";
import { loadPageData, readOf } from "./pageData";
import { renderSevenDay, renderSevenDayHeading } from "./sevenDayView";
import {
  drawCalibrationChart,
  drawPastChart,
  drawSeasonChart,
  renderSnowDepthText,
} from "./snowDepthView";
import type { DepthActions, EstimateState } from "./state";
import { currentState, setState, updateState } from "./state";
import { startStationsSection } from "./stationsSection";

const PARK_PAGE_SECTIONS: readonly Section[] = [
  SECTION.SEVEN_DAY,
  SECTION.SNOW_DEPTH,
  SECTION.STATIONS,
  SECTION.REPORTS,
  SECTION.MORE,
];

function start(page: PageData): void {
  const now = new Date();
  // The page has no season switch or mountain chart; these keep the shared
  // state whole and are never changed here.
  setState({
    parts: page.parts,
    climo: page.climo,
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
  const read = readOf(page.parts);
  renderFreshness(page.parts, now);
  showUnreadSections(page.parts, PARK_PAGE_SECTIONS);
  renderHeader(currentState(), read);
  const { estimate, forecast, notes } = read;
  if (read.stations !== null) {
    startStationsSection({ part: read.stations, estimate, park: PARK.LONE_BUTTE });
  }
  if (estimate === null) return;
  const view = (): EstimateState => ({ ...currentState(), estimate });
  const drawSeason = whenWidthChanges(byId("season"), (width) => {
    drawSeasonChart(view(), width);
  });
  const drawPast = whenWidthChanges(byId("past"), (width) => {
    drawPastChart(view(), width);
  });
  const drawCalibration = whenWidthChanges(byId("cal"), (width) => {
    drawCalibrationChart(view(), width);
  });
  const actions: DepthActions = {
    pickDepthStation(depthStation) {
      updateState({ depthStation });
      renderSnowDepthText(view(), actions);
      drawSeason();
    },
    pickDepthRange(depthRange) {
      updateState({ depthRange });
      renderSnowDepthText(view(), actions);
      drawSeason();
    },
  };
  renderSevenDayHeading(view());
  if (forecast !== null) renderSevenDay({ ...view(), forecast, bivouac: read.bivouac });
  renderSnowDepthText(view(), actions);
  if (notes !== null) renderReports(view(), notes);
  renderStations(view());
  drawSeason();
  drawPast();
  drawCalibration();
}

loadPageData().then(start).catch(renderLoadError);
