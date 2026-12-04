// Wires each mockup page: starts every mountain on it, its zoom, reset and
// routes buttons, the routes list and the season switch, and the "Try it"
// strip (two finger tilt, the still laid over for comparison, and where the
// camera is). Add ?routes to the address to open with every route layer on.

import { EDGE, LAYER, SEASON, mountMountain } from "./mountain.js";

const PART = (name) => `[data-part="${name}"]`;
const ACTION = {
  ZOOM_IN: "zoom-in",
  ZOOM_OUT: "zoom-out",
  RESET: "reset",
  OPENING: "opening",
  ROUTES: "routes",
};
const SETTING = { EDGE: "edge", TILT: "tilt", STILL: "still" };
const TILT = { ON: "on", OFF: "off" };
const ALL_ROUTES_PARAM = "routes";
const HIDDEN_CLASS = "opacity-0";
const STILL_OVER_CLASS = "opacity-60";
const PRESSED = "aria-pressed";

function describeView(view) {
  const zoom =
    view.maxZoom > 1.01 ? `, zoom ${view.zoom.toFixed(1)}x of ${view.maxZoom.toFixed(1)}x` : ", no zoom at this width";
  const degrees = Math.round(view.tilt) === 1 ? "degree" : "degrees";
  return `Seen from the ${view.from}, looking ${view.tilt.toFixed(0)} ${degrees} down, ${view.distanceKm.toFixed(1)} km out${zoom}`;
}

function closeRoutes(root) {
  const button = root.querySelector(`[data-action="${ACTION.ROUTES}"]`);
  const panel = root.querySelector(PART("routes"));
  if (!button || !panel) return;
  button.setAttribute("aria-expanded", "false");
  panel.hidden = true;
}

function wireRoutesButton(root) {
  const button = root.querySelector(`[data-action="${ACTION.ROUTES}"]`);
  const panel = root.querySelector(PART("routes"));
  if (!button || !panel) return;
  button.addEventListener("click", () => {
    const open = button.getAttribute("aria-expanded") !== "true";
    button.setAttribute("aria-expanded", String(open));
    panel.hidden = !open;
  });
  document.addEventListener("click", (event) => {
    if (!root.contains(event.target) || (!panel.contains(event.target) && !button.contains(event.target))) {
      closeRoutes(root);
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !panel.hidden) {
      closeRoutes(root);
      button.focus();
    }
  });
}

// The layer checkboxes, the Forest Service credit (shown while any layer is
// on), and the header's Winter and Climbing buttons, which swap the climbing
// route between Swift Creek (winter) and Monitor Ridge (summer).
function wireLayers(root, mountain) {
  const boxes = [...root.querySelectorAll("input[data-layer]")];
  const credit = root.querySelector(PART("routes-credit"));
  const allOn = new URLSearchParams(location.search).has(ALL_ROUTES_PARAM);
  // A page with no routes list (page 2) shows every layer with ?routes.
  const apply = () => {
    if (boxes.length === 0) {
      for (const layer of Object.values(LAYER)) mountain.setLayer(layer, allOn);
      if (credit) credit.hidden = !allOn;
      return;
    }
    for (const box of boxes) mountain.setLayer(box.dataset.layer, box.checked);
    if (credit) credit.hidden = !boxes.some((box) => box.checked);
  };
  for (const box of boxes) {
    if (allOn) box.checked = true;
    box.addEventListener("change", apply);
  }
  apply();
  const seasonButtons = [...root.querySelectorAll("button[data-season]")];
  for (const button of seasonButtons) {
    button.addEventListener("click", () => {
      for (const other of seasonButtons) other.setAttribute(PRESSED, String(other === button));
      mountain.setSeason(button.dataset.season);
    });
  }
  const pressed = seasonButtons.find((button) => button.getAttribute(PRESSED) === "true");
  mountain.setSeason(pressed?.dataset.season ?? SEASON.WINTER);
}

function startViewOf(root) {
  const { startHeading, startTilt } = root.dataset;
  return startHeading === undefined ? {} : { heading: Number(startHeading), tilt: Number(startTilt) };
}

async function startOne(root, onView) {
  const slot = root.querySelector(PART("slot"));
  const host = root.querySelector(PART("mountain"));
  const still = root.querySelector(PART("still"));
  const header = root.querySelector(PART("header")) ?? root;
  wireRoutesButton(root);
  const mountain = await mountMountain({
    host,
    slot,
    header,
    edge: root.dataset.edge ?? EDGE.BLUR,
    startView: startViewOf(root),
    onView: (view) => onView(mountain, view),
  });
  wireLayers(root, mountain);
  host.classList.remove(HIDDEN_CLASS);
  still.classList.add(HIDDEN_CLASS);
  return { mountain, still, root };
}

export async function startPage() {
  const roots = [...document.querySelectorAll("[data-mountain]")];
  const readout = document.querySelector(PART("view"));
  const started = [];
  // On a page with several mountains, turning one turns them all.
  const sync = (source, view) => {
    if (readout && source === started[0]?.mountain) readout.textContent = describeView(view);
    for (const { mountain } of started) {
      if (!source || mountain === source) continue;
      const other = mountain.view();
      const mine = source.view();
      const differs = ["heading", "tilt", "distance"].some((key) => Math.abs(other[key] - mine[key]) > 1e-6);
      if (differs) mountain.setView(mine);
    }
  };
  try {
    for (const root of roots) started.push(await startOne(root, sync));
  } catch (error) {
    if (readout) readout.textContent = `The 3D view could not start, so the still stays: ${error.message}`;
    throw error;
  }
  // For the screenshot and gesture checks.
  window.mountains = started.map(({ mountain }) => mountain);

  // Buttons act on the first mountain; the others follow it.
  const first = started[0].mountain;
  const act = {
    [ACTION.ZOOM_IN]: () => first.zoomIn(),
    [ACTION.ZOOM_OUT]: () => first.zoomOut(),
    [ACTION.RESET]: () => first.reset(),
    [ACTION.OPENING]: () => first.showOpening(),
  };
  for (const button of document.querySelectorAll("[data-action]")) {
    const run = act[button.dataset.action];
    if (run) button.addEventListener("click", run);
  }

  for (const input of document.querySelectorAll(`input[name="${SETTING.EDGE}"]`)) {
    input.addEventListener("change", () => {
      for (const { mountain } of started) mountain.setEdge(input.value);
    });
  }
  for (const input of document.querySelectorAll(`input[name="${SETTING.TILT}"]`)) {
    input.addEventListener("change", () => {
      for (const { mountain } of started) mountain.setTwoFingerTilt(input.value === TILT.ON);
    });
  }
  const stillToggle = document.querySelector(`input[name="${SETTING.STILL}"]`);
  stillToggle?.addEventListener("change", () => {
    for (const { still } of started) {
      still.classList.toggle(HIDDEN_CLASS, !stillToggle.checked);
      still.classList.toggle(STILL_OVER_CLASS, stillToggle.checked);
    }
  });
}

