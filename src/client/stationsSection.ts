// Snow at the stations (plan 14), for either page: draws the section from the
// stations part and answers the reader's picks. What is picked lives here,
// since no other section reads it. Picking a station on the map or the
// profile only marks it. Its readings open over the page, never inside it, so
// nothing moves: in the bottom sheet below the widest layout, and in place of
// the list beside the pictures on the widest (StationsSection.astro).

import type { EstimatePart } from "../lib/dataShapes";
import type { ParkKey } from "../lib/settings";
import { DEFAULT_STATION_RANGE } from "../lib/stationSettings";
import type { StationsInput } from "../lib/stationsModel";
import { defaultStation, stationsModel, stepFrom } from "../lib/stationsModel";
import { ALL_STATIONS } from "../lib/stationText";
import { byId, byIdOf, whenWidthChanges } from "./dom";
import { makeFullView } from "./stationFullView";
import type { StationsActions, StationsView } from "./stationsView";
import { drawStationPictures, renderPicked, renderStationsList } from "./stationsView";

// Tailwind's xl: from here the list sits beside the pictures and a station
// opens in its place; below it, in the sheet.
const WIDE_QUERY = "(width >= 80rem)";
const NO_SCROLL = "overflow-hidden";

export interface StationsSectionInput {
  part: StationsInput;
  // For the sno-parks' estimates; null when the estimate could not be read.
  estimate: EstimatePart | null;
  park: ParkKey;
}

// What the reader has picked in this section, replaced whole on each change.
interface Store {
  view: () => StationsView;
  change: (patch: Partial<StationsView>) => void;
}

function makeStore(first: StationsView): Store {
  let view = first;
  return {
    view: () => view,
    change(patch) {
      view = { ...view, ...patch };
    },
  };
}

// Drawing from the store: everything, or only the open station's readings.
interface Painter {
  all: () => void;
  full: () => void;
}

interface Opening {
  wide: MediaQueryList;
  sheet: HTMLDialogElement;
}

function actionsFor(store: Store, painter: Painter, opening: Opening): StationsActions {
  const actions: StationsActions = {
    pick(key) {
      store.change({ selected: key });
      painter.all();
    },
    open(key) {
      store.change({ selected: key, isOpen: true });
      painter.all();
      if (opening.wide.matches || opening.sheet.open) return;
      // The page behind the sheet stays where it is.
      document.documentElement.classList.add(NO_SCROLL);
      opening.sheet.showModal();
      byId("stations-sheet-view").scrollTop = 0;
    },
    close() {
      store.change({ isOpen: false });
      if (opening.sheet.open) opening.sheet.close();
      painter.all();
    },
    step(steps) {
      const next = stepFrom(store.view().model, store.view().selected, steps);
      if (next !== null) actions.pick(next);
    },
    pickRange(range) {
      store.change({ range });
      painter.full();
    },
  };
  return actions;
}

interface Wiring {
  store: Store;
  painter: Painter;
  opening: Opening;
  actions: StationsActions;
}

function wireControls({ store, painter, opening, actions }: Wiring): void {
  const { sheet, wide } = opening;
  byId("stations-open").addEventListener("click", () => {
    actions.open(store.view().selected);
  });
  byId("stations-sheet-close").addEventListener("click", actions.close);
  sheet.addEventListener("click", (event) => {
    if (event.target === sheet) actions.close();
  });
  // Escape closes the sheet with no click, so the page is told here.
  sheet.addEventListener("close", () => {
    document.documentElement.classList.remove(NO_SCROLL);
    store.change({ isOpen: wide.matches && store.view().isOpen });
  });
  wide.addEventListener("change", () => {
    if (sheet.open) sheet.close();
    painter.all();
  });
}

export function startStationsSection(input: StationsSectionInput): void {
  const model = stationsModel(input.part, input.estimate);
  const store = makeStore({
    model,
    estimate: input.estimate,
    selected: defaultStation(model, input.park),
    range: DEFAULT_STATION_RANGE,
    isOpen: false,
  });
  const opening: Opening = {
    wide: window.matchMedia(WIDE_QUERY),
    sheet: byIdOf("stations-sheet", HTMLDialogElement),
  };
  const nothingYet = (): void => {
    // Replaced below, once the views exist.
  };
  const painter: Painter = { all: nothingYet, full: nothingYet };
  const actions = actionsFor(store, painter, opening);
  const panelView = makeFullView(byId("stations-panel-view"), actions, ALL_STATIONS);
  const sheetView = makeFullView(byId("stations-sheet-view"), actions, null);
  const pictures = whenWidthChanges(byId("stations-profile"), (width) => {
    drawStationPictures(store.view(), actions, width);
  });
  painter.full = () => {
    const view = store.view();
    const inPanel = view.isOpen && opening.wide.matches;
    byId("stations-panel").hidden = !inPanel;
    byId("stations-list-card").hidden = inPanel;
    if (view.isOpen) (opening.wide.matches ? panelView : sheetView).show(view);
  };
  painter.all = () => {
    pictures();
    renderPicked(store.view());
    painter.full();
  };
  wireControls({ store, painter, opening, actions });
  renderStationsList(store.view(), actions);
  painter.all();
}
