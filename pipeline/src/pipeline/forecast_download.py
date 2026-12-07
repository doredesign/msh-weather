"""Every model's latest run, read at the points: the forecast's one download.

A model that fails is named in the errors and the rest go on. Moved from the
artifact's forecast.py without changing a request; plan 08 made it one
function, so the refresh can download once for every live mountain.
"""

import concurrent.futures as cf
import datetime as dt
import pickle
import threading
from collections.abc import Callable
from pathlib import Path
from typing import cast

from pipeline.forecast_ecmwf import fetch_ecmwf, latest_ecmwf
from pipeline.forecast_gfs import fetch_gfs, latest_gfs
from pipeline.forecast_hrrr import fetch_hrrr, latest_hrrr
from pipeline.forecast_nws import fetch_nws
from pipeline.forecast_settings import (
    AIFS_HOURS,
    AIFS_PATH,
    ECMWF_HOURS,
    ECMWF_LAST_STEP_H,
    FT,
    IFS_PATH,
    MODEL_WORKERS,
    Model,
)
from pipeline.model_steps import NwsHour, NwsMeta, NwsStep, Steps
from pipeline.mountain import Nomads
from pipeline.shared_models import ModelDownload, ModelPoints, ModelRows

type Clock = Callable[[], dt.datetime]
type Finished = dict[tuple[str, str], Steps]  # (model, run) -> its rows
PARTIAL_SUFFIX = ".partial"


def _latest_runs(clock: Clock) -> tuple[dict[str, dt.datetime], dict[str, str]]:
    runs: dict[str, dt.datetime] = {}
    errors: dict[str, str] = {}
    jobs: dict[str, Callable[[], dt.datetime]] = {
        Model.GFS: lambda: latest_gfs(clock()),
        Model.IFS: lambda: latest_ecmwf(IFS_PATH, ECMWF_LAST_STEP_H, clock()),
        Model.AIFS: lambda: latest_ecmwf(AIFS_PATH, ECMWF_LAST_STEP_H, clock()),
        Model.HRRR: lambda: latest_hrrr(clock()),
    }
    for name, job in jobs.items():
        try:
            runs[name] = job()
        except Exception as e:  # noqa: BLE001 (a model with no run is named in errors; the rest go on)
            errors[name] = str(e)
    return runs, errors


def _read_partial(cache: str | None) -> Finished:
    if not cache:
        return {}
    try:
        # models finished by an earlier, interrupted run
        return cast("Finished", pickle.loads(Path(cache + PARTIAL_SUFFIX).read_bytes()))  # noqa: S301 (this job's own file)
    except Exception:  # noqa: BLE001 (no usable partial file means starting over)
        return {}


def _fetch_models(
    points: ModelPoints, boxes: Nomads, runs: dict[str, dt.datetime], cache: str | None
) -> dict[str, Callable[[], Steps]]:
    """Each model's fetch, keeping finished ones in the cache's partial file."""
    fetchers: dict[str, Callable[[], Steps]] = {
        Model.GFS: lambda: fetch_gfs(runs[Model.GFS], points, boxes.gfs_box),
        Model.IFS: lambda: fetch_ecmwf(IFS_PATH, runs[Model.IFS], ECMWF_HOURS, points),
        Model.AIFS: lambda: fetch_ecmwf(AIFS_PATH, runs[Model.AIFS], AIFS_HOURS, points),
        Model.HRRR: lambda: fetch_hrrr(runs[Model.HRRR], points, boxes.hrrr_box),
    }
    lock = threading.Lock()
    partial = _read_partial(cache)

    def run_one(n: str) -> Callable[[], Steps]:
        def fetch() -> Steps:
            key = (n, runs[n].isoformat())
            if key in partial:
                return partial[key]
            res = fetchers[n]()
            if cache:
                with lock:
                    partial[key] = res
                    _ = Path(cache + PARTIAL_SUFFIX).write_bytes(pickle.dumps(partial))
            return res

        return fetch

    return {n: run_one(n) for n in fetchers if n in runs}


def _with_ground(nws_raw: dict[str, list[NwsHour]], nws_meta: dict[str, NwsMeta]) -> ModelRows:
    """Each NWS hour with its grid cell's ground height, which the forecast lapses from."""
    return {
        k: [NwsStep(**r, grid_elev_m=nws_meta[k]["elev_ft"] * FT) for r in rows]
        for k, rows in nws_raw.items()
    }


def download(
    points: ModelPoints, boxes: Nomads, clock: Clock, cache: str | None = None
) -> ModelDownload:
    """Every model's latest run, read at the points; a model that fails is named in errors.
    cache: a path whose .partial file keeps finished models, so a rerun skips them."""
    runs, errors = _latest_runs(clock)
    raw: dict[str, ModelRows] = {}
    jobs = _fetch_models(points, boxes, runs, cache)
    with cf.ThreadPoolExecutor(MODEL_WORKERS) as ex:
        futs = {n: ex.submit(job) for n, job in jobs.items()}
        for n, f in futs.items():
            try:
                raw[n] = dict(f.result())
            except Exception as e:  # noqa: BLE001 (a model that fails is named in errors)
                errors[n] = str(e)
    nws_meta: dict[str, object] = {}
    try:
        nws_raw, got_meta = fetch_nws(points)
        raw[Model.NWS] = _with_ground(nws_raw, got_meta)
        nws_meta = dict(got_meta)
    except Exception as e:  # noqa: BLE001 (the forecast goes on without the NWS)
        errors[Model.NWS] = str(e)
        nws_meta = {}
    return ModelDownload(runs=runs, raw=raw, nws_meta=nws_meta, errors=errors)
