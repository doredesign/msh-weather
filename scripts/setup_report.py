"""The setup report, mountains/<id>/setup-report.md: what the script found and what a person must still pick."""

import datetime as dt

from great_circle import KM_PER_MILE, UTM_ZONE, bearing_deg, compass_word
from nomads_boxes import HRRR_MARGIN_CELLS, HRRR_SNAP_DEG
from nws_points import CELL_GAP_FLAG_FT, CellCheck, Point
from snotel_stations import (
    AT_BASE_MAX_GAP_FT,
    AT_BASE_MAX_MILES,
    BaseSort,
    CANDIDATE_RADIUS_KM,
    Candidate,
    NEARBY_LISTED_MILES,
    NEAREST_MAX_GAP_FT,
    NEAREST_MAX_MILES,
    RAIN_SNOW_BELOW_FT,
    RAIN_SNOW_MAX_GAP_FT,
    SAME_SIDE_MAX_DEG,
    Sort,
    seasons_of_record,
    station_key,
)

# --- The report ------------------------------------------------------------------------------


def feet(value: int) -> str:
    return f"{value:,} ft"


def degrees(value: float) -> str:
    shown = round(value)
    return f"{shown} degree{'' if shown == 1 else 's'}"


def signed_gap(gap_ft: int) -> str:
    if gap_ft == 0:
        return "same height"
    return f"{abs(gap_ft):,} ft {'above' if gap_ft > 0 else 'below'}"


def relative_to(gap_ft: int) -> str:
    return "level with it" if gap_ft == 0 else f"{signed_gap(gap_ft)} it"


def describe_sort(s: BaseSort) -> str:
    if s.sort == Sort.MEASURED and s.station is not None:
        return (
            f"**measured**: {s.station.station.name} ({s.station.station.triplet}) is at the base, "
            f"{s.station.miles:.1f} mi away and {signed_gap(s.station.gap_ft)} it."
        )
    if s.sort == Sort.FITTED:
        return "**fitted**: past depth readings exist (given with --past-readings); fit the estimate from them."
    if s.sort == Sort.NEAREST and s.station is not None:
        return (
            f"**nearest-station**: {s.station.station.name} ({s.station.station.triplet}), "
            f"{s.station.miles:.1f} mi away, {signed_gap(s.station.gap_ft)} the base, "
            f"{degrees(s.station.side_gap_deg)} round the mountain from it."
        )
    return "**none**: no station passes the rule, so this base gets no snow number."


def render_report(
    mountain_id: str,
    name: str | None,
    points: list[Point],
    candidates: list[Candidate],
    sorts: list[BaseSort],
    cells: dict[str, CellCheck],
    config: dict,
    today: dt.date,
    command: str,
    source: str | None,
    nohrsc_read: bool,
) -> str:
    summit = points[0]
    title = name or mountain_id
    out = [
        f"# {title}: setup report",
        "",
        f"Written by `scripts/mountain-setup.py` on {today.isoformat()}, from:",
        "",
        "```",
        command,
        "```",
        "",
        f"Where the points come from: {source or 'not given (pass --source)'}",
        "",
        (
            f"The draft config is `mountains/{mountain_id}.json`. Every field the script could not decide is a "
            '`{"draft": "..."}` object, which the config reader refuses, so the draft cannot run until a person '
            "has filled them in (the checklist at the end)."
        ),
        "",
        "## Checks",
        "",
        f"- Every point lies in UTM zone {UTM_ZONE} (the satellite grid's zone).",
        "- Every point is inside NWS coverage (api.weather.gov `/points` answered for each).",
        f"- Forecast office: **{summit.nws_office}** (the summit's; its forecast discussion is the one to quote).",
    ]
    offices = sorted({p.nws_office for p in points})
    if len(offices) > 1:
        out.append(f"- The points fall under more than one office: {', '.join(offices)}. The summit's is used.")
    out += [
        "",
        "## Points",
        "",
        "| Point | Lat, lon | Elevation | From | USGS 3DEP there | NWS grid | Office | State (nearest town) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for p in points:
        dep = feet(p.elev_3dep_ft) if p.elev_3dep_ft is not None else "not fetched"
        out.append(
            f"| {p.key} | {p.lat}, {p.lon} | {feet(p.elev_ft)} | {p.elev_from} | {dep} | {p.nws_grid} "
            f"| {p.nws_office} | {p.state} ({p.near_city}) |"
        )
    gfs, hrrr = config["nomads"]["gfs_box"], config["nomads"]["hrrr_box"]
    out += [
        "",
        "## NWS grid cells",
        "",
        (
            "Each base's and station's NWS forecast comes from one grid cell, chosen here once and kept in the "
            "config, never looked up by a refresh (ADR-0021). A cell's forecast is for its own ground height, so "
            f"where the cell a place sits in stands more than {CELL_GAP_FLAG_FT} ft above or below it, the neighbor "
            "closest to its height is chosen instead. The summit keeps its own cell: the pipeline moves the "
            "forecast's temperature up to each level."
        ),
        "",
    ] + [f"- {describe_cell(c)}" for c in cells.values()]
    out += [
        "",
        "## NOMADS boxes",
        "",
        (
            f"- GFS: north {gfs['north']}, south {gfs['south']}, west {gfs['west']}, east {gfs['east']}: "
            f"the 0.25 degree grid lines with at least one cell beyond every point."
        ),
        (
            f"- HRRR: north {hrrr['north']}, south {hrrr['south']}, west {hrrr['west']}, east {hrrr['east']}: "
            f"at least {HRRR_MARGIN_CELLS} of HRRR's 3 km cells beyond every point (the pipeline reads the 4 nearest "
            f"grid points), rounded outward to {HRRR_SNAP_DEG} degrees."
        ),
        "",
        "## SNOTEL candidates",
        "",
        (
            f"Active stations within {CANDIDATE_RADIUS_KM:.0f} km ({CANDIDATE_RADIUS_KM / KM_PER_MILE:.0f} mi) of the "
            "summit, nearest first, from NRCS AWDB station metadata. The draft lists them all; keep the ones the page "
            "uses. NOHRSC id: the AWDB shefId, kept only when NOAA NOHRSC's Northwest snow depth file of "
            f"{(today - dt.timedelta(days=1)).isoformat()} carries it (the pipeline's fallback when AWDB fails)."
        ),
        "",
    ]
    if not nohrsc_read:
        out += ["NOHRSC's file could not be read, so every NOHRSC id is left null; check them by hand.", ""]
    out += [
        "| # | Station | Triplet | From summit | Bearing | Elevation | Record since | Seasons | NOHRSC id |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for rank, c in enumerate(candidates, 1):
        s = c.station
        out.append(
            f"| {rank} | {s.name} | {s.triplet} | {c.distance_km:.1f} km ({c.distance_km / KM_PER_MILE:.1f} mi) "
            f"| {c.bearing_deg:.0f} ({compass_word(c.bearing_deg)}) | {feet(s.elev_ft)} | {s.begin.isoformat()} "
            f"| {seasons_of_record(s.begin, today)} | {c.nohrsc_id or 'none'} |"
        )
    out += [
        "",
        "## Snow at each base",
        "",
        (
            "Q-0013 (Peter, 2026-12-04). A base is **measured** when a station is at it (here: within "
            f"{AT_BASE_MAX_MILES:.0f} mile and {AT_BASE_MAX_GAP_FT} ft), **fitted** when past depth readings exist, "
            f"**nearest-station** when a station is within {NEAREST_MAX_MILES:.0f} miles, within "
            f"{NEAREST_MAX_GAP_FT:,} ft of the base ({RAIN_SNOW_MAX_GAP_FT} ft for a Washington or Oregon base below "
            f"{RAIN_SNOW_BELOW_FT:,} ft) and on the same side of the mountain (bearings from the summit within "
            f"{SAME_SIDE_MAX_DEG:.0f} degrees), preferring the smallest height gap; otherwise **none**."
        ),
    ]
    for s in sorts:
        base = s.base
        out += [
            "",
            f"### {base.key}",
            "",
            (
                f"{feet(base.elev_ft)}, {bearing_deg(summit.place, base.place):.0f} degrees "
                f"({compass_word(bearing_deg(summit.place, base.place))}) from the summit; height gap allowed "
                f"{s.allowed_gap_ft:,} ft."
            ),
            "",
            describe_sort(s),
            "",
            f"Stations within {NEARBY_LISTED_MILES:.0f} miles of the base:",
            "",
            "| Station | Distance | Height | Round the mountain | Passes the nearest-station rule |",
            "| --- | --- | --- | --- | --- |",
        ]
        for n in s.nearby:
            verdict = "yes" if n.passes else "no: " + ", ".join(n.misses)
            out.append(
                f"| {n.station.name} ({n.station.triplet}) | {n.miles:.1f} mi | {signed_gap(n.gap_ft)} "
                f"| {degrees(n.side_gap_deg)} | {verdict} |"
            )
        if not s.nearby:
            out.append("| none | | | | |")
    out += ["", "## Still to pick", ""] + [f"- [ ] {item}" for item in checklist(config, points, sorts)] + [""]
    return "\n".join(out)


def checklist(config: dict, points: list[Point], sorts: list[BaseSort]) -> list[str]:
    items = []
    if isinstance(config["name"], dict):
        items.append("The mountain's name (`name`).")
    summit = points[0]
    if summit.elev_3dep_ft is not None:
        items.append(
            f"The summit's height: {feet(summit.elev_ft)} is USGS 3DEP's ground at the summit point; use the "
            "published summit height if there is one (pass it as the third number of --summit)."
        )
    items += [
        "Each level's place name (`levels[].place`), in a climber's words.",
        "The mid level's height (`levels[1].elev_ft`) and the place it stands for.",
    ]
    if len(sorts) > 1:
        items.append("Which bases are levels, and each one's season (`winter`, `summer` or null).")
    items.append("Which SNOTEL stations the page shows: trim `stations` to them, and give each a short key.")
    for s in sorts:
        if s.sort == Sort.FITTED:
            items.append(f"{s.base.key}: fit the estimate with `scripts/fit-estimate.py` and name the sno-park.")
        elif s.sort in (Sort.MEASURED, Sort.NEAREST) and s.station is not None:
            items.append(
                f"{s.base.key}: keep {s.station.station.name} in `stations` under the key "
                f"`{station_key(s.station.station.name)}`, which its `snow` block names."
            )
    items += [
        "Which bases are sno-parks (`parks`), and each one's name.",
        "The access block (a land manager's status page), if the mountain has one; otherwise leave it out.",
        "The written sources to summarize (`notes`), each with its row in `docs/Data-sources.md`, approved by Peter.",
        "The ground: look over the skyline (`mountains/<id>/skyline.json`) and the viewpoint; pick the climbing "
        "routes and trails in `mountains/<id>/setup.json` from the trail candidates, and the mid level's place as "
        "a skyline mark; run `--ground <id>` again; upload `r2/` with `npx tsx src/scripts/ground/uploadGround.ts` "
        "(Peter runs it).",
        "Run `python3 -I scripts/mountain-setup.py --check <id>` until it passes.",
    ]
    return items


def describe_cell(check: CellCheck) -> str:
    line = f"{check.key}: its own cell {check.own_grid} stands at {feet(check.own_ft)}, {relative_to(check.gap_ft)}"
    if not check.flagged:
        return line + "; kept."
    assert check.closest_grid is not None and check.closest_ft is not None
    return (
        f"{line}, more than {CELL_GAP_FLAG_FT} ft off. Chosen instead: the neighbor closest to its height, "
        f"{check.closest_grid}, at {feet(check.closest_ft)}, {relative_to(check.closest_ft - check.elev_ft)}."
    )
