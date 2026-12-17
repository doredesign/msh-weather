// Shared by the three info mark variants (plan 09, stage C): the panel's
// words, its box (the chart readout's look, src/client/tooltip.ts), and the
// wiring that opens and places it. Classic script, so the pages open from
// file:// without a server.
//
// Marble Mountain is plan 09's real example for today. Lone Butte's station
// depths are sample numbers: the live page's SNOTEL readings on Dec 16.

// The chart readout's box, word for word, so the page keeps one style for
// "more about this number". Only the width differs: the readout is at most
// 240px, and this panel holds a few sentences, so it may grow to 20rem.
const PANEL_BOX =
  "rounded-lg border border-line bg-sheet px-2.5 py-2 text-[13px] leading-snug text-ink shadow-[0_6px_18px_rgba(13,27,42,.16)]";
const PANEL_MAX_PX = 320;
const EDGE_PX = 12;
const GAP_PX = 8;

const LINK = "underline decoration-line underline-offset-2 hover:decoration-ink";
const FOREST_SERVICE_MARBLE =
  "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain";

const EXAMPLE = {
  marble: {
    park: "Marble Mountain",
    shown: "6",
    title: "About 6 in at Marble Mountain",
    lines: [
      {
        parts: [
          { link: FOREST_SERVICE_MARBLE, text: "Forest Service" },
          ", Dec 14: “about 8\" of snow” at the sno-park.",
        ],
      },
      {
        parts: ["Since then the SNOTEL stations nearby (June Lake, Pepper Creek) point to 1.6 in less."],
      },
      {
        muted: true,
        parts: [
          "Not used: Mount St. Helens Institute, Dec 10, “about a foot”. The snow changed too much since (the stations point to 9 in more).",
        ],
      },
    ],
    rows: [],
    after: [],
    foot: "Give or take 8 in. Not a measurement.",
  },
  lonebutte: {
    park: "Lone Butte",
    shown: "10",
    title: "About 10 in at Lone Butte",
    lines: [
      { parts: ["No recent report of the depth at the sno-park, so this comes from the SNOTEL stations nearby:"] },
    ],
    rows: [
      ["Spencer Meadow", "8 in, Dec 16, 3 PM"],
      ["Surprise Lakes", "25 in, Dec 16, 12 AM"],
      ["Pepper Creek", "6 in, Dec 16, 2 PM"],
    ],
    after: ["The formula was fitted to Forest Service readings from 2013 to 2017."],
    foot: "Give or take 7 in. Not a measurement.",
  },
};

function el(tag, className, children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  for (const child of children || []) {
    node.append(child);
  }
  return node;
}

function partNode(part) {
  if (typeof part === "string") return document.createTextNode(part);
  const a = el("a", LINK, [part.text]);
  a.href = part.link;
  a.target = "_blank";
  a.rel = "noopener";
  return a;
}

// Fills a panel with one sno-park's words. `leadClass` styles the line "How
// this was worked out:", for a panel whose own heading says it on phones.
function fillBlurb(panel, key, options) {
  const leadClass = (options && options.leadClass) || "";
  const example = EXAMPLE[key];
  const body = el("div", "space-y-1.5", []);
  body.append(el("b", "block font-semibold", [example.title]));
  body.append(el("p", leadClass, ["How this was worked out:"]));
  for (const line of example.lines) {
    body.append(el("p", line.muted ? "text-mute" : "", line.parts.map(partNode)));
  }
  if (example.rows.length > 0) {
    body.append(
      el(
        "div",
        "space-y-0.5",
        example.rows.map(([label, value]) =>
          el("p", "flex justify-between gap-3.5 text-mute", [
            el("span", "", [label]),
            el("span", "text-ink tabular-nums", [value]),
          ]),
        ),
      ),
    );
  }
  for (const text of example.after) body.append(el("p", "", [text]));
  body.append(el("p", "text-xs text-mute", [example.foot]));
  panel.append(body);
}

// Places a popover panel under its mark, inside the screen's edges, and above
// the mark when there is no room below.
function placeUnder(button, panel) {
  const width = Math.min(PANEL_MAX_PX, document.documentElement.clientWidth - 2 * EDGE_PX);
  const box = button.getBoundingClientRect();
  const maxLeft = document.documentElement.clientWidth - width - EDGE_PX;
  const left = Math.max(EDGE_PX, Math.min(box.left + box.width / 2 - 22, maxLeft));
  panel.style.width = `${width}px`;
  panel.style.left = `${left}px`;
  panel.style.top = `${box.bottom + GAP_PX}px`;
  const height = panel.offsetHeight;
  if (height > 0 && box.bottom + GAP_PX + height > window.innerHeight && box.top - GAP_PX - height > 0) {
    panel.style.top = `${box.top - GAP_PX - height}px`;
  }
}

function clearPlace(panel) {
  panel.style.width = "";
  panel.style.left = "";
  panel.style.top = "";
}

// A mark and its popover (the browser's popover: a tap outside or Escape
// closes it, and a second tap on the mark toggles it). `isSheet()` says when
// the panel is a bottom sheet instead, which the page's classes lay out.
function wirePopover(button, panel, isSheet) {
  const sheet = isSheet || (() => false);
  const place = () => (sheet() ? clearPlace(panel) : placeUnder(button, panel));
  // beforetoggle fires at once; toggle comes a moment later.
  panel.addEventListener("beforetoggle", (event) => {
    const isOpen = event.newState === "open";
    button.setAttribute("aria-expanded", String(isOpen));
    if (isOpen) place();
  });
  panel.addEventListener("toggle", (event) => {
    if (event.newState === "open") {
      place();
      const close = panel.querySelector("[data-close]");
      if (sheet() && close) close.focus();
    }
  });
  const follow = () => {
    if (panel.matches(":popover-open")) place();
  };
  window.addEventListener("scroll", follow, { passive: true });
  window.addEventListener("resize", follow);
}

// A mark that opens its panel in the page's flow, under it. Escape, a tap
// outside, or a second tap closes it.
function wireInline(button, panel) {
  const set = (isOpen) => {
    button.setAttribute("aria-expanded", String(isOpen));
    panel.hidden = !isOpen;
  };
  button.addEventListener("click", () => set(panel.hidden));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !panel.hidden) {
      set(false);
      button.focus();
    }
  });
  document.addEventListener("click", (event) => {
    if (panel.hidden) return;
    if (button.contains(event.target) || panel.contains(event.target)) return;
    set(false);
  });
}
