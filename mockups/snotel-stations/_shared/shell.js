// The page around each layout: a bar naming the mockup, the site's column
// (the "On this page" list at the left on wide screens), and the section's
// heading and opening words, the same in all four.
(function () {
  const { el, add, fmt, stations, NOW } = window.SN;
  const LAYOUTS = [
    ["1-stakes-on-the-profile.html", "Stakes on the profile"],
    ["2-on-the-map.html", "On the map"],
    ["3-six-small-charts.html", "A small chart each"],
    ["4-one-chart-and-a-table.html", "One chart and a table"],
    ["5-map-over-the-profile.html", "Map over the profile"],
  ];
  const COUNT_WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"];
  window.SN.countWord = COUNT_WORDS[stations.length];
  window.SN.page = function (number, lead) {
    document.documentElement.classList.add("scheme-light-dark");
    document.body.className = "bg-snow font-body text-ink antialiased";
    const bar = el("div", "bg-night px-5 py-2.5 text-sm text-white sm:px-8");
    const inner = el("div", "mx-auto flex max-w-[78rem] flex-wrap items-center gap-x-5 gap-y-1");
    add(inner, el("span", "font-semibold", `Layout ${number} of ${LAYOUTS.length}: ${LAYOUTS[number - 1][1]}`));
    LAYOUTS.forEach(([href, name], i) => {
      if (i + 1 === number) return;
      const link = el("a", "underline underline-offset-2 opacity-80 hover:opacity-100", `${i + 1}`);
      link.href = href;
      link.title = name;
      add(inner, link);
    });
    const index = el("a", "underline underline-offset-2 opacity-80 hover:opacity-100", "All layouts");
    index.href = "index.html";
    add(bar, add(inner, index));

    const column = el("div", "mx-auto max-w-[78rem] px-5 sm:px-8");
    const grid = el("div", "lg:grid lg:grid-cols-[13rem_1fr] lg:gap-14");
    const nav = el("nav", "hidden pt-12 text-sm text-mute lg:block");
    add(nav, el("p", "font-semibold text-ink", "On this page"));
    for (const name of ["Weather on the mountain", "7-day forecast", "Snow depth this season", "Snow at the stations", "What forecasters say", "Latest reports", "More about this page"])
      add(nav, el("p", "mt-2.5 border-l-2 pl-3 " + (name === "Snow at the stations" ? "border-cyan-dim font-medium text-ink" : "border-transparent"), name));
    const main = el("main", "min-w-0");
    const section = el("section", "py-10 sm:py-12");
    add(
      section,
      el("h2", "font-display text-2xl font-bold tracking-tight sm:text-[1.9rem]", "Snow at the stations"),
      el(
        "p",
        "mt-2 max-w-3xl leading-relaxed text-mute",
        `${COUNT_WORDS[stations.length]} automated SNOTEL stations on and near the mountain measure the snow every hour. ${lead} Read at ${fmt.when(NOW)}.`,
      ),
    );
    const body = el("div", "mt-6");
    const credit = el(
      "p",
      "mt-4 max-w-3xl text-sm leading-relaxed text-mute",
      "Readings: USDA NRCS SNOTEL, shown as the stations sent them, before NRCS checks them. A dashed line crosses a stretch with no reading. The sno-park depths are estimates worked out from these stations, not measurements.",
    );
    add(document.body, bar, add(column, add(grid, nav, add(main, add(section, body, credit)))));
    return body;
  };
  window.SN.deepest = stations.reduce((a, b) => (b.now.depth > a.now.depth ? b : a));
})();
