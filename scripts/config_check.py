"""--check: a finished config's shape, files, source rows and each base's snow station (plan 08, stage C)."""

import json
import re
import subprocess
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import pipeline_on_path  # noqa: F401  (before the pipeline imports below)
from ground_config import DRAFT_KEY
from pipeline.mountain import SnowKind
from pipeline.mountain_fields import Key
from setup_report import signed_gap
from snotel_stations import (
    AT_BASE_MAX_GAP_FT,
    AT_BASE_MAX_MILES,
    TRIPLET_SEPARATOR,
    TRIPLET_STATE_INDEX,
    allowed_gap_ft,
    rule_measures,
)

REPO = Path(__file__).resolve().parent.parent
MOUNTAINS_DIR = REPO / "mountains"
DATA_SOURCES = REPO / "docs" / "Data-sources.md"
PIPELINE_DIR = REPO / "pipeline"
CONFIG_SUFFIX = ".json"

# --- --check -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class SourceRow:
    source: str  # the table's first column, bold marks removed
    text: str  # the whole row, lowercased


def read_source_rows(path: Path) -> list[SourceRow]:
    """The rows of the first table in docs/Data-sources.md, header and rule left out."""
    rows = []
    in_table = False
    for line in path.read_text().splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not in_table:
                in_table = True  # the header row
                continue
            if set(cells[0]) <= {"-", ":"}:
                continue
            rows.append(SourceRow(cells[0].replace("**", ""), line.lower()))
        elif in_table:
            break
    return rows


def normalized(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


# Every mountain's refresh fetches these (forecast.py and update.py).
ALWAYS_FETCHED = (
    ("the GFS and HRRR models (nomads)", "NOAA NOMADS"),
    ("the ECMWF models", "ECMWF open data"),
    ("the NWS gridpoints and forecast discussion (nws_office, points)", "api.weather.gov"),
)
STATIONS_SOURCE = ("SNOTEL depths (stations)", "USDA NRCS SNOTEL")
NOHRSC_SOURCE = ("NOHRSC fallback (stations[].nohrsc_id)", "NOAA NOHRSC")
TERRAIN_SOURCE = ("terrain files (r2/terrain/<id>/)", "USGS 3DEP")
FOREST_SERVICE_HOST = "www.fs.usda.gov"
FOREST_PATH_INDEX = 1  # /r06/<forest>/...
PATH_LIKE = re.compile(r"^[\w.-]+(/[\w.-]+)+\.[a-z0-9]+$")


def has_row(rows: list[SourceRow], name: str) -> bool:
    return any(row.source.startswith(name) for row in rows)


def url_has_row(rows: list[SourceRow], url: str) -> bool:
    """A Forest Service page needs a row naming its forest; any other page a row naming its host."""
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    segments = [s for s in parts.path.split("/") if s]
    if host == FOREST_SERVICE_HOST and len(segments) > FOREST_PATH_INDEX:
        forest = normalized(segments[FOREST_PATH_INDEX])
        return any(forest in normalized(row.source) for row in rows)
    return any(host.removeprefix("www.") in row.text for row in rows)


def fit_has_row(rows: list[SourceRow], fit: str) -> bool:
    """An estimate's fit names its past readings' source: a row's name, up to its first comma."""
    return any(row.source.split(",")[0] in fit for row in rows)


def strings_in(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for item in value.values() for s in strings_in(item)]
    if isinstance(value, list):
        return [s for item in value for s in strings_in(item)]
    return []


def check_shape(config_path: Path) -> str | None:
    """The pipeline's reader on the config, through uv; the error, or None when it passes."""
    code = (
        "import sys; from pathlib import Path; from pipeline.mountain_read import read_mountain; "
        "read_mountain(Path(sys.argv[1]))"
    )
    result = subprocess.run(
        ["uv", "run", "--quiet", "--project", str(PIPELINE_DIR), "python", "-c", code, str(config_path.resolve())],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return None
    lines = [line for line in result.stderr.strip().splitlines() if line]
    return lines[-1] if lines else f"exit {result.returncode}"


def check_sources(config: dict, rows: list[SourceRow], terrain_dir: Path) -> list[str]:
    """What the config makes the refresh fetch that has no row in docs/Data-sources.md."""
    missing = [f"{what}: no row starting {row!r}" for what, row in ALWAYS_FETCHED if not has_row(rows, row)]
    stations = config.get("stations") or []
    if stations and not has_row(rows, STATIONS_SOURCE[1]):
        missing.append(f"{STATIONS_SOURCE[0]}: no row starting {STATIONS_SOURCE[1]!r}")
    if any(isinstance(s, dict) and s.get("nohrsc_id") for s in stations) and not has_row(rows, NOHRSC_SOURCE[1]):
        missing.append(f"{NOHRSC_SOURCE[0]}: no row starting {NOHRSC_SOURCE[1]!r}")
    access = config.get("access")
    if isinstance(access, dict) and isinstance(access.get("url"), str) and not url_has_row(rows, access["url"]):
        missing.append(f"the access page {access['url']}: no row names its site or forest")
    for park in config.get(Key.PARKS) or []:
        snow = park.get(Key.SNOW) if isinstance(park, dict) else None
        fit = snow.get(Key.FIT) if isinstance(snow, dict) else None
        if isinstance(fit, str) and not fit_has_row(rows, fit):
            missing.append(f"{park.get(Key.KEY)}'s past readings ({fit[:60]}...): no row names their source")
    notes = config.get(Key.NOTES)
    for note in notes if isinstance(notes, list) else []:
        url = note.get(Key.FETCH_URL) if isinstance(note, dict) else None
        if isinstance(url, str) and not url_has_row(rows, url):
            missing.append(f"the written source {note.get(Key.KEY)} ({url}): no row names its site")
    if terrain_dir.exists() and not has_row(rows, TERRAIN_SOURCE[1]):
        missing.append(f"{TERRAIN_SOURCE[0]}: no row starting {TERRAIN_SOURCE[1]!r}")
    return missing


def drafts_in(value: object, where: str = "") -> list[str]:
    """Where each {"draft": "..."} placeholder is, and what it asks for."""
    if isinstance(value, dict):
        if set(value) == {DRAFT_KEY}:
            return [f"{where}: {value[DRAFT_KEY]}"]
        return [d for key, item in value.items() for d in drafts_in(item, f"{where}.{key}" if where else key)]
    if isinstance(value, list):
        return [d for index, item in enumerate(value) for d in drafts_in(item, f"{where}[{index}]")]
    return []


def check_files(config: dict, repo: Path) -> list[str]:
    """Every string in the config that looks like a repo path names a file that exists."""
    return [
        f"{text}: no such file" for text in strings_in(config) if PATH_LIKE.match(text) and not (repo / text).exists()
    ]


def check_snow(config: dict) -> list[str]:
    """A measured base's station is at the base (Q-0015); a nearest-station base's passes ADR-0018's rule.

    The config does not carry a base's state, which sets the height gap allowed
    in the rain-snow zone; the station's (its triplet's) stands in for it, as a
    station within reach of a base is in the same state.
    """
    problems = []
    stations = {s.get(Key.KEY): s for s in config.get(Key.STATIONS) or [] if isinstance(s, dict)}
    points = {p.get(Key.KEY): p for p in config.get(Key.POINTS) or [] if isinstance(p, dict)}
    summit = config.get(Key.SUMMIT) or {}
    for park in config.get(Key.PARKS) or []:
        snow = park.get(Key.SNOW) if isinstance(park, dict) else None
        kind = snow.get(Key.KIND) if isinstance(snow, dict) else None
        if kind not in (SnowKind.MEASURED, SnowKind.NEAREST_STATION):
            continue
        key, station = park.get(Key.KEY), stations.get(snow.get(Key.STATION))
        point = points.get(park.get(Key.POINT))
        if station is None or point is None:
            problems.append(f"{key}: its snow station {snow.get(Key.STATION)!r} or its point is not in the config")
            continue
        state = station[Key.TRIPLET].split(TRIPLET_SEPARATOR)[TRIPLET_STATE_INDEX]
        gap_limit = allowed_gap_ft(park[Key.ELEV_FT], state)
        found = rule_measures(
            (station[Key.LAT], station[Key.LON]),
            station[Key.ELEV_FT],
            (point[Key.LAT], point[Key.LON]),
            park[Key.ELEV_FT],
            (summit[Key.LAT], summit[Key.LON]),
            gap_limit,
        )
        miles, gap, _, misses = found
        if kind == SnowKind.MEASURED and not (miles <= AT_BASE_MAX_MILES and abs(gap) <= AT_BASE_MAX_GAP_FT):
            problems.append(
                f"{key}: measured, but {station[Key.NAME]} is {miles:.1f} mi away and {signed_gap(gap)} the base, "
                f"not within {AT_BASE_MAX_MILES:.0f} mile and {AT_BASE_MAX_GAP_FT} ft (Q-0015)"
            )
        if kind == SnowKind.NEAREST_STATION and misses:
            problems.append(f"{key}: nearest station {station[Key.NAME]} fails ADR-0018's rule: {', '.join(misses)}")
    return problems


def run_check(mountain_id: str, out_dir: Path) -> int:
    config_path = out_dir / f"{mountain_id}{CONFIG_SUFFIX}"
    if not config_path.exists():
        raise SystemExit(f"--check {mountain_id}: {config_path} does not exist")
    config = json.loads(config_path.read_text())
    problems = []
    shape = check_shape(config_path)
    if shape is not None:
        problems.append(f"shape: {shape}")
    problems += [f"still a draft: {d}" for d in drafts_in(config)]
    problems += [f"snow: {p}" for p in check_snow(config)]
    problems += [f"file: {p}" for p in check_files(config, REPO)]
    problems += [
        f"source: {p}"
        for p in check_sources(config, read_source_rows(DATA_SOURCES), REPO / "r2" / "terrain" / mountain_id)
    ]
    if problems:
        print(f"{config_path}: {len(problems)} problem(s)")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print(f"{config_path}: shape, files and source rows all pass")
    return 0
