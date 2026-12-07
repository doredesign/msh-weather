"""data.json's stations and sno-parks: depths, the NWS forecast and the projections.

Moved from the artifact's update.py without changing a number, an ordering
or a key. A sno-park's depth comes from park_estimate.base_depth.
"""

import datetime as dt
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import NotRequired, TypedDict, cast

from pipeline.depth_projection import (
    ModelDay,
    Projection,
    ProjectionRange,
    Verdict,
    project,
    project_range,
    verdict,
)
from pipeline.mountain import Park, Point, Station
from pipeline.nws_daily import (
    UPDATE_TIME,
    ForecastDay,
    daily_forecast,
    grid_elev_ft,
    gridpoint,
    nws,
)
from pipeline.park_estimate import SNOW_FIELD, base_depth, snow_fields
from pipeline.snow_history import History, SnowReadings

log = logging.getLogger("update")

type Clock = Callable[[], dt.datetime]
type JsonObject = dict[str, object]

# forecast.json's sections and field, for the models' snow range.
FORECAST_STATIONS = "stations"
FORECAST_PARKS = "parks"
FORECAST_DAYS = "days"
LATEST_SUFFIX = ":00Z"
WORDED_PERIODS = 10
PERIOD_NAME = "name"
SHORT_FORECAST = "shortForecast"
DETAILED_FORECAST = "detailedForecast"


class LatestDepth(TypedDict):
    depth: float
    time_utc: str


class StationForecast(TypedDict):
    grid: str
    grid_elev_ft: int
    updated: str | None
    days: list[ForecastDay]


class StationEntry(TypedDict):
    name: str
    elev: int
    triplet: str
    lat: float
    lon: float
    latest: LatestDepth | None
    series: list[tuple[str, float]]
    forecast: NotRequired[StationForecast | None]
    projection: NotRequired[Projection]
    projection_range: NotRequired[ProjectionRange]


class WordedPeriod(TypedDict):
    name: str
    short: str
    detail: str


class ParkForecast(TypedDict):
    grid: str
    grid_elev_ft: int | None
    updated: str | None
    days: list[ForecastDay]
    periods: list[WordedPeriod]


class ParkEntry(TypedDict):
    name: str
    elev: int
    lat: float
    lon: float
    now: float | None
    err: int | None
    method: str | None
    verdict: Verdict
    series: list[tuple[str, float]]
    forecast: ParkForecast
    projection: Projection
    projection_range: ProjectionRange
    snow: NotRequired[dict[str, str]]


@dataclass(frozen=True)
class DepthContext:
    """What every sno-park's depth is worked out from."""

    history: History
    current: dict[str, float]  # each station's latest depth
    station_names: dict[str, str]
    clock: Clock


def model_days(fc: JsonObject, section: str, key: str) -> list[ModelDay] | None:
    """forecast.json's days for one station or sno-park, if it has them."""
    entries = cast("dict[str, JsonObject]", fc.get(section, {}))
    return cast("list[ModelDay] | None", entries.get(key, {}).get(FORECAST_DAYS))


def _station_forecast(
    station: Station, depth: float | None, days: list[ModelDay] | None, clock: Clock
) -> tuple[StationForecast, Projection, ProjectionRange]:
    grid = station.nws_grid  # chosen once and kept in the config (ADR-0021)
    g = gridpoint(grid)
    fdays = daily_forecast(g, clock)
    forecast: StationForecast = {
        "grid": grid,
        "grid_elev_ft": grid_elev_ft(g),
        "updated": cast("str | None", g.get(UPDATE_TIME)),
        "days": fdays,
    }
    projection = project(depth, fdays) if depth is not None and fdays else []
    band = project_range(depth, fdays, days) if depth is not None else []
    return forecast, projection, band


def station_entry(
    station: Station, readings: SnowReadings, days: list[ModelDay] | None, clock: Clock
) -> StationEntry:
    k = station.key
    series = [(d, v[k]) for d, v in readings.history.items() if k in v]
    lt = readings.latest.get(k)
    cur_depth = lt[0] if lt else (series[-1][1] if series else None)
    entry: StationEntry = {
        "name": station.name,
        "elev": station.elev_ft,
        "triplet": station.triplet,
        "lat": station.lat,
        "lon": station.lon,
        "latest": {"depth": lt[0], "time_utc": lt[1] + LATEST_SUFFIX} if lt else None,
        "series": series,
    }
    try:
        forecast, projection, band = _station_forecast(station, cur_depth, days, clock)
    except Exception as e:  # noqa: BLE001 (the station is listed without a forecast)
        entry["forecast"], entry["projection"], entry["projection_range"] = None, [], []
        log.warning("station forecast failed %s %s", k, e)
    else:
        entry["forecast"], entry["projection"], entry["projection_range"] = (
            forecast,
            projection,
            band,
        )
    return entry


def _park_forecast(point: Point, clock: Clock) -> ParkForecast:
    try:
        grid, text = nws(point.nws_grid)
        fdays = daily_forecast(grid, clock)
        elev = grid_elev_ft(grid)
        periods: list[WordedPeriod] = [
            {
                "name": cast("str", t[PERIOD_NAME]),
                "short": cast("str", t[SHORT_FORECAST]),
                "detail": cast("str", t[DETAILED_FORECAST]),
            }
            for t in text[:WORDED_PERIODS]
        ]
        updated = cast("str | None", grid.get(UPDATE_TIME))
    except Exception:  # noqa: BLE001 (the sno-park is listed without a forecast)
        return {
            "grid": point.nws_grid,
            "grid_elev_ft": None,
            "updated": None,
            "days": [],
            "periods": [],
        }
    return {
        "grid": point.nws_grid,
        "grid_elev_ft": elev,
        "updated": updated,
        "days": fdays,
        "periods": periods,
    }


def park_entry(
    park: Park, point: Point, context: DepthContext, days: list[ModelDay] | None
) -> ParkEntry:
    found = base_depth(park.snow, context.current, context.station_names)
    est, method, err = (
        (found.depth_in, found.method, found.typical_error_in) if found else (None, None, None)
    )
    series: list[tuple[str, float]] = []
    for d, vals in context.history.items():
        e = base_depth(park.snow, vals, context.station_names)
        if e is not None:
            series.append((d, round(e.depth_in, 1)))
    forecast = _park_forecast(point, context.clock)
    fdays = forecast["days"]
    entry: ParkEntry = {
        "name": park.name,
        "elev": park.elev_ft,
        "lat": point.lat,
        "lon": point.lon,
        "now": None if est is None else round(est, 1),
        "err": err,
        "method": method,
        "verdict": verdict(est),
        "series": series,
        "forecast": forecast,
        "projection": project(est, fdays) if est is not None and fdays else [],
        "projection_range": project_range(est, fdays, days) if est is not None and fdays else [],
    }
    snow = snow_fields(park.snow).get(SNOW_FIELD)
    if snow is not None:
        entry["snow"] = snow
    return entry
