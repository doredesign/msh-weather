"""update.py when NRCS cannot be read: no estimate, never one from another source (ADR-0033)."""

import base64
import gzip
import json
import sys
import time
import urllib.error
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import TypedDict, cast
from urllib.parse import urlsplit

import pytest

from pipeline import update
from pipeline.settings import PARK_LONE_BUTTE, PARK_MARBLE

# The recorded refresh test_golden.py replays, of 2026-12-05.
GOLDEN = Path(__file__).parent / "fixtures" / "golden"
UPDATE_NOW = datetime(2026, 12, 5, 0, 20, 41, tzinfo=UTC)
HOURLY = "duration=HOURLY"
DAILY = "duration=DAILY"

type Json = dict[str, object]


class Block(TypedDict):
    stationElement: dict[str, str]
    values: list[dict[str, object]]


class Station(TypedDict):
    stationTriplet: str
    data: list[Block]


NRCS_HOST = "wcc.sc.egov.usda.gov"
NOHRSC_HOST = "www.nohrsc.noaa.gov"
# What NOHRSC's copy held on 2026-12-21, when NRCS had Spencer Meadow at 27 in.
NOHRSC_FILE = """! THESE DATA ARE UNOFFICIAL AND PROVISIONAL
SPMW1|SPENCER MEADOW|46.17970|-121.92650|3422 feet|snowdepth|2026-12-21 18|172.000|in|98648|
SPLW1|SURPRISE LAKES|46.09500|-121.76350|4298 feet|snowdepth|2026-12-21 08|59.000|in|98648|
MRBW1|JUNE LAKE|46.14800|-122.15480|3494 feet|snowdepth|2026-12-21 18|43.000|in|98648|
PPCW1|PEPPER CREEK|46.10240|-121.95580|2156 feet|snowdepth|2026-12-21 18|17.000|in|98648|
"""
type NrcsAnswer = Callable[[str, str], str]


def recorded_answers() -> dict[str, str]:
    """What the recorded refresh was sent, by URL; NRCS's two answers by their duration."""
    with gzip.open(GOLDEN / "update-responses.json.gz", "rt", encoding="utf-8") as file:
        bodies = cast("dict[str, str]", json.load(file))
    return {
        (HOURLY if HOURLY in url else DAILY) if NRCS_HOST in url else url: base64.b64decode(
            body
        ).decode()
        for url, body in bodies.items()
    }


def no_wait(_seconds: float) -> None:
    pass


def run_update_with_nrcs(
    folder: Path, monkeypatch: pytest.MonkeyPatch, nrcs_answer: NrcsAnswer
) -> int:
    """update.py on the recorded run, but for what NRCS answers: nrcs_answer(url, recorded)."""
    recorded = recorded_answers()

    def get(url: str, **_options: float) -> str:
        host = urlsplit(url).netloc
        if host == NOHRSC_HOST:
            return NOHRSC_FILE
        if host == NRCS_HOST:
            return nrcs_answer(url, recorded[HOURLY if HOURLY in url else DAILY])
        return recorded[url]

    monkeypatch.setattr(update, "get", get)
    monkeypatch.setattr(time, "sleep", no_wait)
    out = folder / "data.json"
    monkeypatch.setattr(sys, "argv", ["msh-update", "--out", str(out)])
    return update.main(lambda: UPDATE_NOW)


def depths_shown(path: Path) -> dict[str, object]:
    data = cast("dict[str, dict[str, Json]]", json.loads(path.read_bytes()))
    return {key: park["now"] for key, park in data["parks"].items()}


def nrcs_down(_url: str, _recorded: str) -> str:
    raise urllib.error.URLError(TimeoutError("timed out"))


def nrcs_down_for_the_hourly_readings(url: str, recorded: str) -> str:
    return nrcs_down(url, recorded) if HOURLY in url else recorded


def nrcs_with_no_readings(_url: str, _recorded: str) -> str:
    return "[]"


# The bug these hold: on 2026-12-21 NRCS timed out, the estimate was worked out
# from NOHRSC's copy of the readings instead, and the page showed 84.7 in at
# Lone Butte, where NRCS's own readings give 29.3 (R-0009, ADR-0033). An outage
# makes no estimate, so the last good one stays on the page.
@pytest.mark.parametrize(
    "nrcs_answer", [nrcs_down, nrcs_down_for_the_hourly_readings, nrcs_with_no_readings]
)
def test_an_nrcs_outage_makes_no_estimate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, nrcs_answer: NrcsAnswer
) -> None:
    older = tmp_path / "data.json"
    _ = older.write_text("{}", encoding="utf-8")
    code = run_update_with_nrcs(tmp_path, monkeypatch, nrcs_answer)
    shown = depths_shown(older) if older.exists() else "no new estimate"
    assert shown == "no new estimate"
    assert code == 1


def test_a_station_nrcs_has_no_reading_for_is_not_filled_from_elsewhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def without_surprise_lakes(_url: str, recorded: str) -> str:
        answer = cast("list[Json]", json.loads(recorded))
        return json.dumps([s for s in answer if s["stationTriplet"] != "804:WA:SNTL"])

    code = run_update_with_nrcs(tmp_path, monkeypatch, without_surprise_lakes)
    data = cast("dict[str, dict[str, Json]]", json.loads((tmp_path / "data.json").read_bytes()))
    assert data["stations"]["sl"]["latest"] is None
    assert data["parks"][PARK_LONE_BUTTE]["method"] == "Spencer Meadow only"
    assert code == 0


def test_nrcs_failing_once_is_asked_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    failures = iter([urllib.error.URLError("503")])

    def fails_first(_url: str, recorded: str) -> str:
        for failure in failures:
            raise failure
        return recorded

    assert run_update_with_nrcs(tmp_path, monkeypatch, fails_first) == 0
    assert (tmp_path / "data.json").exists()


BROKEN_DEPTH = 90


def with_newest_depth_at_surprise_lakes(depth: int | None, url: str, recorded: str) -> str:
    answer = cast("list[Station]", json.loads(recorded))
    if HOURLY in url:
        station = next(s for s in answer if s["stationTriplet"] == "804:WA:SNTL")
        depths = next(e for e in station["data"] if e["stationElement"]["elementCode"] == "SNWD")
        depths["values"][-1]["value"] = depth
    return json.dumps(answer)


# Plan 16 (R-0009): a wrong 7 in at Surprise Lakes fed Lone Butte's estimate on
# 2026-12-20. A depth the snow could not have reached is not used; the
# station's last good one is, and the run's log says so.
def test_a_depth_the_snow_could_not_reach_is_left_out_of_the_estimate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    never_sent = partial(with_newest_depth_at_surprise_lakes, None)
    broken = partial(with_newest_depth_at_surprise_lakes, BROKEN_DEPTH)
    assert run_update_with_nrcs(tmp_path, monkeypatch, never_sent) == 0
    expected = depths_shown(tmp_path / "data.json")
    code = run_update_with_nrcs(tmp_path, monkeypatch, broken)
    assert depths_shown(tmp_path / "data.json") == expected
    assert code == 0
    assert "Left out the depth at Surprise Lakes, 90 in at 2026-12-0" in capsys.readouterr().out


# The note behind the give or take chip names a newest depth that was left
# out, at the sno-parks whose formulas use that station and nowhere else.
def test_the_estimates_basis_names_the_depth_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = partial(with_newest_depth_at_surprise_lakes, BROKEN_DEPTH)
    assert run_update_with_nrcs(tmp_path, monkeypatch, broken) == 0
    data = cast("dict[str, dict[str, Json]]", json.loads((tmp_path / "data.json").read_bytes()))
    lone_butte = cast("Json", data["parks"][PARK_LONE_BUTTE]["basis"])
    marble = cast("Json", data["parks"][PARK_MARBLE]["basis"])
    left_out = cast("list[Json]", lone_butte["left_out"])
    assert [(s["key"], s["name"], s["depth_in"]) for s in left_out] == [
        ("sl", "Surprise Lakes", BROKEN_DEPTH)
    ]
    assert "left_out" not in marble
