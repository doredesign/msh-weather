"""Refresh data.json for the Sno-Park Snow Estimator.

Pulls SNOTEL snow depths for the current season from the NRCS AWDB web service
(falling back to NOAA NOHRSC's relay for the latest reading), the NWS gridpoint
forecast for each sno-park and each SNOTEL station, works out each sno-park's
depth, projects depth through the forecast, and writes data.json.

With --forecast forecast.json (from forecast.py, run first), each projection also
gets a low/high range using the lowest and highest model snow for each day.

Usage: msh-update [--mountain ID] [--out data.json] [--notes notes.json] [--forecast forecast.json]
notes.json (optional) is merged in as data["notes"]; it holds short
human-read summaries of non-schematized reports (Mount St. Helens Institute,
WA State Parks grooming logs).

Moved from reference/artifact-2026-12-02/tools/update.py.txt. The sno-park
estimate math changes only through a plan (CLAUDE.md); plan 08 split it into
snow_history, nws_daily, depth_projection and snow_data without changing a
byte of output (tests/test_golden.py). Its edits since the artifact, allowed
by plan 01 and docs/Data-sources.md: the site's User-Agent; every file closed;
the stations, sno-parks and their fitted formulas from the mountain's config
(mountains/<id>.json), applied by park_estimate, with every station's NWS grid
cell the config's (ADR-0021) and the clock passed in; and a base measured by a
station at it, shown from the nearest station, or with no number
(park_estimate.base_depth), a fitted base's output unchanged.
"""

import argparse
import datetime as dt
import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from pipeline.mountain import Mountain
from pipeline.mountain_read import config_path, read_mountain
from pipeline.settings import DEFAULT_MOUNTAIN, PACIFIC
from pipeline.snow_data import (
    FORECAST_PARKS,
    FORECAST_STATIONS,
    DepthContext,
    ParkEntry,
    StationEntry,
    model_days,
    park_entry,
    station_entry,
)
from pipeline.snow_history import SnowReadings, read_snow

log = logging.getLogger("update")

type JsonObject = dict[str, object]
type Clock = Callable[[], dt.datetime]
HISTORY_DAYS = 60  # history length for the NOHRSC fallback


class SnowData(TypedDict):
    generated_utc: str
    stations: dict[str, StationEntry]
    parks: dict[str, ParkEntry]
    notes: NotRequired[object]
    notes_error: NotRequired[str]


def _utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser()
    _ = ap.add_argument("--out", default="data.json")
    _ = ap.add_argument("--notes")
    _ = ap.add_argument(
        "--days", type=int, default=HISTORY_DAYS, help="history length for the NOHRSC fallback"
    )
    _ = ap.add_argument("--forecast", help="forecast.json from forecast.py, for projection ranges")
    _ = ap.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    return ap


def _read_forecast(path: str | None) -> JsonObject:
    if not path:
        return {}
    try:
        return cast("JsonObject", json.loads(Path(path).read_text(encoding="utf-8")))
    except Exception as e:  # noqa: BLE001 (the projections go on without ranges)
        log.warning("forecast.json not read: %s", e)
        return {}


def _sections(
    mountain: Mountain, readings: SnowReadings, fc: JsonObject, clock: Clock
) -> tuple[dict[str, StationEntry], dict[str, ParkEntry]]:
    """data.json's stations, then its sno-parks, whose depths come from the stations'."""
    stations = {
        s_.key: station_entry(s_, readings, model_days(fc, FORECAST_STATIONS, s_.key), clock)
        for s_ in mountain.stations
    }
    current = {k: s["latest"]["depth"] for k, s in stations.items() if s["latest"]}
    names = {s_.key: s_.name for s_ in mountain.stations}
    context = DepthContext(readings.history, current, names, clock)
    points = {p_.key: p_ for p_ in mountain.points}
    parks = {
        park.key: park_entry(
            park, points[park.point], context, model_days(fc, FORECAST_PARKS, park.key)
        )
        for park in mountain.parks
    }
    return stations, parks


def _add_notes(data: SnowData, notes: str | None) -> None:
    if not notes:
        return
    try:
        data["notes"] = cast("object", json.loads(Path(notes).read_text(encoding="utf-8")))
    except Exception as e:  # noqa: BLE001 (data.json says why it has no notes)
        data["notes_error"] = str(e)


def main(clock: Clock = _utc_now) -> None:
    """clock: the time now, aware, read where the old code read it (tests freeze it)."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    a = _parser().parse_args()
    out = str(a.out)  # pyright: ignore[reportAny]
    notes = cast("str | None", a.notes)
    mountain = read_mountain(config_path(str(a.mountain)))  # pyright: ignore[reportAny]
    now = clock().astimezone(dt.UTC)
    today = now.astimezone(PACIFIC).date()
    fc = _read_forecast(cast("str | None", a.forecast))
    readings = read_snow(mountain.stations, now, today, int(a.days))  # pyright: ignore[reportAny]
    stations, parks = _sections(mountain, readings, fc, clock)
    data: SnowData = {
        "generated_utc": now.replace(microsecond=0).isoformat(),
        "stations": stations,
        "parks": parks,
    }
    _add_notes(data, notes)
    _ = Path(out).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    for pk, p in parks.items():
        days = len(p["forecast"]["days"])
        log.info("%s %s %s %s forecast days: %s", pk, p["now"], p["verdict"], p["method"], days)


if __name__ == "__main__":
    main()
