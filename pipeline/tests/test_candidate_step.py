"""The whole step against a faked network: every source's files are one small real file.

Any index a source asks for points into the same few real messages
(test_candidate_grib.py), and every NWS grid cell is the gridpoint fixture, so
a run reads all seven sets at the real mountain's places in well under a second.
"""

import datetime as dt
import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest

from pipeline import candidates
from pipeline.candidate_places import Place, places_of
from pipeline.candidate_web import Web
from pipeline.json_shape import read_json
from pipeline.mountain_read import config_path, read_mountain
from pipeline.web import MissingError, SourceError

if TYPE_CHECKING:
    from collections.abc import Callable

type Json = dict[str, object]

FIXTURES = Path(__file__).parent / "fixtures" / "candidates"
NOW = dt.datetime(2026, 12, 20, 17, 10, 44, 250_000, tzinfo=dt.UTC)
ALL_SETS = ["gfs", "ifs", "aifs", "hrrr", "nws", "ifs01", "rrfs"]
PLACE_KEYS = ["jl", "pc", "sw", "sm", "sl", "sc", "marble", "lonebutte"]
# One file on the HRRR's grid for the NOAA sources and one on the GFS's for
# ECMWF's, each with an index in its own format.
NOAA_MESSAGES = {
    ("HGT", "surface", "3 hour fcst"): "hrrr-box-orog.grib2.bin",
    ("TMP", "2 m above ground", "3 hour fcst"): "hrrr-box-2t.grib2.bin",
    ("DPT", "2 m above ground", "3 hour fcst"): "hrrr-box-2t.grib2.bin",
    ("APCP", "surface", "0-3 hour acc fcst"): "hrrr-box-tp.grib2.bin",
    ("HGT", "0C isotherm", "3 hour fcst"): "hrrr-box-gh700.grib2.bin",
}
ECMWF_MESSAGES = {
    "z": "gfs-box-orog.grib2.bin",
    "2t": "gfs-box-t850.grib2.bin",
    "2d": "gfs-box-t850.grib2.bin",
    "tp": "gfs-box-orog.grib2.bin",
}


def message(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def noaa_file() -> tuple[bytes, bytes]:
    data, index = b"", ""
    for number, ((variable, level, step), name) in enumerate(NOAA_MESSAGES.items(), start=1):
        index += f"{number}:{len(data)}:d=2026122012:{variable}:{level}:{step}:\n"
        data += message(name)
    return data, index.encode()


def ecmwf_file() -> tuple[bytes, bytes]:
    data, index = b"", ""
    for param, name in ECMWF_MESSAGES.items():
        line = {"param": param, "levtype": "sfc", "_offset": len(data), "_length": 0}
        line["_length"] = len(message(name))
        index += json.dumps(line) + "\n"
        data += message(name)
    return data, index.encode()


class Network:
    """Answers every URL the step asks for, by its ending; `broken` URLs fail as told."""

    def __init__(self) -> None:
        self.noaa: tuple[bytes, bytes] = noaa_file()
        self.ecmwf: tuple[bytes, bytes] = ecmwf_file()
        self.gridpoint: bytes = (FIXTURES / "nws-gridpoint.json").read_bytes()
        self.broken: list[tuple[str, Callable[[str], bytes]]] = []
        self.waits: list[float] = []

    def whole(self, url: str) -> bytes:
        for part_of_url, answer in self.broken:
            if part_of_url in url:
                return answer(url)
        if url.endswith(".idx"):
            return self.noaa[1]
        if url.endswith(".index"):
            return self.ecmwf[1]
        if url.startswith("https://api.weather.gov/gridpoints/"):
            return self.gridpoint
        return self.ecmwf[0] if url.endswith(".grib2") and "ecmwf" in url else self.noaa[0]

    def part(self, url: str, offset: int, length: int | None) -> bytes:
        return self.whole(url)[offset : None if length is None else offset + length]

    def web(self) -> Web:
        return Web(whole=self.whole, part=self.part, sleep=self.waits.append)


def missing(url: str) -> bytes:
    raise MissingError(f"Fetching {url}: HTTP Error 404: Not Found")


def busy(url: str) -> bytes:
    raise SourceError(f"Fetching {url}: HTTP Error 503: Slow Down")


def clock() -> dt.datetime:
    return NOW


def run(tmp_path: Path, network: Network, mountain: str | None = None) -> tuple[int, Path]:
    out = tmp_path / "candidates.json"
    argv = ["--out", str(out)] + ([] if mountain is None else ["--mountain", mountain])
    return candidates.main(argv, clock=clock, web=network.web()), out


def written(path: Path) -> tuple[Json, Json]:
    file = cast("Json", read_json(path))
    return cast("Json", file["sets"]), cast("Json", file["errors"])


def place(sets: Json, name: str, key: str) -> Json:
    return cast("Json", cast("Json", cast("Json", sets[name])["places"])[key])


def test_the_places_are_every_station_and_each_sno_park_at_its_point() -> None:
    places = places_of(read_mountain(config_path("mt-st-helens")))
    assert [each.key for each in places] == PLACE_KEYS
    assert places[0] == Place("jl", 46.14778, -122.15413, "PQR/136,128")
    assert places[-2:] == (
        Place("marble", 46.1298, -122.1712, "PQR/135,129"),
        Place("lonebutte", 46.0443, -121.859, "PQR/143,122"),
    )


def test_a_run_writes_all_seven_sets_at_every_place(tmp_path: Path) -> None:
    status, out = run(tmp_path, Network())
    sets, errors = written(out)
    assert status == 0
    assert errors == {}
    assert list(sets) == ALL_SETS
    assert [list(cast("Json", cast("Json", sets[name])["places"])) for name in ALL_SETS] == [
        PLACE_KEYS
    ] * 7
    assert cast("Json", read_json(out))["generated_utc"] == "2026-12-20T17:10:44+00:00"


def test_each_set_runs_its_own_hours_from_its_newest_run(tmp_path: Path) -> None:
    _status, out = run(tmp_path, Network())
    sets, _errors = written(out)
    hours = {name: cast("list[int]", place(sets, name, "jl")["hours"]) for name in ALL_SETS}
    assert {name: (each[1], each[-1], len(each)) for name, each in hours.items()} == {
        "gfs": (3, 144, 49),
        "ifs": (3, 144, 49),
        "aifs": (6, 144, 25),
        "hrrr": (3, 48, 17),
        "nws": (1, 18, 19),
        "ifs01": (3, 144, 49),
        "rrfs": (3, 84, 29),
    }
    assert {name: cast("Json", sets[name])["run_utc"] for name in ALL_SETS} == {
        name: "2026-12-20T16:40:56+00:00" if name == "nws" else "2026-12-20T12:00:00+00:00"
        for name in ALL_SETS
    }


def test_only_the_two_new_sources_carry_precipitation_and_only_the_rrfs_a_freezing_height(
    tmp_path: Path,
) -> None:
    _status, out = run(tmp_path, Network())
    sets, _errors = written(out)
    humidity = ["surface_elev_m", "hours", "t2_c", "td2_c"]
    assert {name: list(place(sets, name, "marble")) for name in ALL_SETS} == {
        "gfs": humidity,
        "ifs": humidity,
        "aifs": humidity,
        "hrrr": humidity,
        "nws": humidity,
        "ifs01": [*humidity, "precip_total_mm"],
        "rrfs": [*humidity, "precip_total_mm", "frz_m"],
    }
    assert place(sets, "hrrr", "jl")["surface_elev_m"] == 1066.6
    assert place(sets, "gfs", "jl")["t2_c"] == [1.94] * 49
    assert place(sets, "ifs", "jl")["surface_elev_m"] == 872.9


def test_a_set_that_fails_is_named_with_its_url_and_the_others_are_written(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    network = Network()
    network.broken = [("noaa-rrfs-ops-pds", missing), ("aifs-single", busy)]
    with caplog.at_level(logging.INFO):
        status, out = run(tmp_path, network)
    sets, errors = written(out)
    assert status == 0
    assert list(sets) == ["gfs", "ifs", "hrrr", "nws", "ifs01"]
    assert list(errors) == ["aifs", "rrfs"]
    assert errors["rrfs"] == (
        "Reading the rrfs set: Finding the latest rrfs run: none is complete to hour 84 in the "
        "last 36 hours; the oldest tried was https://noaa-rrfs-ops-pds.s3.amazonaws.com/"
        "rrfs.20261219/00/rrfs.t00z.2dfld.3km.f084.conus.grib2.idx"
    )
    assert errors["aifs"] == (
        "Reading the aifs set: Fetching https://data.ecmwf.int/forecasts/20261220/12z/"
        "aifs-single/0p25/oper/20261220120000-144h-oper-fc.index: HTTP Error 503: Slow Down"
    )
    assert "Reading the rrfs set: Finding the latest rrfs run" in caplog.text
    assert "; the other sets go on" in caplog.text
    assert "5 of 7 sets (gfs, ifs, hrrr, nws, ifs01); failed: aifs, rrfs" in caplog.text


def test_bytes_that_are_not_a_message_and_text_that_is_not_json_each_fail_only_their_set(
    tmp_path: Path,
) -> None:
    network = Network()
    network.broken = [
        (
            "hrrr.t12z.wrfsfcf06.grib2",
            lambda url: network.noaa[1] if url.endswith(".idx") else bytes(5000),
        ),
        ("api.weather.gov", lambda _url: b"<html>Service unavailable</html>"),
    ]
    status, out = run(tmp_path, network)
    sets, errors = written(out)
    assert status == 0
    assert list(sets) == ["gfs", "ifs", "aifs", "ifs01", "rrfs"]
    hour_6 = "https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.20261220/conus/hrrr.t12z.wrfsfcf06"
    assert cast("str", errors["hrrr"]).startswith(
        f"Reading the hrrr set: Decoding {hour_6}.grib2 (bytes from "
    )
    assert cast("str", errors["nws"]).startswith(
        "Reading the nws set: https://api.weather.gov/gridpoints/PQR/136,128: not valid JSON"
    )


def test_a_run_with_no_set_at_all_writes_the_errors_and_exits_1(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    network = Network()
    network.broken = [("https://", missing)]
    with caplog.at_level(logging.INFO):
        status, out = run(tmp_path, network)
    sets, errors = written(out)
    assert status == 1
    assert sets == {}
    assert list(errors) == ALL_SETS
    assert "0 of 7 sets (none); failed: gfs, ifs, aifs, hrrr, nws, ifs01, rrfs" in caplog.text


def test_a_mountain_with_no_config_exits_1_and_writes_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    status, out = run(tmp_path, Network(), mountain="mt-nowhere")
    assert status == 1
    assert not out.exists()
    assert "Reading the config of mountain mt-nowhere" in caplog.text


def test_the_clock_is_the_real_time_when_none_is_passed(tmp_path: Path) -> None:
    network = Network()
    network.broken = [("noaa-", missing), ("ecmwf", missing)]
    out = tmp_path / "candidates.json"
    assert candidates.main(["--out", str(out)], web=network.web()) == 0
    generated = dt.datetime.fromisoformat(str(cast("Json", read_json(out))["generated_utc"]))
    assert generated.tzinfo is not None
    assert abs(dt.datetime.now(dt.UTC) - generated) < dt.timedelta(minutes=5)
