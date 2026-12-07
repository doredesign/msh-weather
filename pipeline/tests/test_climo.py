"""The climo step, moved from the old page's tools/climo_stations.py (plan 08)."""

import datetime as dt
import io
import json
import types
import urllib.parse
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, cast, override

import pytest

from pipeline import climo
from pipeline.climo import (
    last_finished_season_start,
    season_series,
    station_seasons,
    stations_climo,
    write_climo,
)
from pipeline.mountain_read import config_path, read_mountain
from pipeline.web import SourceError

if TYPE_CHECKING:
    from collections.abc import Callable

OLD_SCRIPT = (
    Path(__file__).parents[2]
    / "reference"
    / "artifact-2026-12-02"
    / "tools"
    / "climo_stations.py.txt"
)
ST_HELENS = read_mountain(config_path("mt-st-helens"))
TODAY = dt.date(2026, 12, 4)


def daily(start: dt.date, end: dt.date, depth: object) -> list[dict[str, object]]:
    """AWDB's daily values from start to end, each the given depth (or a function of the day)."""
    days = (end - start).days
    values: list[dict[str, object]] = []
    for offset in range(days + 1):
        day = start + dt.timedelta(days=offset)
        value = depth(day) if callable(depth) else depth
        values.append({"date": day.isoformat(), "value": value})
    return values


def made_up_depth(day: dt.date) -> float | None:
    """Snow that builds through each winter, with a glitch, a gap and a short 2012-13."""
    if (day.year == 2013 and day.month <= 4) or day == dt.date(2012, 11, 4):
        return None  # 2012-13 has too few readings, and a reading is missing
    if day == dt.date(2010, 1, 3):
        return 999.0  # a sensor glitch
    return float((day.toordinal() * 7) % 90)


def awdb_answer(triplets: list[str]) -> bytes:
    values = daily(dt.date(2008, 10, 1), dt.date(2026, 7, 1), made_up_depth)
    return json.dumps(
        [{"stationTriplet": triplet, "data": [{"values": values}]} for triplet in triplets]
    ).encode()


def fake_fetch(asked: list[str]) -> climo.Fetch:
    def fetch(url: str) -> bytes:
        asked.append(url)
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        return awdb_answer(query["stationTriplets"][0].split(","))

    return fetch


def test_the_season_in_progress_is_never_included() -> None:
    assert last_finished_season_start(dt.date(2026, 9, 30)) == 2025
    assert last_finished_season_start(dt.date(2026, 10, 1)) == 2026


def test_a_season_is_every_third_day_from_nov_1_without_glitches() -> None:
    depths = {"2009-11-01": 2.0, "2009-11-02": 5.0, "2009-11-04": 4.0, "2010-01-03": 400.0}
    assert season_series(depths, 2009) == [(0, 2.0), (3, 4.0)]


def test_a_season_with_too_few_readings_is_left_out() -> None:
    depths = {
        (dt.date(2009, 11, 1) + dt.timedelta(days=day)).isoformat(): 1.0 for day in range(0, 117, 3)
    }
    assert len(season_series(depths, 2009)) == 39
    assert station_seasons(depths, 2011) == {}


def test_each_station_is_asked_for_on_its_own() -> None:
    asked: list[str] = []
    stations = stations_climo(ST_HELENS, fake_fetch(asked), TODAY)
    assert list(stations) == ["jl", "pc", "sw", "sm", "sl", "sc"]
    assert len(asked) == len(ST_HELENS.stations)
    assert "stationTriplets=553:WA:SNTL&elements=SNWD&duration=DAILY" in asked[0]
    assert asked[0].endswith("beginDate=2008-10-01&endDate=2026-07-01")


def test_the_rest_of_the_file_is_kept(tmp_path: Path) -> None:
    path = tmp_path / "climo.json"
    _ = path.write_text('{"parks":{"marble":{"fit_mae":8.0}},"stations":{"old":{}}}')
    write_climo(path, {"jl": {"seasons": {}}})
    assert (
        path.read_text() == '{"parks":{"marble":{"fit_mae":8.0}},"stations":{"jl":{"seasons":{}}}}'
    )


def test_a_new_mountain_starts_with_the_stations_alone(tmp_path: Path) -> None:
    path = tmp_path / "climo.json"
    write_climo(path, {"jl": {"seasons": {}}})
    assert json.loads(path.read_text()) == {"stations": {"jl": {"seasons": {}}}}


def run_old_script(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The old page's tool as it was, run on the same AWDB answer."""

    def urlopen(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        _ = timeout
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(request.full_url).query)
        return io.BytesIO(awdb_answer(query["stationTriplets"][0].split(",")))

    class Today(dt.date):
        @classmethod
        @override
        def today(cls) -> "Today":
            return cls(TODAY.year, TODAY.month, TODAY.day)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(dt, "date", Today)
    old = types.ModuleType("climo_stations")
    exec(compile(OLD_SCRIPT.read_text(), str(OLD_SCRIPT), "exec"), old.__dict__)  # noqa: S102 (the repo's own reference script)
    old_main = cast("Callable[[str], None]", old.__dict__["main"])

    def silent(*_: object) -> None:
        return None

    with monkeypatch.context() as quiet:
        quiet.setattr("builtins.print", silent)
        old_main(str(path))


# The old tool never closes its files; that is its habit, not a difference in what it writes.
@pytest.mark.filterwarnings(
    "ignore::ResourceWarning", "ignore::pytest.PytestUnraisableExceptionWarning"
)
def test_it_writes_the_same_bytes_as_the_old_tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    start = '{"parks":{"marble":{"fit_mae":8.0,"seasons":{"2008-09":[[3,0.0]]}}}}'
    old_path, new_path = tmp_path / "old.json", tmp_path / "new.json"
    _ = old_path.write_text(start)
    _ = new_path.write_text(start)
    write_climo(new_path, stations_climo(ST_HELENS, fake_fetch([]), TODAY))
    run_old_script(old_path, monkeypatch)
    assert new_path.read_bytes() == old_path.read_bytes()
    seasons = cast(
        "dict[str, object]", json.loads(new_path.read_text())["stations"]["jl"]["seasons"]
    )
    assert "2012-13" not in seasons
    assert list(seasons)[-1] == "2025-26"


def test_main_writes_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(climo, "fetch_bytes", fake_fetch([]))
    out = tmp_path / "r2" / "climo.json"
    assert climo.main(["--out", str(out)]) == 0
    stations = cast("dict[str, object]", json.loads(out.read_text())["stations"])
    assert list(stations) == ["jl", "pc", "sw", "sm", "sl", "sc"]


def test_main_writes_nothing_when_awdb_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def offline(url: str) -> bytes:
        raise SourceError(f"Fetching {url}: offline")

    monkeypatch.setattr(climo, "fetch_bytes", offline)
    out = tmp_path / "climo.json"
    assert climo.main(["--out", str(out)]) == 1
    assert not out.exists()
