"""One model download for every live mountain (plan 08, stage D's matrix refresh).

The refresh's `models` job downloads GFS, HRRR, ECMWF IFS and AIFS and the NWS
gridpoints once, read at every live mountain's points, each point keyed by
its mountain's id (`mt-hood/timberline`), inside one box holding all of them.
Each mountain's `data` job then takes its own share: its points under their
own keys, the model runs and the errors, which are the same for all. A share
holds exactly what downloading for that mountain alone would have, so the
forecast built from it is the same (tests/test_shared_models.py).

The NOMADS requests do not grow with mountains: the grib filter is asked for
one box per forecast hour whatever its size.
"""

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from pipeline.mountain import Box, Mountain

# forecast.py's point records: the latitude, longitude and NWS grid cell.
type ModelPoints = dict[str, dict[str, object]]
# Each model's rows per point key, as the fetchers return them.
type ModelRows = dict[str, object]

POINT_KEY_SEPARATOR = "/"
POINT_LAT = "lat"
POINT_LON = "lon"
POINT_NWS_GRID = "nws"


def model_points(mountain: Mountain) -> ModelPoints:
    """Every place the models are read at: the config's points, then its SNOTEL stations."""
    points: ModelPoints = {
        p.key: {POINT_LAT: p.lat, POINT_LON: p.lon, POINT_NWS_GRID: p.nws_grid}
        for p in mountain.points
    }
    for station in mountain.stations:
        points[station.key] = {
            POINT_LAT: station.lat,
            POINT_LON: station.lon,
            POINT_NWS_GRID: station.nws_grid,
        }
    return points


def shared_point_key(mountain_id: str, key: str) -> str:
    return f"{mountain_id}{POINT_KEY_SEPARATOR}{key}"


def shared_points(mountains: Iterable[Mountain]) -> ModelPoints:
    """Every mountain's points in one set, each keyed by its mountain's id."""
    return {
        shared_point_key(mountain.id, key): point
        for mountain in mountains
        for key, point in model_points(mountain).items()
    }


def covering_box(boxes: Iterable[Box]) -> Box:
    """The smallest box holding every one of them."""
    listed = list(boxes)
    if not listed:
        raise ValueError("covering_box: no boxes to cover")
    return Box(
        north=max(box.north for box in listed),
        south=min(box.south for box in listed),
        west=min(box.west for box in listed),
        east=max(box.east for box in listed),
    )


@dataclass(frozen=True)
class ModelDownload:
    """What forecast.py downloads: each model's run, rows per point, the NWS
    gridpoints' details per point, and each model's error, if it failed."""

    runs: dict[str, dt.datetime]
    raw: dict[str, ModelRows]
    nws_meta: dict[str, object]
    errors: dict[str, str]


def _own(keyed: Mapping[str, object], mountain_id: str) -> dict[str, object]:
    prefix = shared_point_key(mountain_id, "")
    return {key[len(prefix) :]: value for key, value in keyed.items() if key.startswith(prefix)}


def mountain_share(download: ModelDownload, mountain_id: str) -> ModelDownload:
    """One mountain's points under their own keys; the runs and errors are everyone's."""
    return ModelDownload(
        runs=download.runs,
        raw={model: _own(rows, mountain_id) for model, rows in download.raw.items()},
        nws_meta=_own(download.nws_meta, mountain_id),
        errors=download.errors,
    )
