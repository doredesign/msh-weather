"""A candidate set read from GRIB files, against a bucket faked from real small messages.

The messages are the ones test_candidate_grib.py reads. The indexes are
written here, in the two real formats, to point at them.
"""

import dataclasses
import datetime as dt
import json
import logging
import math
from pathlib import Path

import pytest

from pipeline.candidate_grib import GribError, PlaceValues
from pipeline.candidate_models import file_url, latest_run, read_model_set, written
from pipeline.candidate_places import Place
from pipeline.candidate_settings import GRIB_SOURCES, RETRY_WAITS_S, GribSource, GribUnits
from pipeline.candidate_web import Downloads, Web
from pipeline.source_log_settings import CandidateField, CandidateSet
from pipeline.web import MissingError, SourceError

FIXTURES = Path(__file__).parent / "fixtures" / "candidates"
NOW = dt.datetime(2026, 12, 20, 17, 10, 44, tzinfo=dt.UTC)
RUN_12Z = dt.datetime(2026, 12, 20, 12, tzinfo=dt.UTC)
PLACES = [
    Place("jl", 46.14778, -122.15413, "PQR/136,128"),
    Place("pc", 46.10242, -121.95555, "PQR/141,126"),
]
SOURCES = {source.candidate_set: source for source in GRIB_SOURCES}
# Three hours of the RRFS and two of the IFS, so a test's bucket stays small.
RRFS = dataclasses.replace(SOURCES[CandidateSet.RRFS], hours=(0, 3, 6))
IFS = dataclasses.replace(SOURCES[CandidateSet.IFS], hours=(0, 3))

GROUND, TEMPERATURE = "hrrr-box-orog.grib2.bin", "hrrr-box-2t.grib2.bin"
PRECIPITATION, HEIGHT = "hrrr-box-tp.grib2.bin", "hrrr-box-gh700.grib2.bin"
type IdxLine = tuple[str, str, str, str]  # variable, level, step, the message's file


def message(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


class Bucket:
    """Files by URL. A URL it does not hold answers 404; each fetch is noted."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.asked: list[tuple[str, int | None, int | None]] = []
        self.waits: list[float] = []

    def whole(self, url: str) -> bytes:
        self.asked.append((url, None, None))
        return self._file(url)

    def part(self, url: str, offset: int, length: int | None) -> bytes:
        self.asked.append((url, offset, length))
        return self._file(url)[offset : None if length is None else offset + length]

    def downloads(self) -> Downloads:
        return Downloads(Web(whole=self.whole, part=self.part, sleep=self.waits.append))

    def add_noaa_hour(self, source: GribSource, step: int, lines: list[IdxLine]) -> None:
        url = file_url(source, RUN_12Z, step)
        data, index = b"", ""
        for number, (variable, level, text, name) in enumerate(lines, start=1):
            index += f"{number}:{len(data)}:d=2026122012:{variable}:{level}:{text}:\n"
            data += message(name)
        self.files[url] = data
        self.files[url + ".idx"] = index.encode()

    def add_ecmwf_hour(self, source: GribSource, step: int, params: dict[str, str]) -> None:
        url = file_url(source, RUN_12Z, step)
        data, index = b"", ""
        for param, name in params.items():
            line = {"param": param, "levtype": "sfc", "_offset": len(data), "_length": 0}
            line["_length"] = len(message(name))
            index += json.dumps(line) + "\n"
            data += message(name)
        self.files[url + ".grib2"] = data
        self.files[url + ".index"] = index.encode()

    def _file(self, url: str) -> bytes:
        if url not in self.files:
            raise MissingError(f"Fetching {url}: HTTP Error 404: Not Found")
        return self.files[url]


def rrfs_bucket() -> Bucket:
    bucket = Bucket()
    for step in RRFS.hours:
        text = f"{step} hour fcst" if step else "anl"
        lines = [
            ("HGT", "surface", text, GROUND),
            ("TMP", "2 m above ground", text, TEMPERATURE),
            ("DPT", "2 m above ground", text, TEMPERATURE),
            ("HGT", "0C isotherm", text, HEIGHT),
        ]
        if step:
            # The last hour's amount (a stand-in message), then the run's total.
            lines.append(("APCP", "surface", f"{step - 1}-{step} hour acc fcst", GROUND))
            lines.append(("APCP", "surface", f"0-{step} hour acc fcst", PRECIPITATION))
        bucket.add_noaa_hour(RRFS, step, lines)
    return bucket


def test_each_real_sources_file_is_where_it_was_found_on_2026_12_20() -> None:
    assert [file_url(source, RUN_12Z, 3) for source in GRIB_SOURCES] == [
        "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.20261220/12/atmos/gfs.t12z.pgrb2.0p25.f003",
        "https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.20261220/conus/hrrr.t12z.wrfsfcf03.grib2",
        "https://data.ecmwf.int/forecasts/20261220/12z/ifs/0p25/oper/20261220120000-3h-oper-fc",
        "https://data.ecmwf.int/forecasts/20261220/12z/aifs-single/0p25/oper/20261220120000-3h-oper-fc",
        "https://data.ecmwf.int/forecasts/20261220/12z/ifs/0p1/oper/20261220120000-3h-oper-fc-sfc",
        "https://noaa-rrfs-ops-pds.s3.amazonaws.com/rrfs.20261220/12/rrfs.t12z.2dfld.3km.f003.conus.grib2",
    ]


def test_the_sources_run_the_hours_the_plan_names() -> None:
    hours = {name: (source.hours[1], source.hours[-1]) for name, source in SOURCES.items()}
    assert hours == {
        CandidateSet.GFS: (3, 144),
        CandidateSet.HRRR: (3, 48),
        CandidateSet.IFS: (3, 144),
        CandidateSet.AIFS: (6, 144),
        CandidateSet.IFS_01: (3, 144),
        CandidateSet.RRFS: (3, 84),
    }


def test_the_latest_run_is_the_newest_whose_last_hour_is_there() -> None:
    bucket = Bucket()
    six_z = dt.datetime(2026, 12, 20, 6, tzinfo=dt.UTC)
    bucket.files[file_url(RRFS, six_z, 6) + ".idx"] = b"1:0:d=2026122006:TMP:surface:6 hour fcst:\n"
    assert latest_run(RRFS, NOW, bucket.downloads()) == six_z
    assert [url for url, _offset, _length in bucket.asked] == [
        "https://noaa-rrfs-ops-pds.s3.amazonaws.com/rrfs.20261220/12/rrfs.t12z.2dfld.3km.f006.conus.grib2.idx",
        "https://noaa-rrfs-ops-pds.s3.amazonaws.com/rrfs.20261220/06/rrfs.t06z.2dfld.3km.f006.conus.grib2.idx",
    ]
    assert bucket.waits == []


def test_no_run_in_the_last_day_and_a_half_fails_naming_the_oldest_tried() -> None:
    bucket = Bucket()
    with pytest.raises(SourceError) as refused:
        _ = latest_run(IFS, NOW, bucket.downloads())
    assert str(refused.value) == (
        "Finding the latest ifs run: none is complete to hour 3 in the last 36 hours; the oldest "
        "tried was https://data.ecmwf.int/forecasts/20261219/00z/ifs/0p25/oper/20261219000000-3h-oper-fc.index"
    )
    assert len(bucket.asked) == 7


def test_a_server_that_fails_is_not_taken_for_a_run_that_is_missing() -> None:
    def busy(url: str) -> bytes:
        raise SourceError(f"Fetching {url}: HTTP Error 503: Slow Down")

    waits: list[float] = []
    downloads = Downloads(Web(whole=busy, part=Bucket().part, sleep=waits.append))
    with pytest.raises(SourceError, match=r"rrfs\.t12z.*Slow Down"):
        _ = latest_run(RRFS, NOW, downloads)
    assert waits == list(RETRY_WAITS_S)


def test_a_set_is_each_places_numbers_hour_by_hour_on_the_sources_own_ground() -> None:
    rrfs = read_model_set(RRFS, PLACES, NOW, rrfs_bucket().downloads())
    assert rrfs == {
        "run_utc": "2026-12-20T12:00:00+00:00",
        "start_utc": "2026-12-20T12:00:00+00:00",
        "places": {
            "jl": {
                "surface_elev_m": 1066.6,
                "hours": [0, 3, 6],
                "t2_c": [1.94, 1.94, 1.94],
                "td2_c": [1.94, 1.94, 1.94],
                "precip_total_mm": [None, 0.02, 0.02],
                "frz_m": [3056.0, 3056.0, 3056.0],
            },
            "pc": {
                "surface_elev_m": 653.5,
                "hours": [0, 3, 6],
                "t2_c": [4.42, 4.42, 4.42],
                "td2_c": [4.42, 4.42, 4.42],
                "precip_total_mm": [None, 0.01, 0.01],
                "frz_m": [3054.7, 3054.7, 3054.7],
            },
        },
    }


def test_only_the_fields_wanted_are_fetched_and_the_ground_only_once() -> None:
    bucket = rrfs_bucket()
    _ = read_model_set(RRFS, PLACES, NOW, bucket.downloads())
    ranges = sorted(
        (url.rsplit(".f", 1)[1], offset, length)
        for url, offset, length in bucket.asked
        if offset is not None
    )
    two_t, height, ground = len(message(TEMPERATURE)), len(message(HEIGHT)), len(message(GROUND))
    after_air = ground + 2 * two_t + height
    assert ranges == [
        ("000.conus.grib2", 0, ground),
        ("000.conus.grib2", ground, two_t),
        ("000.conus.grib2", ground + two_t, two_t),
        ("000.conus.grib2", ground + 2 * two_t, None),
        ("003.conus.grib2", ground, two_t),
        ("003.conus.grib2", ground + two_t, two_t),
        ("003.conus.grib2", ground + 2 * two_t, height),
        ("003.conus.grib2", after_air + ground, None),
        ("006.conus.grib2", ground, two_t),
        ("006.conus.grib2", ground + two_t, two_t),
        ("006.conus.grib2", ground + 2 * two_t, height),
        ("006.conus.grib2", after_air + ground, None),
    ]


def test_progress_is_logged_hour_by_hour(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        _ = read_model_set(RRFS, PLACES, NOW, rrfs_bucket().downloads())
    assert "rrfs: run 2026-12-20T12:00:00+00:00, 3 hours" in caplog.text
    assert "rrfs: 2 of 3 hours read, " in caplog.text
    assert "f000.conus.grib2.idx lists no APCP at surface; written as null" in caplog.text


def test_an_ecmwf_set_reads_its_own_index_and_file_names() -> None:
    bucket = Bucket()
    air = {"2t": "gfs-box-t850.grib2.bin", "2d": "gfs-box-t850.grib2.bin"}
    bucket.add_ecmwf_hour(IFS, 0, {"z": "gfs-box-orog.grib2.bin", **air})
    bucket.add_ecmwf_hour(IFS, 3, air)
    ifs = read_model_set(IFS, PLACES[:1], NOW, bucket.downloads())
    assert ifs["places"] == {
        "jl": {
            "surface_elev_m": 872.9,
            "hours": [0, 3],
            "t2_c": [-1.33, -1.33],
            "td2_c": [-1.33, -1.33],
        }
    }


def test_a_source_with_no_ground_in_its_first_file_has_a_null_height() -> None:
    bucket = Bucket()
    air = {"2t": "gfs-box-t850.grib2.bin", "2d": "gfs-box-t850.grib2.bin"}
    for step in IFS.hours:
        bucket.add_ecmwf_hour(IFS, step, air)
    ifs = read_model_set(IFS, PLACES[:1], NOW, bucket.downloads())
    assert ifs["places"] == {
        "jl": {
            "surface_elev_m": None,
            "hours": [0, 3],
            "t2_c": [-1.33, -1.33],
            "td2_c": [-1.33, -1.33],
        }
    }


def test_an_hour_that_is_missing_fails_the_set_naming_its_url() -> None:
    bucket = rrfs_bucket()
    del bucket.files[file_url(RRFS, RUN_12Z, 3) + ".idx"]
    with pytest.raises(MissingError, match=r"Fetching https://noaa-rrfs-ops-pds.*f003.*\.idx"):
        _ = read_model_set(RRFS, PLACES, NOW, bucket.downloads())


def test_bytes_that_are_not_a_message_fail_the_set_naming_the_file() -> None:
    bucket = rrfs_bucket()
    url = file_url(RRFS, RUN_12Z, 3)
    bucket.files[url] = bytes(len(bucket.files[url]))
    with pytest.raises(GribError, match=r"Decoding https://noaa-rrfs-ops-pds.*f003\.conus\.grib2"):
        _ = read_model_set(RRFS, PLACES, NOW, bucket.downloads())


def test_a_field_in_units_with_no_rule_fails_the_set() -> None:
    bucket = Bucket()
    bucket.add_ecmwf_hour(IFS, 0, {"z": "gfs-box-t850.grib2.bin"})
    bucket.add_ecmwf_hour(IFS, 3, {"2t": "gfs-box-t850.grib2.bin"})
    with pytest.raises(SourceError, match=r"0h-oper-fc\.grib2.*surface_elev_m came in 'K'"):
        _ = read_model_set(IFS, PLACES, NOW, bucket.downloads())


@pytest.mark.parametrize(
    ("name", "units", "value", "expected"),
    [
        (CandidateField.T2_C, GribUnits.KELVIN, 273.15, 0.0),
        (CandidateField.TD2_C, GribUnits.KELVIN, 269.147446, -4.0),
        (CandidateField.SURFACE_ELEV_M, GribUnits.METERS, 1207.0759, 1207.1),
        (CandidateField.SURFACE_ELEV_M, GribUnits.GEOPOTENTIAL, 7000.5408, 713.9),
        (CandidateField.PRECIP_TOTAL_MM, GribUnits.METERS, 0.1416015625, 141.6),
        (CandidateField.PRECIP_TOTAL_MM, GribUnits.KG_PER_M2, 131.875, 131.88),
        (CandidateField.FRZ_M, GribUnits.GEOPOTENTIAL_METERS, 936.04, 936.0),
    ],
)
def test_each_field_is_written_in_its_stated_units(
    name: CandidateField, units: GribUnits, value: float, expected: float
) -> None:
    assert written(name, PlaceValues(units, (value,)), "a message") == (expected,)


def test_a_value_the_field_lacks_is_written_as_null() -> None:
    read = PlaceValues(GribUnits.KELVIN, (math.nan, 280.0, math.inf))
    assert written(CandidateField.T2_C, read, "a message") == (None, 6.85, None)
