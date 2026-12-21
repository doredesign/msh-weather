"""msh-forecast --rows: each source's own steps at every station and sno-park (plan 13, stage A).

Run on the golden refresh (tests/fixtures/golden/, recorded 2026-12-05): the
rows must be the ones the day's numbers in forecast.json were summed from,
and asking for them must not change a byte of forecast.json or the log.
"""

import base64
import datetime as dt
import gzip
import json
import types
from pathlib import Path
from typing import cast
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import pytest

from pipeline import forecast
from pipeline.json_shape import JsonObject, as_list, as_number, as_object, as_str, read_json
from pipeline.mountain import Mountain
from pipeline.mountain_read import config_path, read_mountain
from pipeline.source_log_settings import ROW_COLUMNS, RowsField, Source

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
NOTES = Path(__file__).parent / "fixtures" / "state"
FORECAST_NOW = dt.datetime(2026, 12, 5, 0, 20, 36, tzinfo=dt.UTC)
MM_PER_IN = 25.4
STATION = "jl"
# The third forecast day: a whole day, well inside every global source's run.
WHOLE_DAY = 2
ROUNDING_IN = 0.011
TRIPLETS_PARAM = "stationTriplets"


def read_gz(name: str) -> object:
    with gzip.open(GOLDEN / name, "rt", encoding="utf-8") as file:
        return cast("object", json.load(file))


def revive(value: object) -> object:
    """Undo the fixture's encoding of datetimes ($dt) and tuples ($t)."""
    if isinstance(value, dict):
        tagged = cast("JsonObject", value)
        if "$dt" in tagged:
            return dt.datetime.fromisoformat(cast("str", tagged["$dt"]))
        if "$t" in tagged:
            return tuple(revive(item) for item in cast("list[object]", tagged["$t"]))
        return {key: revive(item) for key, item in tagged.items()}
    if isinstance(value, list):
        return [revive(item) for item in cast("list[object]", value)]
    return value


def request_key(url: str) -> str:
    """The recorded request, with SNOTEL station lists in a fixed order."""
    parts = urlsplit(url)
    query = [
        (name, ",".join(sorted(value.split(","))) if name == TRIPLETS_PARAM else value)
        for name, value in parse_qsl(parts.query, keep_blank_values=True)
    ]
    return urlunsplit(parts._replace(query=urlencode(query)))


def recorded_get(url: str, **_options: float) -> bytes:
    """Answer only what the recorded run fetched in its finish step."""
    bodies = cast("dict[str, str]", read_gz("forecast-responses.json.gz"))
    key = request_key(url)
    if key not in bodies:
        raise AssertionError(f"the recorded run never fetched {key}")
    return base64.b64decode(bodies[key])


@pytest.fixture
def st_helens() -> Mountain:
    return read_mountain(config_path("mt-st-helens"))


@pytest.fixture
def run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, st_helens: Mountain) -> Path:
    """The golden refresh's finish step, with --rows."""
    monkeypatch.setattr(forecast, "get", recorded_get)
    recorded = cast("JsonObject", revive(read_gz("forecast-raw.json.gz")))
    paths = types.SimpleNamespace(
        out=str(tmp_path / "forecast.json"),
        log=str(tmp_path / "forecast_log.json"),
        notes=str(NOTES / "forecasters.json"),
        rows=str(tmp_path / "rows.json"),
    )
    forecast.finish(
        paths,
        st_helens,
        recorded["runs"],
        recorded["raw"],
        recorded["nws_meta"],
        recorded["errors"],
        lambda: FORECAST_NOW,
    )
    return tmp_path


def rows_places(folder: Path) -> JsonObject:
    rows = as_object(read_json(folder / "rows.json"), "rows.json")
    return as_object(rows[RowsField.PLACES], "rows.json places")


def test_asking_for_rows_changes_no_byte_of_the_forecast_or_the_log(run: Path) -> None:
    golden = gzip.decompress((GOLDEN / "forecast.json.gz").read_bytes())
    golden_log = gzip.decompress((GOLDEN / "forecast_log.json.gz").read_bytes())
    assert (run / "forecast.json").read_bytes() == golden
    assert (run / "forecast_log.json").read_bytes() == golden_log


def test_the_rows_are_the_golden_refreshs_rows_byte_for_byte(run: Path) -> None:
    golden = gzip.decompress((GOLDEN / "rows.json.gz").read_bytes())
    assert (run / "rows.json").read_bytes() == golden


def test_rows_cover_every_station_and_sno_park_with_the_forecasts_stamp(
    run: Path, st_helens: Mountain
) -> None:
    rows = as_object(read_json(run / "rows.json"), "rows.json")
    forecast_json = as_object(read_json(run / "forecast.json"), "forecast.json")
    expected = [station.key for station in st_helens.stations]
    expected += [park.key for park in st_helens.parks]
    assert list(as_object(rows[RowsField.PLACES], "places")) == expected
    assert rows[RowsField.GENERATED_UTC] == forecast_json["generated_utc"]


def test_every_source_has_one_value_per_hour_in_every_column(run: Path) -> None:
    lengths: set[tuple[int, ...]] = set()
    sources_seen: set[str] = set()
    for place in rows_places(run).values():
        sources = as_object(as_object(place, "place")[RowsField.SOURCES], "sources")
        for source, block in sources.items():
            columns = as_object(block, source)
            hours = len(as_list(columns[RowsField.HOURS], "hours"))
            lengths.add(tuple(len(as_list(columns[name], name)) - hours for name in ROW_COLUMNS))
            sources_seen.add(source)
    assert lengths == {(0,) * len(ROW_COLUMNS)}
    assert sources_seen == set(Source)


@pytest.mark.parametrize("source", [Source.GFS, Source.IFS, Source.AIFS, Source.NWS])
def test_a_days_precipitation_is_the_sum_of_its_rows(run: Path, source: Source) -> None:
    forecast_json = as_object(read_json(run / "forecast.json"), "forecast.json")
    stations = as_object(forecast_json["stations"], "stations")
    days = as_list(as_object(stations[STATION], STATION)["days"], "days")
    day = as_object(days[WHOLE_DAY], "day")
    start = dt.datetime.fromisoformat(as_str(day["start"], "start"))
    end = dt.datetime.fromisoformat(as_str(day["end"], "end"))
    in_the_day = as_number(
        as_object(as_object(day["models"], "models")[source], source)["precip_in"], "precip_in"
    )

    place = as_object(rows_places(run)[STATION], STATION)
    block = as_object(as_object(place[RowsField.SOURCES], "sources")[source], source)
    first = dt.datetime.fromisoformat(as_str(block[RowsField.START_UTC], "start_utc"))
    hours = [as_number(hour, "hour") for hour in as_list(block[RowsField.HOURS], "hours")]
    amounts = [as_number(mm, "mm") for mm in as_list(block[RowsField.PRECIP_MM], "precip_mm")]
    summed = sum(
        mm
        for hour, mm in zip(hours, amounts, strict=True)
        if start < first + dt.timedelta(hours=hour) <= end
    )

    assert summed / MM_PER_IN == pytest.approx(in_the_day, abs=ROUNDING_IN)


def test_the_nws_rows_carry_its_own_snowfall_as_the_days_do(run: Path) -> None:
    forecast_json = as_object(read_json(run / "forecast.json"), "forecast.json")
    stations = as_object(forecast_json["stations"], "stations")
    days = as_list(as_object(stations[STATION], STATION)["days"], "days")
    day = as_object(days[WHOLE_DAY], "day")
    start = dt.datetime.fromisoformat(as_str(day["start"], "start"))
    end = dt.datetime.fromisoformat(as_str(day["end"], "end"))
    nws_day = as_object(as_object(day["models"], "models")[Source.NWS], Source.NWS)

    place = as_object(rows_places(run)[STATION], STATION)
    block = as_object(as_object(place[RowsField.SOURCES], "sources")[Source.NWS], Source.NWS)
    first = dt.datetime.fromisoformat(as_str(block[RowsField.START_UTC], "start_utc"))
    hours = [as_number(hour, "hour") for hour in as_list(block[RowsField.HOURS], "hours")]
    snow = [as_number(mm, "mm") for mm in as_list(block[RowsField.SNOW_MM], "snow_mm")]
    summed = sum(
        mm
        for hour, mm in zip(hours, snow, strict=True)
        if start < first + dt.timedelta(hours=hour) <= end
    )

    assert summed / MM_PER_IN == pytest.approx(as_number(nws_day["snow_in"], "snow_in"), abs=0.2)
