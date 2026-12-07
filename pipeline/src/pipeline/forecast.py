"""Multi-model forecast for one mountain: its summit levels, SNOTEL stations and sno-parks.

Pulls raw output from five sources, works each one out at the summit and at
each sno-park, and writes forecast.json with the middle value (median) and
the full range across models for every period, so disagreement shows up as a
wide range instead of being averaged away.

Sources (all free, no keys):
  GFS 0.25 deg  NOAA, via the NOMADS grib filter (point subset)
  ECMWF IFS     ECMWF open data 0.25 deg (byte-range download of the needed fields)
  ECMWF AIFS    ECMWF's machine-learning model, same open data portal
  HRRR 3 km     NOAA, via the NOMADS grib filter (first 48 h only)
  NWS           National Weather Service gridpoint forecast (forecaster-edited blend)
Plus the NWS Area Forecast Discussion (Cascades paragraphs, verbatim) and
SNOTEL precipitation/depth, appended to forecast_log.json for later
calibration of model snow against what actually fell.

Usage:
  msh-forecast [--mountain ID] [--out forecast.json] [--log forecast_log.json]
               [--notes forecasters.json]
  msh-forecast --fetch-for ID [ID ...] --models models.pkl
      download once for every mountain named
  msh-forecast --mountain ID --models models.pkl [--out ...]
      one mountain's forecast from that download
Needs the pipeline's `forecast` dependency group (numpy, pygrib).

Moved from reference/artifact-2026-12-02/tools/forecast.py.txt. The forecast
math is the artifact's and changes only through a plan (CLAUDE.md); plan 08
split it into the forecast_*, grib_read, model_steps, point_weather and
period_summary modules without changing a byte of output
(tests/test_golden.py). Its edits since the artifact, all allowed by plan 01
and docs/Data-sources.md: the site's User-Agent; NOMADS grib filter requests
10 s apart (request_spacing.py); GRIB downloads in the system temp folder;
every file closed; a wind direction tie going to the first model in model
order (ADR-0019); the mountain's points, stations, levels, boxes and office
from its config, with each point's NWS grid cell chosen there (ADR-0021) and
the clock passed in; and the download as one function, so the refresh can
download once for every live mountain (--fetch-for, shared_models.py).
"""

import argparse
import datetime as dt
import json
import logging
import pickle
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from pipeline.forecast_document import build_forecast
from pipeline.forecast_download import download
from pipeline.forecast_log import fetch_snotel, update_log
from pipeline.forecast_settings import UTC
from pipeline.forecast_text import fetch_access, fetch_afd
from pipeline.mountain import Mountain, Nomads
from pipeline.mountain_read import config_path, read_mountain
from pipeline.settings import DEFAULT_MOUNTAIN
from pipeline.shared_models import (
    ModelDownload,
    ModelRows,
    covering_box,
    model_points,
    mountain_share,
    shared_points,
)

log = logging.getLogger("forecast")

type Clock = Callable[[], dt.datetime]
# --from-cache reads, and --cache writes, the download as this tuple.
type CachedRun = tuple[
    dict[str, dt.datetime], dict[str, ModelRows], dict[str, object], dict[str, str]
]

AFD_ERROR = "afd"
NOTES_ERROR = "notes"
ACCESS_ERROR = "{key}_access"
RUN_TIME_FORMAT = "%d %HZ"


@dataclass(frozen=True)
class ForecastPaths:
    out: str  # forecast.json
    log: str  # forecast_log.json, read and written back
    notes: str | None  # forecasters.json, merged in when given


def _utc_now() -> dt.datetime:
    return dt.datetime.now(UTC)


def _report(download_runs: dict[str, dt.datetime], errors: dict[str, str]) -> None:
    runs = {str(m): t.strftime(RUN_TIME_FORMAT) for m, t in download_runs.items()}
    log.info("runs: %s errors: %s", runs, errors)


def finish(paths: ForecastPaths, mountain: Mountain, got: ModelDownload, clock: Clock) -> None:
    """forecast.json and the log from one download; clock: the time now, aware."""
    errors = got.errors
    fc = build_forecast(mountain, got, clock())
    if mountain.access is not None:
        try:
            fc["access"] = {mountain.access.key: fetch_access(mountain.access.url, clock)}
        except Exception as e:  # noqa: BLE001 (named in errors; the forecast goes on)
            errors[ACCESS_ERROR.format(key=mountain.access.key)] = str(e)
    try:
        fc["afd"] = fetch_afd(mountain.nws_office)
    except Exception as e:  # noqa: BLE001 (named in errors; the forecast goes on)
        errors[AFD_ERROR] = str(e)
    if paths.notes:
        try:
            fc["forecasters"] = cast(
                "object", json.loads(Path(paths.notes).read_text(encoding="utf-8"))
            )
        except Exception as e:  # noqa: BLE001 (named in errors; the forecast goes on)
            errors[NOTES_ERROR] = str(e)
    _ = Path(paths.out).write_text(json.dumps(fc, separators=(",", ":")), encoding="utf-8")
    try:
        obs = fetch_snotel(mountain.stations, clock().astimezone(UTC).date())
        update_log(paths.log, fc, obs, [pk.key for pk in mountain.parks])
    except Exception as e:  # noqa: BLE001 (the forecast is written; msh-check catches a stale log)
        log.warning("log not updated: %s", e)
    _report(got.runs, errors)


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser()
    _ = ap.add_argument("--out", default="forecast.json")
    _ = ap.add_argument("--log", default="forecast_log.json")
    _ = ap.add_argument("--notes", help="forecasters.json: short human-read summaries (NWAC etc.)")
    _ = ap.add_argument(
        "--cache", help="save downloaded model data here (pickle) for reuse with --from-cache"
    )
    _ = ap.add_argument("--from-cache", action="store_true", help="skip downloading; reuse --cache")
    _ = ap.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    _ = ap.add_argument(
        "--fetch-for",
        nargs="+",
        metavar="ID",
        help="download once for every mountain named, into --models, and stop",
    )
    _ = ap.add_argument(
        "--models",
        help="a shared download (pickle): written with --fetch-for, else read for --mountain",
    )
    return ap


def _fetch_for(ids: list[str], models: str | None, cache: str | None, clock: Clock) -> None:
    if not models:
        raise SystemExit("forecast: --fetch-for needs --models, the file to write")
    mountains = [read_mountain(config_path(m)) for m in ids]
    boxes = Nomads(
        gfs_box=covering_box(m.nomads.gfs_box for m in mountains),
        hrrr_box=covering_box(m.nomads.hrrr_box for m in mountains),
    )
    shared = download(shared_points(mountains), boxes, clock, cache)
    _ = Path(models).write_bytes(pickle.dumps(shared))
    _report(shared.runs, shared.errors)


def _cached(cache: str) -> ModelDownload:
    runs, raw, nws_meta, errors = cast("CachedRun", pickle.loads(Path(cache).read_bytes()))  # noqa: S301 (this job's own file)
    return ModelDownload(runs=runs, raw=raw, nws_meta=nws_meta, errors=errors)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    a = _parser().parse_args()
    notes = cast("str | None", a.notes)
    paths = ForecastPaths(out=str(a.out), log=str(a.log), notes=notes)  # pyright: ignore[reportAny]
    cache = cast("str | None", a.cache)
    models = cast("str | None", a.models)
    fetch_for = cast("list[str] | None", a.fetch_for)
    clock = _utc_now
    if fetch_for:
        _fetch_for(fetch_for, models, cache, clock)
        return
    mountain = read_mountain(config_path(str(a.mountain)))  # pyright: ignore[reportAny]
    if models:
        shared = cast("ModelDownload", pickle.loads(Path(models).read_bytes()))  # noqa: S301 (this run's own download)
        finish(paths, mountain, mountain_share(shared, mountain.id), clock)
        return
    if a.from_cache:  # pyright: ignore[reportAny]
        if not cache:
            raise SystemExit("forecast: --from-cache needs --cache, the file to read")
        finish(paths, mountain, _cached(cache), clock)
        return
    got = download(model_points(mountain), mountain.nomads, clock, cache)
    if cache:
        cached: CachedRun = (got.runs, got.raw, got.nws_meta, got.errors)
        _ = Path(cache).write_bytes(pickle.dumps(cached))
    finish(paths, mountain, got, clock)


if __name__ == "__main__":
    main()
