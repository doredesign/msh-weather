"""GFS 0.25 degree from NOAA, through the NOMADS grib filter, read at every point.

Moved from the artifact's forecast.py without changing a formula or a request.
"""

import datetime as dt

from pipeline import forecast_fetch
from pipeline.forecast_settings import (
    CYCLE_H,
    GFS_BUCKET_H,
    GFS_FILE,
    GFS_FILTER,
    GFS_HOURS,
    GFS_LEVEL_PARAM,
    GFS_LON_OFFSET,
    GFS_PRESSURE_LEVELS,
    GFS_RUN_INDEX,
    GFS_SUBREGION,
    GFS_VARIABLES,
    KELVIN,
    NOMADS_LOOKBACK_H,
    RUN_DAY_FORMAT,
    UTC,
)
from pipeline.grib_read import (
    ABOVE_GROUND,
    HEIGHT,
    ISOBARIC,
    PRECIP,
    STEP_RANGE_SEPARATOR,
    TEMPERATURE,
    U_WIND,
    V_WIND,
    WIND_10M,
    Message,
    bilinear_many,
    complete_levels,
    grib_path,
    read_messages,
    ten_meter_wind,
)
from pipeline.model_steps import Level, ModelStep, Steps, lat_lon
from pipeline.mountain import Box
from pipeline.shared_models import ModelPoints


def latest_gfs(now: dt.datetime) -> dt.datetime:
    for back in range(0, NOMADS_LOOKBACK_H, CYCLE_H):
        t = now - dt.timedelta(hours=back)
        cyc = (t.hour // CYCLE_H) * CYCLE_H
        d = t.strftime(RUN_DAY_FORMAT)
        if forecast_fetch.exists(GFS_RUN_INDEX.format(day=d, cycle=cyc)):
            return dt.datetime.strptime(d, RUN_DAY_FORMAT).replace(hour=cyc, tzinfo=UTC)
    raise RuntimeError("no complete GFS run found")


def _filter_url(init: dt.datetime, hour: int, box: Box) -> str:
    sub = GFS_SUBREGION.format(
        north=box.north,
        south=box.south,
        west=box.west + GFS_LON_OFFSET,
        east=box.east + GFS_LON_OFFSET,
    )
    return GFS_FILTER.format(
        day=init.strftime(RUN_DAY_FORMAT),
        cycle=init.hour,
        hour=hour,
        levels="".join(GFS_LEVEL_PARAM.format(level=p) for p in GFS_PRESSURE_LEVELS),
        variables=GFS_VARIABLES,
        subregion=sub,
    )


def _in_bucket(step_range: str | int, block: int, hour: int) -> bool:
    """Whether a precipitation field is the one for this hour's 6 h bucket."""
    if STEP_RANGE_SEPARATOR not in str(step_range):
        return False
    a, b = map(int, str(step_range).split(STEP_RANGE_SEPARATOR))
    return a == block and b == hour


def _read_point(
    msgs: list[Message], values: list[float], hour: int
) -> tuple[list[Level], float | None, tuple[float, float] | None]:
    """One point's profile, bucket precipitation and 10 m wind from one hour's fields."""
    block = ((hour - 1) // GFS_BUCKET_H) * GFS_BUCKET_H if hour else 0
    levels: dict[int, dict[str, float]] = {}
    tp = None
    w10: dict[str, float] = {}
    for m, value in zip(msgs, values, strict=True):
        if m.typeOfLevel == ISOBARIC:
            levels.setdefault(m.level, {})[m.shortName] = value
        elif m.typeOfLevel == ABOVE_GROUND and m.shortName in WIND_10M:
            w10[m.shortName] = value
        elif m.shortName == PRECIP and _in_bucket(m.stepRange, block, hour):
            tp = value
    prof: list[Level] = [
        (lv[HEIGHT], lv[TEMPERATURE] - KELVIN, lv[U_WIND], lv[V_WIND])
        for lv in complete_levels(levels.values())
    ]
    return prof, tp, ten_meter_wind(w10)


def fetch_gfs(init: dt.datetime, points: ModelPoints, box: Box) -> Steps:
    out: Steps = {k: [] for k in points}
    base = dict.fromkeys(points, 0.0)  # precip total at the start of the current 6 h block
    forecast_fetch.prefetch(
        [(_filter_url(init, fh, box), grib_path(GFS_FILE.format(hour=fh))) for fh in GFS_HOURS]
    )
    keys = list(points)
    pts = [lat_lon(points[k], k) for k in keys]
    for fh in GFS_HOURS:
        msgs = read_messages(grib_path(GFS_FILE.format(hour=fh)))
        at = [dict(zip(keys, bilinear_many(m, pts), strict=True)) for m in msgs]  # decode once
        for k in points:
            prof, tp, w10 = _read_point(msgs, [mv[k] for mv in at], fh)
            # GFS precip comes in buckets that restart every 6 h (0-3, 0-6, 6-9, 6-12, ...)
            precip_acc = base[k] + (tp or 0.0)
            if fh and fh % GFS_BUCKET_H == 0:
                base[k] = precip_acc
            step: ModelStep = {
                "valid": init + dt.timedelta(hours=fh),
                "prof": prof,
                "acc": precip_acc,
                "w10": w10,
            }
            out[k].append(step)
    return out
