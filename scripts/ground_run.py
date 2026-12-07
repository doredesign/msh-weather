"""The ground step of the setup script: center, grid, view, terrain files, skyline and routes.

Reads the mountain's config (finished or a draft) and its setup file. When the
config has a finished "ground" block, the step checks it: the circle fit must
land within CENTER_AGREES_M of its center, and the rules' values are reported
beside the config's. Otherwise it works the block out from the rules
(ground_rules.py) and returns it for the draft.

Writes r2/terrain/<id>/ (terrain.json, heightmap.u16, routes.json) and
r2/ground/<id>/ (elevation-10m.*), which mirror the R2 bucket and never enter
git (ADR-0022), and mountains/<id>/skyline.json, which the site imports.
"""

import datetime as dt
import math
from dataclasses import dataclass
from pathlib import Path

import center_fit
import ground_rules as rules
from elevation_grid import SOURCE, Grid, fetch_utm_grid, square_bounds, write_elevation, write_heightmap
from ground_config import SUMMIT_KEY, GroundBlock, MountainPlaces
from polite_fetch import Fetch, log
from setup_file import MountainSetup
from skyline_drawing import View, draw_skyline, point_elevation_m, write_skyline
from trail_routes import build_routes, trail_candidates, write_routes
from utm_zone10 import distance_and_bearing, from_utm, offset_place, to_utm

CRS = "EPSG:32610"
RECENTER_ROUNDS = 3  # a new mountain's grid is fetched again on the fine fit, until the fit agrees
NO_PICKS = MountainSetup((), (), (), (), (), None, ())  # a mountain with no setup file picks nothing


@dataclass(frozen=True)
class GroundResult:
    block: GroundBlock
    report: list[str]  # Markdown lines


def place_json(lat: float, lon: float) -> dict:
    e, n = to_utm(lat, lon)
    return {"lat": round(lat, 6), "lon": round(lon, 6), "east": round(e, 1), "north": round(n, 1)}


def fine_fit(fetch: Fetch, places: MountainPlaces, center_ll, half_m: float, radius_m: float, heights):
    grid = fetch_utm_grid(fetch, to_utm(*center_ll), half_m, rules.GRID_CELL_M)
    fitted, fits = center_fit.find_center(grid, to_utm(*places.summit), heights, radius_m)
    return grid, fitted, fits


def proposed_view(fetch: Fetch, places: MountainPlaces, radius_m: float) -> tuple[tuple[float, float], float, float]:
    """The rule's viewpoint, eye and the viewpoint's ground, on the line from the summit through the main base."""
    _, bearing = distance_and_bearing(places.summit, places.main_base)
    lat, lon = offset_place(places.summit, bearing, rules.view_distance_m(radius_m))
    viewpoint = (round(lat, rules.VIEWPOINT_DECIMALS), round(lon, rules.VIEWPOINT_DECIMALS))
    ground = point_elevation_m(fetch, *viewpoint)
    return viewpoint, rules.eye_m(ground), ground


def run_ground(
    fetch: Fetch,
    big_fetch: Fetch,
    places: MountainPlaces,
    existing: GroundBlock | None,
    setup: MountainSetup | None,
    folders: tuple[Path, Path, Path],
    config_name: str,
    today: dt.date,
) -> GroundResult:
    """folders: r2/terrain/<id>/, r2/ground/<id>/, mountains/<id>/."""
    terrain_dir, elevation_dir, mountain_dir = folders
    heights = rules.contour_heights(places.summit_ft)
    report = ["## Ground", ""]
    log("survey: the ground around the summit, for the radius")
    survey = fetch_utm_grid(big_fetch, to_utm(*places.summit), rules.SURVEY_HALF_M, rules.SURVEY_CELL_M)
    rings = rules.ring_medians(survey, to_utm(*places.summit), rules.MAX_RADIUS_M + rules.RING_STEP_M)
    farthest = max(distance_and_bearing(places.summit, base)[0] for base in places.bases.values())
    choice = rules.choose_radius(rings, farthest)
    radius = existing.radius_m if existing else choice.radius_m
    half = existing.grid_half_m if existing else rules.grid_half_m(radius)
    if existing:
        center_ll = existing.center
    else:
        fitted, _ = center_fit.find_center(survey, to_utm(*places.summit), heights, radius)
        center_ll = from_utm(*fitted)
    center_ll = (round(center_ll[0], rules.CENTER_DECIMALS), round(center_ll[1], rules.CENTER_DECIMALS))
    for attempt in range(1, RECENTER_ROUNDS + 1):
        grid, fitted, fits = fine_fit(big_fetch, places, center_ll, half, radius, heights)
        off = math.dist(fitted, to_utm(*center_ll))
        if existing or off <= center_fit.CENTER_AGREES_M:
            break
        log(f"the fine fit lands {off:.1f} m from the grid's center; centering on it (round {attempt})")
        lat, lon = from_utm(*fitted)
        center_ll = (round(lat, rules.CENTER_DECIMALS), round(lon, rules.CENTER_DECIMALS))
    off = center_fit.check_center(fitted, to_utm(*center_ll), config_name)
    viewpoint, eye, view_ground = proposed_view(fetch, places, radius)
    block = existing or GroundBlock(center_ll, half, radius, viewpoint, eye, rules.VIEW_HALF_WIDTH_DEG)
    report += rules_report(places, heights, choice, block, existing, (viewpoint, eye, view_ground), rings)
    report += fit_report(fits, fitted, center_ll, off, places, setup)
    info = terrain_info(grid, block, fitted, off, fits, heights, places, setup)
    write_heightmap(grid, rules.heightmap_factor(half), terrain_dir, info)
    write_elevation(grid, elevation_dir)
    marks = skyline_marks(places, setup, report)
    view = View(places.summit, float(block.radius_m), block.viewpoint, float(block.eye_m), float(block.half_width_deg))
    write_skyline(draw_skyline(fetch, view, marks), mountain_dir)
    # Every mountain gets a routes.json, an empty one when it picks none: the 3D view and the upload's checks read it.
    picks = setup if setup is not None else NO_PICKS
    write_routes(build_routes(fetch, picks, mountain_dir, info, terrain_dir, today), terrain_dir)
    to_confirm = [pick for pick in picks.trails + picks.roads if pick.to_confirm]
    if to_confirm:
        report += ["", "Routes drawn that a person must confirm:", ""]
        report += [f"- {pick.name} ({pick.number}, {pick.layer}): {pick.to_confirm}" for pick in to_confirm]
    if not (picks.trails or picks.roads or picks.own_lines):
        report += ["", "No routes drawn: the setup file names none, so routes.json lists none."]
    report += candidates_report(trail_candidates(fetch, info, terrain_dir), setup)
    return GroundResult(block, report)


def terrain_info(grid: Grid, block: GroundBlock, fitted, off, fits, heights, places, setup) -> dict:
    west, south, east, north = square_bounds(to_utm(*block.center), block.grid_half_m)
    if abs(west - grid.west) > 1e-6 or abs(north - grid.north) > 1e-6:
        raise ValueError(f"the grid's corner {grid.west}, {grid.north} is not the block's {west}, {north}")
    info = {
        "source": SOURCE,
        "crs": CRS,
        "bounds": {"west": west, "south": south, "east": east, "north": north},
        "center": place_json(*block.center),
        "fitted_center": {**place_json(*from_utm(*fitted)), "from_center_m": round(off, 1)},
        "center_from_heights_m": list(heights),
        "fits": [
            {
                "height_m": f.height_m,
                "east": round(f.east, 1),
                "north": round(f.north, 1),
                "radius_m": round(f.radius_m),
                "rms_m": round(f.rms_m),
                "kept": f.kept,
                "dropped": f.dropped,
                "from_fitted_center_m": round(math.hypot(f.east - fitted[0], f.north - fitted[1])),
            }
            for f in fits
        ],
        "circle_radius_m": float(block.radius_m),
        "summit": place_json(*places.summit),
    }
    landmarks = {mark.key: mark for mark in setup.landmarks} if setup else {}
    for key in setup.terrain_marks if setup else ():
        info[key] = place_json(landmarks[key].lat, landmarks[key].lon)
    info["viewpoint"] = {**place_json(*block.viewpoint), "eye_m": float(block.eye_m)}
    return info


def skyline_marks(
    places: MountainPlaces, setup: MountainSetup | None, report: list[str]
) -> list[tuple[str, float, float]]:
    """(key, lat, lon) for each mark: the setup file's list, or each level with a place of its own."""
    landmarks = {mark.key: mark for mark in setup.landmarks} if setup else {}
    wanted = [(m.level, m.landmark) for m in setup.skyline_marks] if setup else [(lvl, None) for lvl in places.levels]
    marks = []
    for level, landmark in wanted:
        point = places.levels[level]
        if landmark is not None:
            marks.append((level, landmarks[landmark].lat, landmarks[landmark].lon))
        elif level == SUMMIT_KEY or point != SUMMIT_KEY:
            lat, lon = places.points[point]
            marks.append((level, lat, lon))
        else:
            report.append(
                f"- The skyline has no mark for {level}: its place is not picked yet (a landmark in setup.json)."
            )
    return marks


def rules_report(places, heights, choice, block: GroundBlock, existing, proposal, rings) -> list[str]:
    viewpoint, eye, view_ground = proposal
    foot = f"{choice.foot_m:,.0f} m" if choice.foot_m is not None else f"not within {rules.MAX_RADIUS_M:,.0f} m"
    lines = [
        f"- Contour heights for the center fit: {', '.join(f'{h:,.0f}' for h in heights)} m "
        f"({rules.CONTOUR_LOW_OF_SUMMIT} to {rules.CONTOUR_HIGH_OF_SUMMIT} of the summit's {places.summit_ft:,} ft).",
        f"- Where the ground around the summit stops falling: {foot}; the farthest base is "
        f"{choice.farthest_base_m:,.0f} m from the summit. The rule's radius: **{choice.radius_m:,.0f} m**"
        + (f" (held to the {rules.MAX_RADIUS_M:,.0f} m most)." if choice.capped else "."),
        "- Median ground on rings round the summit: "
        + ", ".join(f"{r.radius_m / 1000:.0f} km {r.median_m:,.0f} m" for r in rings),
        f"- The rule's grid: {rules.grid_half_m(choice.radius_m):,.0f} m each way; heightmap cells of "
        f"{rules.GRID_CELL_M * rules.heightmap_factor(rules.grid_half_m(choice.radius_m)):.0f} m.",
        f"- The rule's view: {viewpoint[0]}, {viewpoint[1]}, eye {eye:,.0f} m (ground there {view_ground:,.0f} m), "
        f"{rules.VIEW_HALF_WIDTH_DEG:.0f} degrees either side of the summit.",
    ]
    if existing is None:
        return lines + ["- The draft's ground block takes the rules' values."]
    gap, _ = distance_and_bearing(existing.viewpoint, viewpoint)
    same = existing.radius_m == choice.radius_m and existing.grid_half_m == rules.grid_half_m(choice.radius_m)
    return lines + [
        f"- The config's: radius {existing.radius_m:,.0f} m, grid {existing.grid_half_m:,.0f} m each way "
        f"({'the same as the rules' if same else 'NOT what the rules give'}); viewpoint {existing.viewpoint[0]}, "
        f"{existing.viewpoint[1]} ({gap:,.0f} m from the rule's), eye {existing.eye_m:,.0f} m. The config's are used."
    ]


def fit_report(fits, fitted, center_ll, off, places: MountainPlaces, setup: MountainSetup | None) -> list[str]:
    spread = center_fit.spread_m(fits, fitted)
    fitted_ll = from_utm(*fitted)
    lines = [
        "",
        "How well the contours fit circles (rms: how far the kept points lie from their circle; "
        "dropped: points too far off, such as canyons, ridges and an open crater side):",
        "",
        "| Height | Circle radius | rms | Kept | Dropped | Its center from the overall |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {f.height_m:,.0f} m | {f.radius_m:,.0f} m | {f.rms_m:,.0f} m | {f.kept} | {f.dropped} | {s:,.0f} m |"
        for f, s in zip(fits, spread)
    ]
    dist, bearing = distance_and_bearing(places.summit, fitted_ll)
    lines += [
        "",
        f"Fitted center: {fitted_ll[0]:.6f}, {fitted_ll[1]:.6f}, {dist:,.0f} m at {bearing:.0f} degrees from the "
        f"summit point; the heights' centers lie {min(spread):,.0f} to {max(spread):,.0f} m from it. The grid is "
        f"centered on {center_ll[0]}, {center_ll[1]}, {off:.1f} m from the fit "
        f"(allowed {center_fit.CENTER_AGREES_M:.0f} m).",
    ]
    for mark in setup.landmarks if setup else ():
        if mark.key in setup.terrain_marks:
            d, b = distance_and_bearing((mark.lat, mark.lon), fitted_ll)
            lines.append(
                f"The center is {d:,.0f} m at {b:.0f} degrees from the {mark.name} ({mark.source.split(',')[0]})."
            )
    return lines


def candidates_report(candidates: list[dict], setup: MountainSetup | None) -> list[str]:
    drawn = {pick.number for pick in setup.trails} if setup else set()
    lines = [
        "",
        "## Trail candidates",
        "",
        "Every named Forest Service trail with a piece inside the 3D view's circle, highest first "
        "(EDW, public domain). "
        "Pick the climbing routes, the trail round the mountain and the trails worth drawing into `setup.json`.",
        "",
        "| Number | Name | Inside the circle | Ground | Nearest the center | Drawn |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {c['number']} | {c['name']} | {c['km_inside']} km | {c['low_m']:,} to {c['high_m']:,} m "
        f"| {c['nearest_center_m']:,} m | {'yes' if c['number'] in drawn else ''} |"
        for c in candidates
    ]
    return lines
