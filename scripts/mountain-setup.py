#!/usr/bin/env python3
"""Draft a new mountain's config from its summit (plan 08, stage C).

From public APIs it works out everything a formula can answer, and writes a
draft mountains/<id>.json in the shape mountains/mt-st-helens.json has, and
mountains/<id>/setup-report.md saying what it found and what a person must
still pick:

1. Refuses a mountain any of whose points lies outside UTM zone 10 (the
   satellite grid's zone) or outside NWS coverage (api.weather.gov /points
   answers 404 there).
2. For each point (the summit and each base), the NWS grid cell, the forecast
   office and the state, from api.weather.gov /points. The summit's office is
   the mountain's (its forecast discussion).
3. Each point's elevation: the one given on the command line (from a published
   source, which the report names), or else USGS 3DEP's ground height at the
   point (The National Map elevation service, identify).
4. SNOTEL candidates from NRCS AWDB station metadata: every active station
   within CANDIDATE_RADIUS_KM of the summit, ranked by distance, with its
   bearing, elevation and record start. A station's NOAA NOHRSC id is its
   AWDB shefId when NOHRSC's Northwest snow depth file of the day before
   carries it (the pipeline's fallback reads that file).
5. Each base sorted by the Q-0013 rule (Peter, 2026-12-04): measured (a
   station at the base), fitted (past depth readings exist, which a person
   says with --past-readings), nearest-station (a station within 10 miles,
   within 1,000 ft of the base, 500 ft for a Washington or Oregon Cascade base
   below 4,000 ft, and on the same side of the mountain: its bearing from the
   summit within 60 degrees of the base's), or none.
6. NOMADS GFS and HRRR boxes that contain every point with at least one model
   grid cell of margin, snapped outward.

Fields a formula cannot decide (level place names, the mid level's height, a
base's season, the estimate formulas) are written as {"draft": "..."} objects,
which the config reader refuses, so a draft can never run as if finished.
Nothing in the draft is made up: every number comes from a fetched source or
a formula over one, or from the command line with its source named.

--check validates a finished config: its shape (pipeline/src/pipeline/
mountain_read.py through uv), that every file it names exists, and that every
source it fetches has a row in docs/Data-sources.md.

Usage:
  python3 -I scripts/mountain-setup.py <id> --summit lat,lon[,elev_ft]
      [--name "Mount Hood"] [--base key:lat,lon[,elev_ft] ...]
      [--past-readings key ...] [--source "where the coordinates and heights come from"]
      [--out mountains/] [--cache <dir>] [--record <dir>]
  python3 -I scripts/mountain-setup.py --ground <id> [--out mountains/] [--cache <dir>]
  python3 -I scripts/mountain-setup.py --check <id> [--out mountains/]

The first form drafts the config and then runs the ground step on it. --ground
runs the ground step alone (ground_run.py): the mountain's center, grid and
header view (worked out into a draft's "ground" block, or checked against a
finished one), the terrain files in r2/terrain/<id>/ and r2/ground/<id>/
(never in git; Peter uploads them with `npx tsx src/scripts/ground/uploadGround.ts`),
mountains/<id>/skyline.json, the routes mountains/<id>/setup.json picks, and
the trail candidates. It replaces the ground sections of an existing
setup-report.md, and prints them. --cache keeps every ground fetch in <dir>
and answers a repeat from it.

--record saves every fetched response under <dir>, named as the tests look
them up (scripts/fixtures/mountain-setup/ holds the recorded ones).

The work is in modules beside this file: nws_points.py, snotel_stations.py,
nomads_boxes.py and great_circle.py (the data part), setup_report.py,
config_check.py (--check), and ground_run.py with what it uses (the ground).
"""

import datetime as dt
import json
import re
import sys
import urllib.error
from pathlib import Path

# Run as `python3 -I`, which leaves this folder off the path; its modules sit beside it.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config_check import CONFIG_SUFFIX, MOUNTAINS_DIR, REPO, run_check  # noqa: E402
from ground_config import DRAFT_KEY, SUMMIT_KEY, ground_from_config, ground_json, places_from_config  # noqa: E402
from ground_run import run_ground  # noqa: E402
from nomads_boxes import Box, gfs_box, hrrr_box  # noqa: E402
from nws_points import CellCheck, Point, PointSpec, choose_cell, resolve_points  # noqa: E402
from pipeline.mountain import SnowKind  # noqa: E402  (ground_config put the pipeline on the path)
from pipeline.mountain_fields import Key  # noqa: E402
from polite_fetch import LARGE_FETCH_TIMEOUT_S, Fetch, cached, log, polite_fetcher  # noqa: E402
from setup_file import SETUP_FILE, read_setup  # noqa: E402
from setup_report import render_report  # noqa: E402
from snotel_stations import (  # noqa: E402
    AWDB_STATIONS_URL,
    NOHRSC_DEPTH_URL,
    BaseSort,
    Candidate,
    Sort,
    nohrsc_ids,
    parse_stations,
    rank_candidates,
    sort_base,
    station_cell,
    station_key,
)

REPORT_FILE = "setup-report.md"
MID_LEVEL_ID = "mid"

FLAG_SUMMIT = "--summit"
FLAG_NAME = "--name"
FLAG_BASE = "--base"
FLAG_PAST = "--past-readings"
FLAG_SOURCE = "--source"
FLAG_OUT = "--out"
FLAG_RECORD = "--record"
FLAG_CHECK = "--check"
FLAG_GROUND = "--ground"
FLAG_CACHE = "--cache"
R2_DIR = REPO / "r2"
TERRAIN_ROOT = "terrain"
ELEVATION_ROOT = "ground"
GROUND_HEADING = "\n## Ground\n"

ID_PATTERN = re.compile(r"^[a-z][a-z0-9-]*$")
KEY_PATTERN = re.compile(r"^[a-z][a-z0-9]*$")


# --- The draft config ------------------------------------------------------------------------


def draft(text: str) -> dict[str, str]:
    return {DRAFT_KEY: text}


def box_json(box: Box) -> dict[str, float]:
    return {"north": box.north, "south": box.south, "west": box.west, "east": box.east}


def level_json(level_id: str, name: str, place: object, point: str, elev: object, season: object) -> dict:
    return {"id": level_id, "name": name, "place": place, "point": point, "elev_ft": elev, "season": season}


def build_config(
    mountain_id: str,
    name: str | None,
    points: list[Point],
    candidates: list[Candidate],
    sorts: list[BaseSort],
    cells: dict[str, CellCheck],
) -> dict:
    """cells: the chosen grid cell of every base (by key) and every candidate (by triplet)."""
    summit, bases = points[0], points[1:]
    places = [p.place for p in points]
    one_base = len(bases) == 1
    levels = [
        level_json(
            SUMMIT_KEY,
            "Summit",
            draft("Name the place at the top, in a climber's words"),
            SUMMIT_KEY,
            summit.elev_ft,
            None,
        ),
        level_json(
            MID_LEVEL_ID,
            "Mid-mountain",
            draft("Name the place on the climbing route the mid level stands for"),
            SUMMIT_KEY,
            draft("Pick the mid level's height in feet, from the route"),
            None,
        ),
    ]
    for base in bases:
        season = None if one_base else draft("winter, summer, or null if the base is in use all year")
        levels.append(
            level_json(base.key, "Base", draft("Name the base as climbers know it"), base.key, base.elev_ft, season)
        )
    parks = [
        {
            Key.KEY: s.base.key,
            Key.NAME: draft("The sno-park's name, or drop this base from parks if it is not one"),
            Key.POINT: s.base.key,
            Key.ELEV_FT: s.base.elev_ft,
            Key.SNOW: snow_json(s),
        }
        for s in sorts
    ]
    return {
        "id": mountain_id,
        "name": name if name is not None else draft("The mountain's name"),
        "summit": {"lat": summit.lat, "lon": summit.lon, "elev_ft": summit.elev_ft},
        "nws_office": summit.nws_office,
        "nomads": {"gfs_box": box_json(gfs_box(places)), "hrrr_box": box_json(hrrr_box(places))},
        "points": [
            {
                "key": p.key,
                "lat": p.lat,
                "lon": p.lon,
                "nws_grid": cells[p.key].chosen_grid if p.key in cells else p.nws_grid,
            }
            for p in points
        ],
        "levels": levels,
        "stations": [
            {
                "key": station_key(c.station.name),
                "name": c.station.name,
                "triplet": c.station.triplet,
                "lat": c.station.lat,
                "lon": c.station.lon,
                "elev_ft": c.station.elev_ft,
                "nws_grid": cells[c.station.triplet].chosen_grid,
                "nohrsc_id": c.nohrsc_id,
            }
            for c in candidates
        ],
        "parks": parks,
        Key.NOTES: draft(
            "The written sources to summarize: a Claude session finds them and drafts each one's"
            " docs/Data-sources.md row and brief; Peter approves each before any code fetches it"
        ),
        Key.GROUND: draft(GROUND_DRAFT),
    }


GROUND_DRAFT = "Run the ground step: python3 -I scripts/mountain-setup.py --ground <id>"


def snow_json(s: "BaseSort") -> dict:
    """A base's "snow" block from its sort (Q-0013, ADR-0018); a fitted base waits on its fit."""
    if s.sort == Sort.FITTED:
        return draft("Fit the estimate with scripts/fit-estimate.py from the past depth readings")
    if s.sort == Sort.NONE or s.station is None:
        return {Key.KIND: SnowKind.NONE}
    kind = SnowKind.MEASURED if s.sort == Sort.MEASURED else SnowKind.NEAREST_STATION
    return {Key.KIND: kind, Key.STATION: station_key(s.station.station.name)}


# --- The run --------------------------------------------------------------------------------


def run_setup(
    fetch: Fetch,
    mountain_id: str,
    name: str | None,
    specs: list[PointSpec],
    past_readings: set[str],
    source: str | None,
    today: dt.date,
    command: str,
) -> tuple[dict, str]:
    """The draft config and the report, from the fetches. The clock comes in as today."""
    unknown = past_readings - {s.key for s in specs[1:]}
    if unknown:
        raise SystemExit(f"{FLAG_PAST} names {sorted(unknown)}, which are not bases")
    points = resolve_points(fetch, specs)
    summit = points[0]
    log("SNOTEL station metadata from NRCS AWDB")
    stations = parse_stations(fetch(AWDB_STATIONS_URL))
    yesterday = today - dt.timedelta(days=1)
    log("NOHRSC's Northwest snow depth file, for the stations' NOHRSC ids")
    try:
        nohrsc: set[str] | None = nohrsc_ids(fetch(NOHRSC_DEPTH_URL.format(day=yesterday)))
    except urllib.error.URLError as error:
        log(f"could not read NOHRSC's file ({error}); NOHRSC ids left null")
        nohrsc = None
    candidates = rank_candidates(stations, summit.place, today, nohrsc)
    sorts = [sort_base(b, summit.place, stations, today, b.key in past_readings) for b in points[1:]]
    cells = {b.key: choose_cell(fetch, b.key, b.elev_ft, b.nws_grid) for b in points[1:]}
    cells |= {c.station.triplet: station_cell(fetch, c.station) for c in candidates}
    config = build_config(mountain_id, name, points, candidates, sorts, cells)
    report = render_report(
        mountain_id, name, points, candidates, sorts, cells, config, today, command, source,
        nohrsc_read=nohrsc is not None,
    )
    return config, report


def write_outputs(out_dir: Path, mountain_id: str, config: dict, report: str) -> tuple[Path, Path]:
    config_path = out_dir / f"{mountain_id}{CONFIG_SUFFIX}"
    report_path = out_dir / mountain_id / REPORT_FILE
    report_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config, indent=2) + "\n")
    report_path.write_text(report)
    return config_path, report_path


# --- Command line -----------------------------------------------------------------------------


def parse_coordinates(text: str, flag: str) -> tuple[float, float, int | None]:
    parts = text.split(",")
    if len(parts) not in (2, 3):
        raise SystemExit(f"{flag} {text!r}: expected lat,lon or lat,lon,elev_ft")
    try:
        lat, lon = float(parts[0]), float(parts[1])
        elev = int(parts[2]) if len(parts) == 3 else None
    except ValueError as error:
        raise SystemExit(f"{flag} {text!r}: {error}") from error
    return lat, lon, elev


def parse_base(text: str) -> PointSpec:
    key, sep, rest = text.partition(":")
    if not sep or not KEY_PATTERN.match(key) or key == SUMMIT_KEY:
        raise SystemExit(f"{FLAG_BASE} {text!r}: expected key:lat,lon[,elev_ft], key lowercase letters and digits")
    lat, lon, elev = parse_coordinates(rest, FLAG_BASE)
    return PointSpec(key, lat, lon, elev)


USAGE = __doc__.split("Usage:")[1].split("The first form")[0]


def ground_step(mountain_id: str, config: dict, out_dir: Path, cache: Path | None) -> tuple[dict, list[str]]:
    """The config's ground block (worked out, or the finished one checked) and the report's ground sections."""
    setup_path = out_dir / mountain_id / SETUP_FILE
    setup = read_setup(setup_path, REPO) if setup_path.exists() else None
    folders = (R2_DIR / TERRAIN_ROOT / mountain_id, R2_DIR / ELEVATION_ROOT / mountain_id, out_dir / mountain_id)
    result = run_ground(
        cached(polite_fetcher(), cache),
        cached(polite_fetcher(timeout_s=LARGE_FETCH_TIMEOUT_S), cache),
        places_from_config(config),
        ground_from_config(config),
        setup,
        folders,
        f"mountains/{mountain_id}{CONFIG_SUFFIX}",
        dt.date.today(),
    )
    return ground_json(result.block), result.report


def run_ground_only(mountain_id: str, out_dir: Path, cache: Path | None) -> int:
    config_path = out_dir / f"{mountain_id}{CONFIG_SUFFIX}"
    if not config_path.exists():
        raise SystemExit(f"{FLAG_GROUND} {mountain_id}: {config_path} does not exist")
    config = json.loads(config_path.read_text())
    had_block = ground_from_config(config) is not None
    block, lines = ground_step(mountain_id, config, out_dir, cache)
    if not had_block:
        config[Key.GROUND] = block
        config_path.write_text(json.dumps(config, indent=2) + "\n")
        log(f"wrote the ground block into {config_path}")
    ground_text = "\n".join(lines) + "\n"
    report_path = out_dir / mountain_id / REPORT_FILE
    if report_path.exists():
        before = report_path.read_text().split(GROUND_HEADING)[0].rstrip("\n")
        report_path.write_text(before + "\n" + GROUND_HEADING + ground_text.removeprefix(GROUND_HEADING.lstrip("\n")))
        log(f"replaced the ground sections of {report_path}")
    print(ground_text)
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        raise SystemExit("usage:" + USAGE)
    out_dir = MOUNTAINS_DIR
    if argv[0] == FLAG_CHECK:
        if len(argv) not in (2, 4) or (len(argv) == 4 and argv[2] != FLAG_OUT):
            raise SystemExit("usage:" + USAGE)
        return run_check(argv[1], Path(argv[3]) if len(argv) == 4 else out_dir)
    if argv[0] == FLAG_GROUND:
        options = dict(zip(argv[2::2], argv[3::2]))
        if len(argv) % 2 or set(options) - {FLAG_OUT, FLAG_CACHE}:
            raise SystemExit("usage:" + USAGE)
        cache = Path(options[FLAG_CACHE]) if FLAG_CACHE in options else None
        return run_ground_only(argv[1], Path(options.get(FLAG_OUT, out_dir)), cache)
    mountain_id, rest = argv[0], argv[1:]
    if not ID_PATTERN.match(mountain_id):
        raise SystemExit(f"{mountain_id!r}: the id is lowercase words joined by hyphens, like mt-hood")
    if len(rest) % 2:
        raise SystemExit("usage:" + USAGE)
    summit = None
    name = source = record = cache = None
    bases: list[PointSpec] = []
    past: set[str] = set()
    for flag, value in zip(rest[::2], rest[1::2]):
        if flag == FLAG_SUMMIT:
            lat, lon, elev = parse_coordinates(value, FLAG_SUMMIT)
            summit = PointSpec(SUMMIT_KEY, lat, lon, elev)
        elif flag == FLAG_NAME:
            name = value
        elif flag == FLAG_BASE:
            bases.append(parse_base(value))
        elif flag == FLAG_PAST:
            past.add(value)
        elif flag == FLAG_SOURCE:
            source = value
        elif flag == FLAG_OUT:
            out_dir = Path(value)
        elif flag == FLAG_RECORD:
            record = Path(value)
        elif flag == FLAG_CACHE:
            cache = Path(value)
        else:
            raise SystemExit(f"unknown option {flag}\nusage:" + USAGE)
    if summit is None:
        raise SystemExit(f"{FLAG_SUMMIT} is required\nusage:" + USAGE)
    keys = [b.key for b in bases]
    if len(set(keys)) != len(keys):
        raise SystemExit(f"base keys repeat: {keys}")
    hidden = (FLAG_RECORD, FLAG_CACHE)
    shown = [a for i, a in enumerate(argv) if not set(hidden) & set(argv[max(i - 1, 0) : i + 1])]
    command = "python3 -I scripts/mountain-setup.py " + " ".join(f'"{a}"' if " " in a else a for a in shown)
    config, report = run_setup(
        polite_fetcher(record), mountain_id, name, [summit, *bases], past, source, dt.date.today(), command
    )
    config[Key.GROUND], ground_lines = ground_step(mountain_id, config, out_dir, cache)
    report = report.rstrip("\n") + "\n" + GROUND_HEADING + "\n".join(ground_lines[1:]) + "\n"
    config_path, report_path = write_outputs(out_dir, mountain_id, config, report)
    log(f"wrote {config_path} and {report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
