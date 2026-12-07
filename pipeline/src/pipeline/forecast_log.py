"""The forecast log: each day's model snow next to what SNOTEL measured, for later calibration.

Moved from the artifact's forecast.py without changing a request or a byte
the log holds.
"""

import datetime as dt
import json
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, cast

from pipeline import forecast_fetch
from pipeline.forecast_settings import (
    LOG_PARK_DAYS,
    LOG_SUMMIT_PERIODS,
    SNOTEL_LOG,
    SNOTEL_LOG_DAYS,
)
from pipeline.mountain import Station

if TYPE_CHECKING:
    from pipeline.forecast_document import ForecastDoc, PeriodForecast

type JsonObject = dict[str, object]
type Observations = dict[str, dict[str, dict[str, object]]]  # date -> station name -> element

# AWDB's field names.
STATION_TRIPLET = "stationTriplet"
DATA = "data"
STATION_ELEMENT = "stationElement"
ELEMENT_CODE = "elementCode"
VALUES = "values"
DATE = "date"
VALUE = "value"

LOG_ABOUT = "Daily model forecasts next to SNOTEL observations, for calibrating model snow."
SUMMIT = "summit"
FORECASTS = "forecasts"
OBS = "obs"
ISSUED_DATE_CHARS = 10


def fetch_snotel(stations: Iterable[Station], today: dt.date) -> Observations:
    names = {s.triplet: s.name for s in stations}
    if not names:  # a mountain with no station (AWDB answers a request for none with 400)
        return {}
    end = today
    begin = end - dt.timedelta(days=SNOTEL_LOG_DAYS)
    url = SNOTEL_LOG.format(triplets=",".join(names), begin=begin, end=end)
    out: Observations = {}
    for stn in cast("list[JsonObject]", json.loads(forecast_fetch.get(url))):
        triplet = cast("str", stn[STATION_TRIPLET])
        name = names.get(triplet, triplet)
        for el in cast("list[JsonObject]", stn.get(DATA, [])):
            code = cast("str", cast("JsonObject", el[STATION_ELEMENT])[ELEMENT_CODE])
            for v in cast("list[JsonObject]", el.get(VALUES, [])):
                out.setdefault(cast("str", v[DATE]), {}).setdefault(name, {})[code] = v.get(VALUE)
    return out


def _read_log(path: str) -> JsonObject:
    try:
        return cast("JsonObject", json.loads(Path(path).read_text(encoding="utf-8")))
    except Exception:  # noqa: BLE001 (no readable log starts a new one; msh-check refuses a shrunken log)
        return {"about": LOG_ABOUT, FORECASTS: {}, OBS: {}}


def _models(period: "PeriodForecast") -> JsonObject:
    return {
        m: {"precip_in": v["precip_in"], "snow_in": v["snow_in"]}
        for m, v in period["models"].items()
        if v
    }


def update_log(path: str, fc: "ForecastDoc", obs: Observations, park_keys: list[str]) -> None:
    log = _read_log(path)
    issued = fc["generated_utc"][:ISSUED_DATE_CHARS]
    entry: JsonObject = {
        pk: [
            {"date": d["date"], "models": _models(d)}
            for d in fc["parks"][pk]["days"][:LOG_PARK_DAYS]
        ]
        for pk in park_keys
    }
    entry[SUMMIT] = [
        {"date": p["date"], "period": p["period"], "models": _models(p)}
        for p in fc["mountain"]["levels"][0]["periods"][:LOG_SUMMIT_PERIODS]
    ]
    cast("JsonObject", log[FORECASTS])[issued] = entry
    logged = cast("JsonObject", log[OBS])
    for d, v in obs.items():
        logged[d] = v
    _ = Path(path).write_text(json.dumps(log, separators=(",", ":")), encoding="utf-8")
