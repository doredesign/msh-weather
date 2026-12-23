"""Reading the forecast's GFS and HRRR fields from AWS, on a real run's small cutouts."""

import base64
import datetime as dt
import gzip
import json
import math
import re
from pathlib import Path
from typing import cast

import pytest

from pipeline import forecast
from pipeline.candidate_grib import GribPlaces, NamedField, PlaceValues
from pipeline.candidate_index import ByteRange
from pipeline.candidate_models import latest_run
from pipeline.candidate_web import Downloads, Web
from pipeline.mountain_read import config_path, read_mountain
from pipeline.noaa_fields import GFS_SOURCE, HRRR_SOURCE, ModelRun, neighbors, read_hours
from pipeline.web import MissingError, SourceError

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
NOW = dt.datetime(2026, 12, 5, 0, 20, 36, tzinfo=dt.UTC)
RUN = dt.datetime(2026, 12, 4, 18, tzinfo=dt.UTC)
GFS, HRRR = ModelRun(GFS_SOURCE, RUN), ModelRun(HRRR_SOURCE, RUN)
JUNE_LAKE = (46.14778, -122.15413)
GFS_3H, HRRR_3H = "gfs.t18z.pgrb2.0p25.f003", "hrrr.t18z.wrfsfcf03.grib2"
GFS_START = "gfs.t18z.pgrb2.0p25.f000"


RUN_DAY = "20261204"
RUN_HOUR = "18"
IN_THE_BOX = (46.2, -122.19)
FOLDERS = {
    "gfs": f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{RUN_DAY}/{RUN_HOUR}/atmos/",
    "hrrr": f"https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{RUN_DAY}/conus/",
}
LAST_FILES = {
    "gfs": f"gfs.t{RUN_HOUR}z.pgrb2.0p25.f144",
    "hrrr": f"hrrr.t{RUN_HOUR}z.wrfsfcf48.grib2",
}
VARIABLES = {
    "gh": "HGT",
    "orog": "HGT",
    "t": "TMP",
    "2t": "TMP",
    "u": "UGRD",
    "10u": "UGRD",
    "v": "VGRD",
    "10v": "VGRD",
    "tp": "APCP",
}
LEVELS = {
    "isobaricInhPa": "{level} mb",
    "heightAboveGround": "{level} m above ground",
    "surface": "surface",
}


def messages(body: bytes) -> list[bytes]:
    found: list[bytes] = []
    while body:
        length = int.from_bytes(body[8:16], "big")
        found.append(body[:length])
        body = body[length:]
    return found


def index_columns(field: NamedField) -> str:
    level = LEVELS[field.level_type].format(level=field.level)
    kind = "acc fcst" if field.name == "tp" else "fcst"
    return f"{VARIABLES[field.name]}:{level}:{field.steps} hour {kind}"


class NoaaBucket:
    """Files by URL. A URL it does not hold answers 404; each range asked for is noted."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {
            FOLDERS[model] + name + ".idx": b"1:0:d=x:TMP:surface:x:\n"
            for model, name in LAST_FILES.items()
        }
        self.parts: list[tuple[str, int, int | None]] = []

    def add_cutout(self, name: str, body: bytes) -> str:
        """Hold a cutout as the file `name`; returns its URL."""
        grib = GribPlaces([IN_THE_BOX])
        index, offset = "", 0
        for number, message in enumerate(messages(body), start=1):
            columns = index_columns(grib.read_named(message, name))
            index += f"{number}:{offset}:d={RUN_DAY}{RUN_HOUR}:{columns}:\n"
            offset += len(message)
        url = FOLDERS[name.split(".", maxsplit=1)[0]] + name
        self.files[url] = body
        self.files[url + ".idx"] = index.encode()
        return url

    def edit_index(self, url: str, pattern: str, replacement: str) -> None:
        text = self.files[url + ".idx"].decode()
        edited = re.sub(pattern, replacement, text)
        if edited == text:
            raise ValueError(f"{pattern!r} is not in the index of {url}")
        self.files[url + ".idx"] = edited.encode()

    def downloads(self) -> Downloads:
        return Downloads(Web(whole=self._file, part=self._part, sleep=lambda _seconds: None))

    def _part(self, url: str, offset: int, length: int | None) -> bytes:
        self.parts.append((url, offset, length))
        return self._file(url)[offset : None if length is None else offset + length]

    def _file(self, url: str) -> bytes:
        if url not in self.files:
            raise MissingError(f"Fetching {url}: HTTP Error 404: Not Found")
        return self.files[url]


def read_gz(name: str) -> dict[str, object]:
    with gzip.open(GOLDEN / name, "rt", encoding="utf-8") as file:
        return cast("dict[str, object]", json.load(file))


def cutout(name: str) -> bytes:
    bodies = cast("dict[str, str]", read_gz("forecast-responses.json.gz"))
    return next(base64.b64decode(body) for key, body in bodies.items() if f"file={name}&" in key)


def names(fields: list[NamedField]) -> list[str]:
    return sorted(f"{field.name} {field.level} {field.steps}" for field in fields)


def leaves(value: object) -> list[object]:
    """Every number, null and time in nested lists, tuples and dicts, in order.

    The recording writes a time as {"$dt": text} and a tuple as {"$t": list}.
    """
    if isinstance(value, dict):
        return [n for inner in cast("dict[str, object]", value).values() for n in leaves(inner)]
    if isinstance(value, list | tuple):
        return [n for inner in cast("list[object]", value) for n in leaves(inner)]
    return [value.isoformat() if isinstance(value, dt.datetime) else value]


def numbers(value: object) -> list[float]:
    return [leaf for leaf in leaves(value) if isinstance(leaf, int | float)]


def all_but_numbers(value: object) -> list[object]:
    return ["a number" if isinstance(leaf, int | float) else leaf for leaf in leaves(value)]


# The recorded bytes are the fields NOMADS cut out for one real run, served here
# as AWS serves whole ones (which would be 250 MB). The numbers expected are the
# ones the NOMADS route read from them before plan 17.
def test_the_forecast_reads_the_numbers_it_read_from_nomads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gfs_hours, hrrr_hours = (0, 3, 6, 9, 12), (0, 3, 6)
    monkeypatch.setattr(forecast, "GFS_HOURS", gfs_hours)
    monkeypatch.setattr(forecast, "HRRR_HOURS", hrrr_hours)
    bucket = NoaaBucket()
    for name in (
        *(f"gfs.t18z.pgrb2.0p25.f{hour:03d}" for hour in gfs_hours),
        *(f"hrrr.t18z.wrfsfcf{hour:02d}.grib2" for hour in hrrr_hours),
    ):
        _ = bucket.add_cutout(name, cutout(name))
    points = forecast.model_points(read_mountain(config_path("mt-st-helens")))
    fetched: dict[str, object] = {
        "gfs": forecast.fetch_gfs(RUN, points, bucket.downloads()),
        "hrrr": forecast.fetch_hrrr(RUN, points, bucket.downloads()),
    }
    recording = read_gz("forecast-fetched.json.gz")
    expected = {name: recording[name] for name in fetched}
    assert all_but_numbers(fetched) == all_but_numbers(expected)
    # Two ways of adding up the same four corners differ in the last bits.
    assert numbers(fetched) == pytest.approx(numbers(expected), rel=1e-11, abs=1e-9)


# At 00:20 UTC the 00Z run is not there yet.
def test_the_newest_run_complete_on_aws_is_the_one_read() -> None:
    downloads = NoaaBucket().downloads()
    assert latest_run(GFS_SOURCE, NOW, downloads) == RUN
    assert latest_run(HRRR_SOURCE, NOW, downloads) == RUN


def test_an_hours_fields_are_the_profile_the_wind_and_every_precipitation_amount() -> None:
    bucket = NoaaBucket()
    _ = bucket.add_cutout(HRRR_3H, cutout(HRRR_3H))
    (fields,) = read_hours(HRRR, (3,), [JUNE_LAKE], bucket.downloads())
    assert names(fields) == sorted(
        [
            *(f"{name} {level} 3" for level in (700, 850) for name in ("gh", "t", "u", "v")),
            *("10u 10 3", "10v 10 3", "2t 2 3", "orog 0 3", "tp 0 0-3", "tp 0 2-3"),
        ]
    )


def test_the_first_hour_needs_no_precipitation() -> None:
    bucket = NoaaBucket()
    _ = bucket.add_cutout(GFS_START, cutout(GFS_START))
    (fields,) = read_hours(GFS, (0,), [JUNE_LAKE], bucket.downloads())
    assert {field.name for field in fields} == {"gh", "t", "u", "v", "10u", "10v"}


def test_only_the_wanted_bytes_are_asked_for_neighbors_together() -> None:
    bucket = NoaaBucket()
    url = bucket.add_cutout(HRRR_3H, cutout(HRRR_3H))
    # The surface temperature is in the cutout and nothing reads it.
    (fields,) = read_hours(HRRR, (3,), [JUNE_LAKE], bucket.downloads())
    assert len(bucket.parts) < len(fields)
    asked = sum(length for _url, _offset, length in bucket.parts if length is not None)
    assert 0 < asked < len(bucket.files[url])


def test_neighbors_are_joined_and_a_gap_or_an_open_end_starts_a_new_group() -> None:
    a, b, c, last = ByteRange(0, 10), ByteRange(10, 5), ByteRange(20, 5), ByteRange(25, None)
    assert neighbors([a, b, c, last]) == [[a, b], [c, last]]
    assert neighbors([]) == []


@pytest.mark.parametrize(
    ("line", "missing"),
    [
        (r"\d+:\d+:\S+?:TMP:850 mb:.*\n", "TMP at 850 mb"),
        (r"\d+:\d+:\S+?:APCP:.*\n", "APCP at surface"),
    ],
)
def test_a_field_the_index_does_not_list_fails_the_model_naming_the_file(
    line: str, missing: str
) -> None:
    bucket = NoaaBucket()
    url = bucket.add_cutout(GFS_3H, cutout(GFS_3H))
    bucket.edit_index(url, line, "")
    with pytest.raises(SourceError, match=missing) as raised:
        _ = read_hours(GFS, (3,), [JUNE_LAKE], bucket.downloads())
    assert url in str(raised.value)


def test_a_field_with_no_value_at_a_point_fails_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    bucket = NoaaBucket()
    url = bucket.add_cutout(GFS_3H, cutout(GFS_3H))
    empty = NamedField("t", "isobaricInhPa", 850, "3", PlaceValues("K", (math.nan,)))

    def read_named(_self: GribPlaces, _message: bytes, _where: str) -> NamedField:
        return empty

    monkeypatch.setattr(GribPlaces, "read_named", read_named)
    with pytest.raises(SourceError, match="t has no value at a point") as raised:
        _ = read_hours(GFS, (3,), [JUNE_LAKE], bucket.downloads())
    assert url in str(raised.value)


def test_two_wanted_fields_in_one_message_are_refused() -> None:
    bucket = NoaaBucket()
    url = bucket.add_cutout(GFS_3H, cutout(GFS_3H))
    bucket.edit_index(url, r"\n\d+:\d+:(\S+?:VGRD:10 m)", r"\n9:0:\1")
    bucket.edit_index(url, r"\n\d+:\d+:(\S+?:UGRD:10 m)", r"\n9:0:\1")
    with pytest.raises(SourceError, match="share one message"):
        _ = read_hours(GFS, (3,), [JUNE_LAKE], bucket.downloads())


# The GFS counts precipitation in 6 hour buckets. A bucket that starts at some
# other hour must not be read as no precipitation, which would look like a dry day.
def test_a_bucket_the_forecast_does_not_expect_fails_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bucket = NoaaBucket()
    three_hours_in = cutout(GFS_3H)
    url = bucket.add_cutout(GFS_3H, three_hours_in)
    nine = "gfs.t18z.pgrb2.0p25.f009"
    bucket.files[url.replace(GFS_3H, nine)] = bucket.files[url]
    bucket.files[url.replace(GFS_3H, nine) + ".idx"] = bucket.files[url + ".idx"]
    monkeypatch.setattr(forecast, "GFS_HOURS", (9,))
    points = forecast.model_points(read_mountain(config_path("mt-st-helens")))
    with pytest.raises(SourceError, match="hour 9: no precipitation from hour 6"):
        _ = forecast.fetch_gfs(RUN, points, bucket.downloads())
