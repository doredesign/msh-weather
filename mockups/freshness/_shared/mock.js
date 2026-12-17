// The freshness mockups' runtime: puts the saved live page (snapshots.js) on
// the screen at the width that fits, then lets the layout file add its stamps
// for the chosen state. The bar at the top is mockup chrome, not the page.
//
// A layout file sets window.FRESHNESS_LAYOUT = { number, name, apply(state, kit) }
// before this file loads. The state comes from the address (#fresh, #forecast,
// #two) so each one can be linked and screenshotted; ?open opens layout 3's
// summary.

(() => {
  // The made-up times the mockups show. The page's own refresh was 5:09 AM.
  const TIME = {
    FRESH: "Dec 17, 5:09 AM",
    FORECAST: "Dec 16, 3:08 PM",
    NOTES: "Dec 16, 5:07 AM",
    REPORTS_CHECKED: "Dec 16, 4:51 AM",
    SATELLITE: "Nov 17 to Dec 15",
  };

  const STATE = { FRESH: "fresh", FORECAST: "forecast", TWO: "two" };
  const STATE_LABEL = {
    [STATE.FRESH]: "Everything fresh",
    [STATE.FORECAST]: "Forecast held back",
    [STATE.TWO]: "Forecast and notes held back",
  };

  // Which saved width to show: the page's own breakpoints (sm 640, lg 1024).
  function snapshotWidth() {
    const width = window.innerWidth;
    if (width < 640) return 390;
    if (width < 1024) return 820;
    return 1280;
  }

  function currentState() {
    const asked = window.location.hash.slice(1);
    return Object.values(STATE).includes(asked) ? asked : STATE.FRESH;
  }

  function make(tag, className, children = []) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    for (const child of children) node.append(child);
    return node;
  }

  // What each layout needs to find its places on the page.
  const kit = {
    TIME,
    STATE,
    make,
    isOpen: new URLSearchParams(window.location.search).has("open"),
    held(state) {
      return {
        forecast: state !== STATE.FRESH,
        notes: state === STATE.TWO,
      };
    },
    byId: (id) => {
      const node = document.getElementById(id);
      if (node === null) throw new Error(`Mockup: no #${id} on the saved page`);
      return node;
    },
    heading: (sectionId) => kit.byId(sectionId).querySelector("h2"),
    // The sections each part feeds, on the Marble Mountain page.
    SECTIONS: {
      FORECAST: ["sec-mountain", "sec-fc"],
      NOTES: ["sec-fx", "sec-reports"],
      BOTH: "sec-season",
    },
    // The legend entry for the projection in the season chart.
    projectionKey() {
      const item = [...document.querySelectorAll('#sec-season ul[aria-label="Chart key"] li')].find(
        (li) => li.textContent.trim() === "Projection, rough",
      );
      if (item === undefined) throw new Error("Mockup: no projection key in the season chart");
      return item;
    },
  };

  const BAR_STYLE =
    "font:500 13px/1.3 'DM Sans',system-ui,sans-serif;background:#26303a;color:#e8eff5;padding:8px 14px;display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center";
  const BUTTON_STYLE =
    "font:inherit;border-radius:999px;padding:4px 11px;border:1px solid #55626f;cursor:pointer;";

  function bar(state, layout) {
    const node = document.createElement("div");
    node.setAttribute("style", BAR_STYLE);
    node.setAttribute("data-mock-bar", "");
    const back = document.createElement("a");
    back.href = "index.html";
    back.textContent = "All layouts";
    back.setAttribute("style", "color:#9fd8ea");
    const title = document.createElement("span");
    title.textContent = `Mockup ${layout.number}: ${layout.name}`;
    title.setAttribute("style", "font-weight:700");
    node.append(back, title);
    const group = document.createElement("span");
    group.setAttribute("style", "display:flex;flex-wrap:wrap;gap:6px");
    for (const id of Object.values(STATE)) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = STATE_LABEL[id];
      const isOn = id === state;
      button.setAttribute(
        "style",
        BUTTON_STYLE + (isOn ? "background:#e8eff5;color:#26303a" : "background:none;color:#e8eff5"),
      );
      button.addEventListener("click", () => {
        window.location.hash = id;
      });
      group.append(button);
    }
    node.append(group);
    return node;
  }

  let shownWidth = null;
  let shownState = null;

  function render() {
    const layout = window.FRESHNESS_LAYOUT;
    const width = snapshotWidth();
    const state = currentState();
    if (width === shownWidth && state === shownState) return;
    shownWidth = width;
    shownState = state;
    const snapshot = window.PAGE_SNAPSHOTS[width];
    document.documentElement.className = snapshot.htmlClass;
    document.body.className = snapshot.bodyClass;
    document.body.innerHTML = snapshot.html;
    document.body.prepend(bar(state, layout));
    document.body.dataset.state = state;
    layout.apply(state, kit);
  }

  window.addEventListener("hashchange", render);
  window.addEventListener("resize", render);
  document.addEventListener("DOMContentLoaded", render);
})();
