"""forecast.json's numbers from one download: every level, station and sno-park, period by period.

Pure: the download and the time are passed in. Moved from the artifact's
forecast.py without changing a formula, an ordering or a key.
"""

import datetime as dt
from typing import NotRequired, TypedDict

from pipeline.forecast_periods import Period, periods_daily, periods_summit
from pipeline.forecast_series import Series, build_timeseries
from pipeline.forecast_settings import FT, LABELS, MIN_PERIOD_MODELS, PT, UTC, Model, PrecipType
from pipeline.forecast_text import Access, Discussion
from pipeline.model_steps import NWS_UPDATED, nws_meta
from pipeline.mountain import Level, Mountain
from pipeline.period_summary import (
    ModelPeriod,
    Span,
    Spread,
    agreement,
    precip_type,
    spread,
    summarize,
)
from pipeline.point_weather import PointRow, point_rows
from pipeline.shared_models import ModelDownload, ModelRows

type PointSeries = dict[str, list[PointRow]]


class PeriodForecast(TypedDict):
    date: str
    period: str
    start: str
    end: str
    tmax: Spread | None
    tmin: Spread | None
    wind: Spread | None
    gust: Spread | None
    precip: Spread | None
    snow: Spread | None
    frz: Spread | None
    wind_dir: str | None
    agree: str
    models: dict[str, ModelPeriod]
    type: NotRequired[PrecipType]


class LevelHead(TypedDict):
    id: str
    name: str
    place: str
    elev_ft: int
    season: NotRequired[str]


class LevelForecast(LevelHead):
    series: Series
    periods: list[PeriodForecast]


class PointForecast(TypedDict):
    elev_ft: int
    days: list[PeriodForecast]


class MountainForecast(TypedDict):
    levels: list[LevelForecast]


class ForecastDoc(TypedDict):
    generated_utc: str
    runs: dict[str, str | None]
    labels: dict[str, str]
    errors: dict[str, str]
    nws: dict[str, object]
    mountain: MountainForecast
    stations: dict[str, PointForecast]
    parks: dict[str, PointForecast]
    access: NotRequired[dict[str, Access]]
    afd: NotRequired[Discussion]
    forecasters: NotRequired[object]


def point_series(raw: dict[str, ModelRows], point: str, elev_ft: int) -> PointSeries:
    return {m: point_rows(m, raw[m][point], elev_ft * FT) for m in raw if point in raw[m]}


def _period(series: PointSeries, p: Period, now: dt.datetime, *, nws_snow: bool) -> PeriodForecast:
    span = Span(p.start, p.end)
    summaries = {
        m: summarize(rows, span, now, use_nws_snow=(m == Model.NWS and nws_snow))
        for m, rows in series.items()
    }
    models = {m: v for m, v in summaries.items() if v}
    vals = models.values()
    tmax = spread(v["tmax_f"] for v in vals)
    wind = spread(v.get("wind_mph") for v in vals)
    precip = spread(v["precip_in"] for v in vals)
    snow = spread(v["snow_in"] for v in vals)
    dirs = [d for v in vals if (d := v.get("wind_dir"))]
    return {
        "date": p.date.isoformat(),
        "period": p.name,
        "start": p.start.replace(microsecond=0).isoformat(),
        "end": p.end.replace(microsecond=0).isoformat(),
        "tmax": tmax,
        "tmin": spread(v["tmin_f"] for v in vals),
        "wind": wind,
        "gust": spread(v.get("gust_mph") for v in vals),
        "precip": precip,
        "snow": snow,
        "frz": spread(v["frz_ft"] for v in vals),
        # the most common direction; a tie goes to the first model in model order
        "wind_dir": max(dirs, key=dirs.count) if dirs else None,
        "agree": agreement(tmax, wind, snow, precip),
        "models": models,
    }


def point_periods(
    series: PointSeries, periods: list[Period], now: dt.datetime, *, nws_snow: bool
) -> list[PeriodForecast]:
    return [_period(series, p, now, nws_snow=nws_snow) for p in periods]


def _level_head(level: Level) -> LevelHead:
    head: LevelHead = {
        "id": level.id,
        "name": level.name,
        "place": level.place,
        "elev_ft": level.elev_ft,
    }
    if level.season is not None:
        head["season"] = str(level.season)
    return head


def _level(
    level: Level, raw: dict[str, ModelRows], mountain: Mountain, now: dt.datetime
) -> LevelForecast:
    series = point_series(raw, level.point, level.elev_ft)
    plist = periods_summit(now.astimezone(PT), mountain.summit)
    periods = point_periods(series, plist, now, nws_snow=False)
    for p in periods:
        p["type"] = precip_type(p["models"])
    ts = build_timeseries(series, now)
    kept = [p for p in periods if ts["times"] and len(p["models"]) >= MIN_PERIOD_MODELS]
    return {**_level_head(level), "series": ts, "periods": kept}


def _runs(download: ModelDownload, summit_point: str) -> dict[str, str | None]:
    runs: dict[str, str | None] = {m: t.isoformat() for m, t in download.runs.items()}
    if download.nws_meta:
        meta = download.nws_meta.get(summit_point)
        runs[Model.NWS] = nws_meta(meta).get(NWS_UPDATED) if meta is not None else None
    return runs


def build_forecast(mountain: Mountain, download: ModelDownload, now: dt.datetime) -> ForecastDoc:
    """forecast.json before its written parts; errors is the download's own dict, added to later."""
    now = now.astimezone(UTC)
    now_pt = now.astimezone(PT)
    raw = download.raw
    daily = periods_daily(now_pt)
    return {
        "generated_utc": now.replace(microsecond=0).isoformat(),
        "runs": _runs(download, mountain.levels[0].point),
        "labels": dict(LABELS),
        "errors": download.errors,
        "nws": download.nws_meta,
        "mountain": {"levels": [_level(level, raw, mountain, now) for level in mountain.levels]},
        "stations": {
            s.key: {
                "elev_ft": s.elev_ft,
                "days": point_periods(
                    point_series(raw, s.key, s.elev_ft), daily, now, nws_snow=True
                ),
            }
            for s in mountain.stations
            if any(s.key in raw[m] for m in raw)
        },
        "parks": {
            pk.key: {
                "elev_ft": pk.elev_ft,
                "days": point_periods(
                    point_series(raw, pk.point, pk.elev_ft), daily, now, nws_snow=True
                ),
            }
            for pk in mountain.parks
        },
    }
