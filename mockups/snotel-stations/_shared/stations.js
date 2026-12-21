// Shared drawing code for the SNOTEL station mockups. Mockup only: the real
// build would split this into src/lib (pure rules) and src/client (views).
// Everything is built with createElement and textContent; nothing parses markup.
(function () {
  const D = window.SNOTEL_DATA;
  const SVG_NS = "http://www.w3.org/2000/svg";
  const HOUR = 3600e3;
  const DAY = 24 * HOUR;

  // ------------------------------------------------------------ small tools
  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }
  function svg(tag, attrs, text) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
    if (text != null) node.textContent = text;
    return node;
  }
  function add(parent, ...kids) {
    for (const kid of kids) if (kid) parent.appendChild(kid);
    return parent;
  }
  // Draw now, and again whenever the host's width changes.
  function onWidth(host, draw) {
    let drawn = -1;
    const redraw = () => {
      drawn = host.clientWidth;
      draw(drawn);
    };
    new ResizeObserver(() => host.clientWidth !== drawn && redraw()).observe(host);
    redraw();
    return redraw;
  }
  // Readings carry Pacific Standard Time with no zone, so they are held as if
  // UTC and read back the same way: the clock time is what the page shows.
  const time = (text) => Date.parse(text.replace(" ", "T") + (text.length > 10 ? ":00Z" : "T00:00:00Z"));
  const HOURS = D.hours.map(time);
  const DAYS = D.days.map(time);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const lastIndex = (values) => {
    for (let i = values.length - 1; i >= 0; i--) if (values[i] != null) return i;
    return -1;
  };
  const NOW = Math.max(...D.stations.map((s) => HOURS[lastIndex(s.hourly.temp)] ?? 0));
  const TODAY = DAYS[DAYS.length - 1];

  const fmt = {
    inches: (v) => (v == null ? "no reading" : `${Math.round(v)} in`),
    tenths: (v) => (v == null ? "no reading" : `${v.toFixed(1)} in`),
    degrees: (v) => (v == null ? "no reading" : `${Math.round(v)}°F`),
    feet: (v) => `${v.toLocaleString("en-US")} ft`,
    change(v) {
      if (v == null) return "no reading";
      const size = Math.abs(Math.round(v));
      return size === 0 ? "no change" : `${v > 0 ? "up" : "down"} ${size} in`;
    },
    day: (t) => `${MONTHS[new Date(t).getUTCMonth()]} ${new Date(t).getUTCDate()}`,
    weekday: (t) => WEEKDAYS[new Date(t).getUTCDay()],
    clock(t) {
      const hour = new Date(t).getUTCHours();
      return `${hour % 12 || 12} ${hour < 12 ? "AM" : "PM"}`;
    },
    when(t) {
      const sameDay = Math.floor(t / DAY) === Math.floor(NOW / DAY);
      return sameDay ? `${fmt.clock(t)} today` : `${fmt.day(t)}, ${fmt.clock(t)}`;
    },
    where(s) {
      const miles = s.miles < 10 ? s.miles.toFixed(1).replace(".0", "") : Math.round(s.miles);
      return s.miles < 5 ? `${s.compass} side, ${miles} mi from the summit` : `${miles} mi ${s.compass} of the summit`;
    },
    whereShort: (s) => (s.miles < 5 ? `${s.compass} side` : `${Math.round(s.miles)} mi ${s.compass}`),
  };

  // ------------------------------------------------------------ the readings
  // One list of [time, value] per measure, hourly where there is one.
  function points(times, values) {
    const out = [];
    values.forEach((v, i) => v != null && out.push([times[i], v]));
    return out;
  }
  // A depth more than this far from both the reading before it and the one
  // after it is a glitch (Surprise Lakes sent 32, 84, 7 on Dec 17) and is left out.
  // The build would use the scoring step's rule and its one setting instead
  // (STATION_SPIKE_IN in pipeline/src/pipeline/score_settings.py).
  const SPIKE_IN = 24;
  function withoutSpikes(list) {
    return list.filter((p, i) => {
      const before = list[i - 1];
      const after = list[i + 1];
      return !(before && after && Math.abs(p[1] - before[1]) > SPIKE_IN && Math.abs(p[1] - after[1]) > SPIKE_IN);
    });
  }
  function merged(daily, hourly) {
    const firstHour = hourly.length ? hourly[0][0] : Infinity;
    return daily.filter(([t]) => t < firstHour).concat(hourly);
  }
  function nearest(list, t, tolerance) {
    let best = null;
    for (const p of list) if (Math.abs(p[0] - t) <= tolerance && (!best || Math.abs(p[0] - t) < Math.abs(best[0] - t))) best = p;
    return best ? best[1] : null;
  }
  function dailyPrecip(station) {
    const total = merged(points(DAYS, station.daily.precip_total), points(HOURS, station.hourly.precip_total));
    const at = new Map(total);
    const out = [];
    for (let i = 0; i < DAYS.length; i++) {
      const start = at.get(DAYS[i]);
      const end = i + 1 < DAYS.length ? at.get(DAYS[i + 1]) : total.at(-1)[1];
      if (start != null && end != null && end >= start) out.push([DAYS[i], +(end - start).toFixed(1)]);
    }
    return out;
  }

  const STALE_AFTER = 12 * HOUR;
  const stations = D.stations
    .map((s) => {
      const depth = withoutSpikes(merged(points(DAYS, s.daily.depth), points(HOURS, s.hourly.depth)));
      const temp = points(HOURS, s.hourly.temp);
      const water = merged(points(DAYS, s.daily.water), points(HOURS, s.hourly.water));
      const total = points(HOURS, s.hourly.precip_total);
      const [depthTime, depthNow] = depth.at(-1);
      const before = (list, ago, tolerance) => nearest(list, list.at(-1)[0] - ago, tolerance);
      const lastDay = temp.filter(([t]) => t > NOW - DAY).map((p) => p[1]);
      const yesterday = before(depth, DAY, 6 * HOUR);
      const lastWeek = before(depth, 7 * DAY, DAY);
      return {
        ...s,
        depth,
        temp,
        precip: dailyPrecip(s),
        highLow: DAYS.map((t, i) => [t, s.daily.low[i], s.daily.high[i]]).filter((r) => r[1] != null && r[2] != null),
        now: {
          depth: depthNow,
          depthTime,
          depthStale: NOW - depthTime > STALE_AFTER,
          change24: yesterday == null ? null : depthNow - yesterday,
          change7d: lastWeek == null ? null : depthNow - lastWeek,
          temp: temp.at(-1)[1],
          low24: Math.min(...lastDay),
          high24: Math.max(...lastDay),
          water: water.at(-1)[1],
          precip24: +(total.at(-1)[1] - before(total, DAY, 3 * HOUR)).toFixed(1),
          precip7d: +(total.at(-1)[1] - before(total, 7 * DAY, 6 * HOUR)).toFixed(1),
          precipSeason: total.at(-1)[1],
        },
      };
    })
    .sort((a, b) => b.elev_ft - a.elev_ft);
  const byKey = Object.fromEntries(stations.map((s) => [s.key, s]));
  const DEPTH_TOP = Math.ceil(Math.max(...stations.flatMap((s) => s.depth.map((p) => p[1]))) / 12) * 12;

  const RANGES = [
    { id: "week", label: "7 days", from: NOW - 7 * DAY },
    { id: "weeks", label: "6 weeks", from: TODAY - 41 * DAY },
    { id: "season", label: "Whole season", from: DAYS[0] },
  ];
  const rangeOf = (id) => RANGES.find((r) => r.id === id);
  const END = TODAY + DAY;

  // ------------------------------------------------------------ controls
  // The site's pill switch (the snow depth chart's "Last 6 weeks / Whole season").
  function pillSwitch(label, options, value, onChange) {
    const group = el("div", "flex shrink-0 rounded-full border border-line bg-sheet p-1 text-sm");
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", label);
    const paint = () =>
      [...group.children].forEach((b) => {
        const on = b.dataset.id === value;
        b.setAttribute("aria-pressed", on);
        b.className =
          "cursor-pointer rounded-full px-3 py-1 font-medium whitespace-nowrap focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus " +
          (on ? "bg-ink text-sheet" : "text-mute hover:text-ink");
      });
    for (const option of options) {
      const button = el("button", "", option.label);
      button.type = "button";
      button.dataset.id = option.id;
      button.addEventListener("click", () => {
        value = option.id;
        paint();
        onChange(value);
      });
      group.appendChild(button);
    }
    paint();
    return group;
  }
  function changeChip(v) {
    if (v == null) return null;
    const rising = v != null && Math.round(v) > 0;
    const falling = v != null && Math.round(v) < 0;
    const chip = el(
      "span",
      "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap " +
        (rising ? "bg-ice text-cyan-dim" : falling ? "bg-rose-wash text-rose-dim" : "bg-night-shade text-mute"),
    );
    if (rising || falling) {
      const arrow = svg("svg", { viewBox: "0 0 10 10", class: "size-2.5", "aria-hidden": "true" });
      add(arrow, svg("path", { d: rising ? "M5 1l4 5H6v3H4V6H1z" : "M5 9l4-5H6V1H4v3H1z", fill: "currentColor" }));
      chip.appendChild(arrow);
    }
    chip.appendChild(document.createTextNode(fmt.change(v)));
    return chip;
  }

  // ------------------------------------------------------------ chart parts
  // A line through the points, solid where readings follow each other and
  // dashed across a gap, so a missing stretch never looks measured.
  function gapLine(list, x, y, gap, attrs) {
    const group = svg("g", { fill: "none", "stroke-linejoin": "round", "stroke-linecap": "round", ...attrs });
    let solid = "";
    let dashed = "";
    list.forEach((p, i) => {
      const at = `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`;
      if (i === 0) return (solid += `M${at}`);
      if (p[0] - list[i - 1][0] > gap) {
        dashed += `M${x(list[i - 1][0]).toFixed(1)},${y(list[i - 1][1]).toFixed(1)}L${at}`;
        solid += `M${at}`;
      } else solid += `L${at}`;
    });
    add(group, svg("path", { d: solid }), dashed && svg("path", { d: dashed, "stroke-dasharray": "2 4", opacity: "0.75" }));
    return group;
  }
  function areaUnder(list, x, y, base, fill) {
    if (list.length < 2) return null;
    const d = list.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
    return svg("path", { d: `${d}L${x(list.at(-1)[0]).toFixed(1)},${base}L${x(list[0][0]).toFixed(1)},${base}Z`, fill });
  }
  function timeTicks(range) {
    const ticks = [];
    for (let t = Math.ceil(range.from / DAY) * DAY; t <= END; t += DAY) {
      const date = new Date(t);
      if (range.id === "week") ticks.push([t, `${fmt.weekday(t)} ${date.getUTCDate()}`]);
      else if (range.id === "weeks" && date.getUTCDay() === 1) ticks.push([t, fmt.day(t)]);
      else if (range.id === "season" && date.getUTCDate() === 1) ticks.push([t, MONTHS[date.getUTCMonth()]]);
    }
    return ticks;
  }
  const niceTop = (max, step) => Math.max(step, Math.ceil(max / step) * step);

  let stripCount = 0;
  // One strip of a chart: grid, a y axis of three ticks at the right edge,
  // and whatever the draw callback puts in it.
  function strip(width, height, range, yMin, yMax, unit, draw, opts = {}) {
    const pad = opts.leftAxis ? { l: 26, r: 4, t: 6, b: opts.axis ? 18 : 4 } : { l: 2, r: 34, t: 6, b: opts.axis ? 18 : 4 };
    const node = svg("svg", { width, height, viewBox: `0 0 ${width} ${height}`, class: "block overflow-visible" });
    const x = (t) => pad.l + ((t - range.from) / (END - range.from)) * (width - pad.l - pad.r);
    const y = (v) => pad.t + (1 - (v - yMin) / (yMax - yMin)) * (height - pad.t - pad.b);
    const ticks = timeTicks(range);
    for (const [t] of ticks)
      add(node, svg("line", { x1: x(t), x2: x(t), y1: pad.t, y2: height - pad.b, stroke: "var(--color-grid)" }));
    for (const v of opts.yTicks ?? [yMin, (yMin + yMax) / 2, yMax]) {
      add(
        node,
        svg("line", { x1: pad.l, x2: width - pad.r, y1: y(v), y2: y(v), stroke: "var(--color-grid)" }),
        svg("text", { x: opts.leftAxis ? pad.l - 6 : width - pad.r + 6, y: y(v) + 3.5, "text-anchor": opts.leftAxis ? "end" : "start", "font-size": 10.5, fill: "var(--color-mute)" }, `${Math.round(v)}${unit}`),
      );
    }
    stripCount += 1;
    const clip = svg("clipPath", { id: `plot-${stripCount}` });
    add(clip, svg("rect", { x: pad.l, y: 0, width: width - pad.l - pad.r + 6, height }));
    const plot = svg("g", { "clip-path": `url(#plot-${stripCount})` });
    add(node, clip, plot);
    draw(plot, x, y, pad, node);
    if (opts.axis) {
      let lastRight = -Infinity;
      for (const [t, label] of ticks) {
        const at = x(t) + 3;
        if (at < lastRight + 6 || at > width - pad.r - 24) continue;
        add(node, svg("text", { x: at, y: height - 4, "font-size": 10.5, fill: "var(--color-mute)" }, label));
        lastRight = at + label.length * 5.6;
      }
    }
    return { node, plot, x, y, pad };
  }

  const within = (list, range) => list.filter((p) => p[0] >= range.from - DAY && p[0] <= END);
  const gapFor = (range) => (range.id === "week" ? 6 * HOUR : 2 * DAY);

  function depthStrip(station, width, height, range, opts = {}) {
    const list = within(station.depth, range);
    const top = opts.top ?? niceTop(Math.max(...list.map((p) => p[1]), 6) * 1.08, 12);
    return strip(width, height, range, 0, top, "", (node, x, y, pad) => {
      const base = height - pad.b;
      add(
        node,
        areaUnder(list, x, y, base, "var(--color-cyan-band)"),
        gapLine(list, x, y, gapFor(range), { stroke: "var(--color-cyan-dim)", "stroke-width": 2 }),
        svg("circle", { cx: x(list.at(-1)[0]), cy: y(list.at(-1)[1]), r: 4, fill: "var(--color-cyan-dim)", stroke: "var(--color-sheet)", "stroke-width": 2 }),
      );
    }, opts);
  }
  function tempStrip(station, width, height, range, opts = {}) {
    const hourly = range.id === "week";
    const rows = within(station.highLow, range);
    const line = within(station.temp, range);
    const all = hourly ? line.map((p) => p[1]) : rows.flatMap((r) => [r[1], r[2]]);
    const yMin = opts.yMin ?? Math.floor((Math.min(...all, 30) - 2) / 10) * 10;
    const yMax = opts.yMax ?? Math.ceil((Math.max(...all, 34) + 2) / 10) * 10;
    return strip(width, height, range, yMin, yMax, "°", (node, x, y, pad, outer) => {
      if (hourly) {
        add(node, gapLine(line, x, y, 6 * HOUR, { stroke: "var(--color-ink-soft)", "stroke-width": 1.75 }));
      } else {
        // A ribbon from each day's low to its high.
        const at = (r, i) => `${x(r[0] + DAY / 2).toFixed(1)},${y(r[i]).toFixed(1)}`;
        const highs = rows.map((r) => at(r, 2));
        const lows = rows.map((r) => at(r, 1));
        add(
          node,
          svg("path", { d: `M${highs.join("L")}L${lows.reverse().join("L")}Z`, fill: "var(--color-ink-soft)", opacity: "0.22" }),
          svg("path", { d: `M${highs.join("L")}`, fill: "none", stroke: "var(--color-ink-soft)", "stroke-width": 1.25 }),
          svg("path", { d: `M${lows.reverse().join("L")}`, fill: "none", stroke: "var(--color-ink-soft)", "stroke-width": 1.25 }),
        );
      }
      add(
        node,
        svg("line", { x1: pad.l, x2: width - pad.r, y1: y(32), y2: y(32), stroke: "var(--color-freezing)", "stroke-width": 1.25, "stroke-dasharray": "5 4" }),
      );
      add(outer, svg("text", { x: width - pad.r + 6, y: y(32) + 3.5, "font-size": 10.5, "font-weight": 600, fill: "var(--color-freezing)" }, "32°"));
    }, { ...opts, yTicks: [yMin, yMax] });
  }
  function precipStrip(station, width, height, range, opts = {}) {
    const list = station.precip.filter((p) => p[0] >= range.from - DAY / 2);
    const top = opts.top ?? niceTop(Math.max(...list.map((p) => p[1]), 1), 1);
    return strip(width, height, range, 0, top, "", (node, x, y, pad) => {
      const base = height - pad.b;
      const barWidth = Math.max(1.5, Math.min(22, (x(DAY) - x(0)) * 0.62));
      for (const [t, v] of list) {
        if (v <= 0 || x(t + DAY / 2) < pad.l) continue;
        add(node, svg("rect", { x: x(t + DAY / 2) - barWidth / 2, y: y(v), width: barWidth, height: base - y(v), rx: Math.min(3, barWidth / 2), fill: "var(--color-rain)" }));
      }
    }, { ...opts, yTicks: [0, top] });
  }

  // What each strip says at a moment in time.
  function readingAt(station, t, range) {
    const day = Math.floor(t / DAY) * DAY;
    const hourly = range.id === "week";
    const row = station.highLow.find((r) => r[0] === day);
    const rain = station.precip.find((p) => p[0] === day);
    return {
      when: hourly ? `${fmt.weekday(t)} ${fmt.day(t)}, ${fmt.clock(t)}` : `${fmt.weekday(day)} ${fmt.day(day)}`,
      depth: fmt.inches(nearest(station.depth, t, hourly ? 3 * HOUR : DAY)),
      temp: hourly ? fmt.degrees(nearest(station.temp, t, 2 * HOUR)) : row ? `${Math.round(row[1])}° to ${Math.round(row[2])}°F` : "no reading",
      precip: rain ? `${rain[1].toFixed(1)} in that day` : "no reading",
    };
  }

  // ------------------------------------------------------------ one station, in full
  // Three strips on one time axis (depth, temperature, precipitation), a range
  // switch, and a readout that follows a finger or the pointer.
  function historyChart(host, station, state, onRange) {
    host.textContent = "";
    const range = rangeOf(state.range);
    const head = el("div", "flex flex-wrap items-center justify-between gap-x-4 gap-y-2");
    const when = el("p", "text-sm text-mute");
    add(head, pillSwitch("Time range", RANGES, state.range, onRange), when);
    const body = el("div", "relative mt-3 w-full touch-pan-y overflow-hidden select-none");
    add(host, head, body);

    const rows = [
      { key: "depth", title: "Snow depth, in", height: 132, make: depthStrip },
      { key: "temp", title: range.id === "week" ? "Temperature" : "Temperature, each day's low to high", height: 84, make: tempStrip },
      { key: "precip", title: "Rain and melted snow each day, in", height: 82, make: precipStrip, axis: true },
    ];
    const values = {};
    onWidth(host, (width) => {
      body.textContent = "";
      if (!width) return;
      const cursor = el("div", "pointer-events-none absolute top-0 bottom-5 w-px bg-ink opacity-0");
      let frame;
      for (const row of rows) {
        const label = el("div", "mt-2 flex items-baseline justify-between gap-3 text-xs first:mt-0");
        values[row.key] = el("span", "font-semibold text-ink tabular-nums");
        add(label, el("span", "text-mute", row.title), values[row.key]);
        const made = row.make(station, width, row.height, range, { axis: row.axis });
        frame = made;
        add(body, label, made.node);
      }
      add(body, cursor);
      const show = (t) => {
        const r = readingAt(station, t, range);
        when.textContent = t == null ? "" : r.when;
        values.depth.textContent = r.depth;
        values.temp.textContent = r.temp;
        values.precip.textContent = r.precip;
      };
      const rest = () => {
        const n = station.now;
        cursor.style.opacity = 0;
        when.textContent = `Drag across the chart to read any ${range.id === "week" ? "hour" : "day"}`;
        values.depth.textContent = n.depthStale ? `${fmt.inches(n.depth)} on ${fmt.day(n.depthTime)}` : `${fmt.inches(n.depth)} now`;
        values.temp.textContent = `${fmt.degrees(n.temp)} now`;
        values.precip.textContent = `${fmt.tenths(n.precip24)} over 24 hours`;
      };
      body.onpointermove = body.onpointerdown = (event) => {
        const box = body.getBoundingClientRect();
        const px = Math.max(frame.pad.l, Math.min(event.clientX - box.left, width - frame.pad.r));
        const t = range.from + ((px - frame.pad.l) / (width - frame.pad.l - frame.pad.r)) * (END - range.from);
        const snapped = Math.min(NOW, Math.round(t / HOUR) * HOUR);
        cursor.style.left = `${frame.x(range.id === "week" ? snapped : Math.floor(snapped / DAY) * DAY + DAY / 2)}px`;
        cursor.style.opacity = 0.35;
        show(snapped);
      };
      body.onpointerleave = rest;
      rest();
    });
  }

  function reading(label, value, note) {
    const cell = el("div", "min-w-0");
    add(cell, el("dt", "text-xs text-mute", label), el("dd", "mt-0.5 font-display text-xl font-bold text-ink tabular-nums", value));
    if (note) add(cell, typeof note === "string" ? el("dd", "mt-0.5 text-xs text-mute", note) : add(el("dd", "mt-1"), note));
    return cell;
  }
  function readings(station, className) {
    const n = station.now;
    const list = el("dl", className ?? "grid grid-cols-2 gap-x-4 gap-y-4 @xl:grid-cols-4");
    add(
      list,
      reading("Snow depth", fmt.inches(n.depth), n.depthStale ? `last read ${fmt.day(n.depthTime)}, none since` : (changeChip(n.change24) ?? "no reading 24 hours ago to compare")),
      reading("Temperature", fmt.degrees(n.temp), `${Math.round(n.low24)}° to ${Math.round(n.high24)}° in 24 hours`),
      reading("Water in the snow", fmt.tenths(n.water), "if it all melted"),
      reading("Precipitation", fmt.tenths(n.precip24), `rain and melted snow in 24 hours, ${n.precip7d.toFixed(1)} in over 7 days`),
    );
    return list;
  }
  function staleNote(station) {
    if (!station.now.depthStale) return null;
    return el(
      "p",
      "mt-3 rounded-lg bg-rose-wash px-3 py-2 text-sm text-rose-dim",
      `No snow depth from this station since ${fmt.when(station.now.depthTime)}. The other readings are current.`,
    );
  }
  function detail(host, station, state, onRange, opts = {}) {
    host.textContent = "";
    host.classList.add("@container");
    if (!opts.noTitle) {
      const title = el("div", "flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1");
      add(title, el("h3", "font-display text-xl font-bold text-ink", station.name), el("p", "text-sm text-mute", `${fmt.feet(station.elev_ft)}, ${fmt.where(station)}`));
      add(host, title);
    }
    add(host, add(el("div", opts.noTitle ? "" : "mt-4"), readings(station)), opts.noStaleNote ? null : staleNote(station));
    const chart = el("div", "mt-5 border-t border-line pt-4");
    add(host, chart);
    historyChart(chart, station, state, onRange);
    const link = el("a", "mt-3 inline-block text-sm text-cyan-dim underline underline-offset-2", `${station.name} at NRCS`);
    link.href = `https://wcc.sc.egov.usda.gov/nwcc/site?sitenum=${station.site}`;
    add(host, link);
  }

  // A small depth line for a row: the last two weeks on a scale all six share.
  function spark(station, width, height) {
    const from = NOW - 14 * DAY;
    const list = station.depth.filter((p) => p[0] >= from);
    const x = (t) => 2 + ((t - from) / (NOW - from)) * (width - 8);
    const y = (v) => 3 + (1 - v / DEPTH_TOP) * (height - 6);
    const node = svg("svg", { width, height, viewBox: `0 0 ${width} ${height}`, class: "block shrink-0", role: "img", "aria-label": `Snow depth over the last two weeks, now ${fmt.inches(station.now.depth)}` });
    add(
      node,
      svg("line", { x1: 0, x2: width, y1: height - 3, y2: height - 3, stroke: "var(--color-line)" }),
      areaUnder(list, x, y, height - 3, "var(--color-cyan-band)"),
      gapLine(list, x, y, 12 * HOUR, { stroke: "var(--color-cyan-dim)", "stroke-width": 1.75 }),
      svg("circle", { cx: x(list.at(-1)[0]), cy: y(list.at(-1)[1]), r: 3, fill: "var(--color-cyan-dim)" }),
    );
    return node;
  }

  // ------------------------------------------------------------ where they are
  function hit(group, station, onSelect) {
    group.setAttribute("role", "button");
    group.setAttribute("tabindex", "0");
    group.setAttribute("aria-label", `${station.name}, ${fmt.feet(station.elev_ft)}, ${fmt.inches(station.now.depth)}`);
    group.setAttribute("class", "cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus");
    group.addEventListener("click", () => onSelect(station.key));
    group.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        onSelect(station.key);
      }
    });
  }

  // The ground from the south, west to east, with no perspective: the highest
  // ground in each column of the map. Each station is a stake planted at its
  // own elevation, as tall as its snow is deep. A sno-park's stake is hollow,
  // since its depth is an estimate. Every station is drawn the same way,
  // whichever side of the mountain it is on: the map above says which side.
  // Where a number sits when a neighbor crowds the spot above its stake, on a
  // narrow drawing and on a wide one, and where a name sits on a wide one.
  const NUMBER_SIDE = { jl: "right", pc: "right", sp: "left", marble: "left" };
  const NUMBER_SIDE_WIDE = { jl: "right", pc: "right", sp: "right", marble: "right" };
  const NAME_SIDE_WIDE = { sw: "left", sc: "left", jl: "right", sp: "under, to the left" };
  function profile(host, state, onSelect, opts = {}) {
    return onWidth(host, (width) => {
      host.textContent = "";
      if (!width) return;
      const wide = width >= 640;
      const height = opts.height ?? (wide ? 320 : 230);
      const pad = { t: wide ? 34 : 30, b: 22 };
      const low = 1000;
      const high = 8600;
      const x = (f) => f * width;
      const y = (ft) => pad.t + (1 - (ft - low) / (high - low)) * (height - pad.t - pad.b);
      // How many times taller a height is drawn than a distance of the same length.
      const acrossPerKm = width / D.map.width_km;
      const upPerKm = (height - pad.t - pad.b) / ((high - low) * 0.0003048);
      opts.onStretch?.(upPerKm / acrossPerKm);

      host.style.minHeight = `${height}px`;
      const node = svg("svg", { width, height, viewBox: `0 0 ${width} ${height}`, class: "block" });
      const defs = svg("defs");
      const fade = svg("linearGradient", { id: "peak-fill", x1: 0, y1: 0, x2: 0, y2: 1 });
      add(fade, svg("stop", { offset: "0", "stop-color": "var(--color-peak-top)" }), svg("stop", { offset: "1", "stop-color": "var(--color-peak-foot)" }));
      add(node, add(defs, fade));
      const ridge = `M0,${height - pad.b}` + D.skyline.map(([f, ft]) => `L${x(f).toFixed(1)},${y(ft).toFixed(1)}`).join("") + `L${width},${height - pad.b}Z`;
      for (const ft of [2000, 4000, 6000, 8000])
        add(
          node,
          svg("line", { x1: 0, x2: width, y1: y(ft), y2: y(ft), stroke: "var(--color-grid)" }),
          svg("text", { x: width - 6, y: y(ft) - 4, "text-anchor": "end", "font-size": 10.5, fill: "var(--color-mute)" }, fmt.feet(ft)),
        );

      const perInch = (wide ? 70 : 56) / DEPTH_TOP;
      const halo = { stroke: "var(--color-sheet)", "stroke-width": 3, "paint-order": "stroke", "stroke-linejoin": "round" };
      const numberAt = (key, cx, top, foot) => {
        const side = (wide ? NUMBER_SIDE_WIDE : NUMBER_SIDE)[key];
        if (side === "right") return { x: cx + 9, y: Math.min(top + 9, foot - 2), "text-anchor": "start" };
        if (side === "left") return { x: cx - 9, y: Math.min(top + 9, foot - 2), "text-anchor": "end" };
        return { x: cx, y: top - 8, "text-anchor": "middle" };
      };
      const nameAt = (key, cx, foot) => {
        const side = NAME_SIDE_WIDE[key];
        if (side === "left") return { x: cx - 10, y: foot + 4, "text-anchor": "end" };
        if (side === "right") return { x: cx + 10, y: foot + 4, "text-anchor": "start" };
        if (side === "under, to the left") return { x: cx + 4, y: foot + 17, "text-anchor": "end" };
        return { x: cx, y: foot + 17, "text-anchor": "middle" };
      };
      const stationGroup = (s) => {
        const on = s.key === state.selected;
        const cx = x(s.fx);
        const foot = y(s.elev_ft);
        const top = foot - Math.max(3, s.now.depth * perInch);
        const group = svg("g");
        const stroke = on ? "var(--color-cyan-dim)" : "var(--color-ink-soft)";
        const line = { x1: cx, x2: cx, y1: foot, y2: top, stroke, "stroke-width": on ? 6 : 4.5, "stroke-linecap": "round" };
        if (s.now.depthStale) line["stroke-dasharray"] = "1 8";
        if (opts.guide && on) add(group, svg("line", { x1: cx, x2: cx, y1: 0, y2: top - 22, stroke: "var(--color-cyan-dim)", "stroke-dasharray": "2 4", opacity: "0.7" }));
        add(
          group,
          svg("rect", { x: cx - 22, y: top - 22, width: 44, height: foot - top + 34, fill: "transparent" }),
          svg("line", line),
          svg("circle", { cx, cy: foot, r: on ? 5.5 : 4.5, fill: "var(--color-sheet)", stroke, "stroke-width": 2 }),
          svg("text", { ...numberAt(s.key, cx, top, foot), "font-size": on ? 14 : 12, "font-weight": 700, fill: on ? "var(--color-cyan-dim)" : s.now.depthStale ? "var(--color-mute)" : "var(--color-ink)", ...halo }, Math.round(s.now.depth)),
          wide && svg("text", { ...nameAt(s.key, cx, foot), "font-size": 10.5, "font-weight": on ? 600 : 400, fill: on ? "var(--color-cyan-dim)" : "var(--color-ink-soft)", ...halo }, s.name),
        );
        hit(group, s, onSelect);
        return group;
      };
      // The selected stake is drawn last so it sits on top.
      const order = [...stations].sort((a, b) => (a.key === state.selected) - (b.key === state.selected));

      add(
        node,
        svg("path", { d: ridge, fill: "url(#peak-fill)", stroke: "var(--color-median)", "stroke-width": 1 }),
        svg("line", { x1: 0, x2: width, y1: height - pad.b, y2: height - pad.b, stroke: "var(--color-line)" }),
        svg("text", { x: 8, y: height - 6, "font-size": 10.5, fill: "var(--color-mute)" }, "West"),
        svg("text", { x: width - 8, y: height - 6, "text-anchor": "end", "font-size": 10.5, fill: "var(--color-mute)" }, "East"),
        svg("text", { x: width / 2, y: height - 6, "text-anchor": "middle", "font-size": 10.5, fill: "var(--color-mute)" }, `Looking north, ${Math.round(D.map.width_km * 0.621)} mi across`),
        svg("text", { x: x(D.summit.fx) + (wide ? 34 : 26), y: y(D.summit.elev_ft) + 12, "font-size": 11.5, "font-weight": 600, fill: "var(--color-ink)" }, wide ? `Mount St. Helens, ${fmt.feet(D.summit.elev_ft)}` : fmt.feet(D.summit.elev_ft)),
      );
      // Sno-parks: a hollow stake and a hollow diamond, since the depth is an estimate.
      for (const park of D.parks) {
        const cx = x(park.fx);
        const foot = y(park.elev_ft);
        const top = foot - Math.max(3, park.estimate_in * perInch);
        add(
          node,
          svg("rect", { x: cx - 3, y: top - 3, width: 6, height: foot - top + 3, rx: 3, fill: "var(--color-sheet)", stroke: "var(--color-ink-soft)", "stroke-width": 1.5 }),
          svg("rect", { x: cx - 4.5, y: foot - 4.5, width: 9, height: 9, rx: 1.5, fill: "var(--color-sheet)", stroke: "var(--color-ink)", "stroke-width": 1.75, transform: `rotate(45 ${cx} ${foot})` }),
          svg("text", { ...numberAt(park.key, cx, top - 3, foot), "font-size": 12, "font-weight": 500, "font-style": "italic", fill: "var(--color-ink-soft)", ...halo }, Math.round(park.estimate_in)),
          wide && svg("text", { x: cx, y: foot + 21, "text-anchor": "middle", "font-size": 10.5, fill: "var(--color-ink-soft)", ...halo }, park.name.replace(" Sno-Park", "")),
        );
      }
      for (const s of order) add(node, stationGroup(s));
      add(host, node);
    });
  }

  // The relief map, north up. On a wide map each station is a pin with its
  // depth inside; on a narrow one the stations crowd, so each is a dot with
  // its depth beside it. A sno-park is a hollow diamond with its estimate.
  const LABEL_SIDE = { sw: "left", jl: "right", sc: "below", pc: "below", sm: "above", sl: "above", sp: "right" };
  const DOT_NUMBER_SIDE = { sc: "left", sw: "left", sp: "right", jl: "right", pc: "right", sm: "right", sl: "left", marble: "left", lonebutte: "right" };
  function map(host, state, onSelect, opts = {}) {
    host.textContent = "";
    const frame = el("div", "relative w-full overflow-hidden " + (opts.rounded ?? "rounded-lg"));
    const tall = D.map.height_km / D.map.width_km;
    frame.style.aspectRatio = `${D.map.width_km} / ${D.map.height_km}`;
    const picture = document.createElement("picture");
    const dark = document.createElement("source");
    dark.media = "(prefers-color-scheme: dark)";
    dark.srcset = "_shared/relief-dark.webp";
    const image = el("img", "absolute inset-0 size-full object-cover");
    image.src = "_shared/relief-light.webp";
    image.alt = "";
    add(frame, add(picture, dark, image));
    const layer = svg("svg", { class: "absolute inset-0 size-full overflow-visible" });
    add(frame, layer);
    add(host, frame);
    return onWidth(frame, (width) => {
      layer.textContent = "";
      const height = width * tall;
      if (!width) return;
      layer.setAttribute("viewBox", `0 0 ${width} ${height}`);
      const small = opts.small;
      const dots = small || width < 480;
      const names = !dots && (opts.names ?? width >= 760);
      const halo = { stroke: "var(--color-sheet)", "stroke-width": 3.5, "paint-order": "stroke", "stroke-linejoin": "round" };
      const beside = (key, px, py, reach) => {
        const side = DOT_NUMBER_SIDE[key];
        return side === "left" ? { x: px - reach, y: py + 4, "text-anchor": "end" } : { x: px + reach, y: py + 4, "text-anchor": "start" };
      };
      const sx = D.summit.fx * width;
      const sy = D.summit.fy * height;
      add(
        layer,
        svg("path", { d: `M${sx},${sy - 7}l7,12h-14z`, fill: "var(--color-ink)", stroke: "var(--color-sheet)", "stroke-width": 1.5 }),
        !dots && svg("text", { x: sx, y: sy - 12, "text-anchor": "middle", "font-size": 11, "font-weight": 600, fill: "var(--color-ink)", ...halo }, names ? "Mount St. Helens" : "Summit"),
      );
      for (const park of D.parks) {
        const px = park.fx * width;
        const py = park.fy * height;
        const estimate = Math.round(park.estimate_in);
        const side = dots ? 8 : 19;
        add(layer, svg("rect", { x: px - side / 2, y: py - side / 2, width: side, height: side, rx: dots ? 1.5 : 3, fill: "var(--color-sheet)", stroke: "var(--color-ink)", "stroke-width": 1.75, transform: `rotate(45 ${px} ${py})` }));
        if (small) continue;
        if (dots) add(layer, svg("text", { ...beside(park.key, px, py, 10), "font-size": 12, "font-weight": 500, "font-style": "italic", fill: "var(--color-ink)", ...halo }, estimate));
        else
          add(
            layer,
            svg("text", { x: px, y: py + 4, "text-anchor": "middle", "font-size": 11.5, "font-weight": 500, "font-style": "italic", fill: "var(--color-ink)" }, estimate),
            svg("text", { x: px, y: park.fy > 0.85 ? py - 19 : py + 28, "text-anchor": "middle", "font-size": 10.5, fill: "var(--color-ink)", ...halo }, names ? park.name : park.name.replace(" Sno-Park", "")),
          );
      }
      const order = [...stations].sort((a, b) => (a.key === state.selected) - (b.key === state.selected));
      for (const s of order) {
        const on = s.key === state.selected;
        const px = s.fx * width;
        const py = s.fy * height;
        const r = dots ? (on ? 7 : 5) : (names ? 12.5 : 11) + (on ? 2 : 0);
        const group = svg("g");
        const disc = { cx: px, cy: py, r, fill: on ? "var(--color-cyan-dim)" : "var(--color-sheet)", stroke: on ? "var(--color-sheet)" : "var(--color-cyan-dim)", "stroke-width": 2 };
        if (s.now.depthStale && !small) disc["stroke-dasharray"] = "3 3";
        if (opts.guide && on) add(group, svg("line", { x1: px, x2: px, y1: py + r + 2, y2: height, stroke: "var(--color-cyan-dim)", "stroke-dasharray": "2 4", opacity: "0.85" }));
        add(group, svg("circle", { cx: px, cy: py, r: dots ? 14 : 22, fill: "transparent" }), svg("circle", disc));
        const depth = Math.round(s.now.depth);
        if (dots && !small) add(group, svg("text", { ...beside(s.key, px, py, r + 4), "font-size": on ? 13.5 : 12, "font-weight": 700, fill: on ? "var(--color-cyan-dim)" : s.now.depthStale ? "var(--color-mute)" : "var(--color-ink)", ...halo }, depth));
        if (!dots) {
          add(group, svg("text", { x: px, y: py + 4.5, "text-anchor": "middle", "font-size": on ? 13.5 : 12, "font-weight": 700, fill: on ? "var(--color-sheet)" : "var(--color-ink)" }, depth));
          if (names || on) {
            const at = { left: [px - r - 6, py + 4, "end"], right: [px + r + 6, py + 4, "start"], above: [px, py - r - 6, "middle"], below: [px, py + r + 14, "middle"] }[LABEL_SIDE[s.key]];
            add(group, svg("text", { x: at[0], y: at[1], "text-anchor": at[2], "font-size": 11.5, "font-weight": 600, fill: "var(--color-ink)", ...halo }, names ? `${s.name}, ${fmt.feet(s.elev_ft)}` : s.name));
          }
        }
        hit(group, s, onSelect);
        add(layer, group);
      }
      if (small) return;
      // A scale bar (5 miles) and which way is up.
      const five = (5 / (D.map.width_km * 0.621371)) * width;
      add(
        layer,
        svg("path", { d: `M12,${height - 14}v4h${five}v-4`, fill: "none", stroke: "var(--color-ink)", "stroke-width": 1.5 }),
        svg("text", { x: 12 + five + 6, y: height - 9, "font-size": 10.5, fill: "var(--color-ink)", ...halo }, "5 mi"),
        svg("text", { x: width - 10, y: 16, "text-anchor": "end", "font-size": 10.5, fill: "var(--color-ink)", ...halo }, "North is up"),
      );
    });
  }

  // A thumbnail of where one station is among the others: dots and the summit.
  function locator(station, size = 44) {
    const height = (size * D.map.height_km) / D.map.width_km;
    const node = svg("svg", { width: size, height: height + 8, viewBox: `-4 -4 ${size + 8} ${height + 8}`, class: "block shrink-0", "aria-hidden": "true" });
    add(node, svg("rect", { x: -4, y: -4, width: size + 8, height: height + 8, rx: 5, fill: "var(--color-night-shade)" }));
    add(node, svg("path", { d: `M${D.summit.fx * size},${D.summit.fy * height - 5}l5,8.5h-10z`, fill: "var(--color-mute)" }));
    for (const s of stations) {
      if (s.key === station.key) continue;
      add(node, svg("circle", { cx: s.fx * size, cy: s.fy * height, r: 2.25, fill: "var(--color-today)" }));
    }
    add(node, svg("circle", { cx: station.fx * size, cy: station.fy * height, r: 4.5, fill: "var(--color-cyan-dim)", stroke: "var(--color-sheet)", "stroke-width": 1.5 }));
    return node;
  }

  // All six depth lines in one chart: the chosen one in color, the rest quiet.
  function sixLines(host, state, onSelect) {
    return onWidth(host, (width) => {
      host.textContent = "";
      if (!width) return;
      const range = rangeOf(state.range);
      const wide = width >= 520;
      const height = wide ? 340 : 260;
      const labelRoom = wide ? 156 : 40;
      const made = strip(width - labelRoom, height, range, 0, DEPTH_TOP, "", () => {}, { axis: true, leftAxis: true, yTicks: [0, DEPTH_TOP / 4, DEPTH_TOP / 2, (3 * DEPTH_TOP) / 4, DEPTH_TOP] });
      const node = made.node;
      node.setAttribute("width", width);
      node.setAttribute("viewBox", `0 0 ${width} ${height}`);
      const ends = [];
      const order = [...stations].sort((a, b) => (a.key === state.selected) - (b.key === state.selected));
      for (const s of order) {
        const on = s.key === state.selected;
        const list = within(s.depth, range);
        const group = gapLine(list, made.x, made.y, gapFor(range), { stroke: on ? "var(--color-cyan-dim)" : "var(--color-today)", "stroke-width": on ? 2.75 : 1.5 });
        const wideHit = svg("path", { d: list.map((p, i) => `${i ? "L" : "M"}${made.x(p[0]).toFixed(1)},${made.y(p[1]).toFixed(1)}`).join(""), stroke: "transparent", "stroke-width": 16, fill: "none" });
        add(group, wideHit);
        hit(group, s, onSelect);
        add(made.plot, group);
        ends.push({ s, on, x: made.x(list.at(-1)[0]), y: made.y(list.at(-1)[1]) });
      }
      // Name each line at its end, nudged apart where two would overlap.
      ends.sort((a, b) => a.y - b.y);
      const gap = wide ? 15 : 14;
      ends.forEach((e, i) => (e.ly = i ? Math.max(e.y, ends[i - 1].ly + gap) : e.y));
      const overflow = ends.at(-1).ly - (height - 26);
      if (overflow > 0) ends.forEach((e) => (e.ly -= overflow));
      for (const e of ends) {
        const lx = width - labelRoom + 18;
        add(
          node,
          svg("circle", { cx: e.x, cy: e.y, r: e.on ? 4.5 : 3, fill: e.on ? "var(--color-cyan-dim)" : "var(--color-today)", stroke: "var(--color-sheet)", "stroke-width": 1.5 }),
          svg("path", { d: `M${e.x + 6},${e.y}L${lx - 4},${e.ly}`, stroke: "var(--color-line)", fill: "none" }),
          svg("text", { x: lx, y: e.ly + 4, "font-size": 11.5, "font-weight": e.on ? 700 : 400, fill: e.on ? "var(--color-cyan-dim)" : "var(--color-ink-soft)" }, wide ? `${e.s.name} ${Math.round(e.s.now.depth)} in` : `${Math.round(e.s.now.depth)}`),
        );
      }
      add(host, node);
    });
  }

  window.SN = {
    onWidth,
    D,
    stations,
    byKey,
    fmt,
    el,
    add,
    svg,
    NOW,
    DEPTH_TOP,
    RANGES,
    rangeOf,
    pillSwitch,
    changeChip,
    spark,
    readings,
    staleNote,
    detail,
    historyChart,
    depthStrip,
    tempStrip,
    precipStrip,
    profile,
    map,
    locator,
    sixLines,
  };
})();
