"""NOAA's GFS and HRRR read both ways, from NOMADS and from AWS (plan 17, stage A).

    uv run --project pipeline python pipeline/scripts/compare_noaa_routes.py [--to-hour H]

Reads one run of both models as a refresh does, with forecast.py's own
fetchers: first from AWS by byte range, then from the NOMADS grib filter with
its 10 seconds between requests (about 11 minutes for a whole run). Prints how
long each took, the megabytes, the largest difference in each field at our
places, and every number of forecast.json, built from these two models alone,
that differs. Writes nothing and publishes nothing.

Exits 1 when AWS is not FASTER_BY_MIN minutes faster (only judged on a whole
run) or a number differs by more than one step of its last digit.

forecast.py is not changed: for the AWS half this script stands in for the
three functions that download a file and read a field at the places.
"""

import argparse
import datetime as dt
import json
import logging
import re
import sys
import tempfile
import time
from collections import OrderedDict
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Protocol, cast
from unittest import mock

from pipeline import forecast
from pipeline.candidate_grib import GribPlaces
from pipeline.candidate_grid import LatLon
from pipeline.candidate_index import ByteRange, IndexEntry, parse_index
from pipeline.candidate_settings import (
    DOWNLOAD_THREADS,
    GFS_FILE_URL,
    HRRR_FILE_URL,
    NOAA_INDEX_SUFFIX,
    IndexFormat,
)
from pipeline.candidate_web import BYTES_PER_MB, REAL_WEB, Downloads
from pipeline.mountain import Mountain
from pipeline.mountain_read import config_path, read_mountain
from pipeline.settings import DEFAULT_MOUNTAIN

log = logging.getLogger("compare")

FASTER_BY_MIN = 4.0
WHOLE_RUN_H = 144
STEP_H = 3
HRRR_LAST_H = 48
FIELDS_KEPT = 64

GFS, HRRR = "gfs", "hrrr"
VARIABLES = frozenset({"HGT", "TMP", "UGRD", "VGRD", "APCP"})
GFS_PRESSURES = (500, 600, 650, 700, 750, 800, 850, 900, 925, 950)
# The levels forecast.py asks the grib filter for, as NOAA's index names them.
LEVELS = {
    GFS: frozenset({"surface", "10 m above ground", *(f"{p} mb" for p in GFS_PRESSURES)}),
    HRRR: frozenset({"surface", "2 m above ground", "10 m above ground", "700 mb", "850 mb"}),
}
FILE_URL = {GFS: GFS_FILE_URL, HRRR: HRRR_FILE_URL}

type Job = tuple[str, str]
type Raw = dict[str, dict[str, list[dict[str, object]]]]
type Leaf = str | float | bool | None


class Message(Protocol):
    """What this script asks of a pygrib message."""

    def tostring(self) -> bytes: ...


@dataclass
class Route:
    """One way of getting the files: what it cost."""

    name: str
    seconds: float = 0.0
    downloading_s: float = 0.0
    megabytes: float = 0.0
    requests: int = 0
    raw: Raw = field(default_factory=dict)


def wanted_spans(model: str, entries: Sequence[IndexEntry]) -> list[ByteRange]:
    """The bytes of every field wanted, neighbors joined into one range."""
    spans = {
        entry.span.offset: entry.span.length
        for entry in entries
        if entry.key.name in VARIABLES and entry.key.level in LEVELS[model]
    }
    joined: list[ByteRange] = []
    for offset, length in sorted(spans.items()):
        last = joined[-1] if joined else None
        if last is not None and last.length is not None and last.offset + last.length == offset:
            whole = None if length is None else last.length + length
            joined[-1] = ByteRange(last.offset, whole)
        else:
            joined.append(ByteRange(offset, length))
    return joined


def model_and_hour(path: str) -> tuple[str, int]:
    """forecast.py names each file for its model and hour: gfs_024.grb."""
    model, hour = Path(path).stem.split("_")
    return model, int(hour)


class AwsFiles:
    """Stands in for forecast.py's download and its two readers."""

    def __init__(self, run: dt.datetime, places: Sequence[LatLon], route: Route) -> None:
        self._run: dt.datetime = run
        self._places: list[LatLon] = list(places)
        self._route: Route = route
        self._grib: GribPlaces = GribPlaces(places)
        # forecast.py asks for one HRRR field place by place, going round the
        # fields of one hour; each is kept with its message until later ones push it out.
        self._read: OrderedDict[int, tuple[Message, tuple[float, ...]]] = OrderedDict()

    def _fetch(self, path: str) -> tuple[int, float]:
        model, hour = model_and_hour(path)
        stem = FILE_URL[model].format(date=f"{self._run:%Y%m%d}", run=f"{self._run:%H}", step=hour)
        downloads = Downloads(REAL_WEB)
        index_url = stem + NOAA_INDEX_SUFFIX
        index = downloads.whole(index_url).decode()
        spans = wanted_spans(model, parse_index(index, IndexFormat.WGRIB2, index_url))
        _ = Path(path).write_bytes(b"".join(downloads.part(stem, span) for span in spans))
        return len(spans) + 1, downloads.megabytes

    def prefetch(self, jobs: Sequence[Job], **_options: int) -> None:
        started = time.monotonic()
        with ThreadPoolExecutor(DOWNLOAD_THREADS) as pool:
            fetches = [pool.submit(self._fetch, path) for _url, path in jobs]
            for done, fetch in enumerate(as_completed(fetches), start=1):
                requests, megabytes = fetch.result()
                self._route.requests += requests
                self._route.megabytes += megabytes
                report(self._route.name, done, len(jobs), started)
        self._route.downloading_s += time.monotonic() - started

    def values(self, message: Message) -> tuple[float, ...]:
        kept = self._read.get(id(message))
        if kept is None:
            kept = (message, self._grib.read(message.tostring(), "a field from AWS").values)
            self._read[id(message)] = kept
            if len(self._read) > FIELDS_KEPT:
                _ = self._read.popitem(last=False)
        return kept[1]

    def bilinear_many(self, message: Message, points: Sequence[LatLon]) -> list[float]:
        if list(points) != self._places:
            raise ValueError(f"Reading a GFS field: asked at {points}, not at every place")
        return list(self.values(message))

    def idw4(self, message: Message, lat: float, lon: float) -> float:
        return self.values(message)[self._places.index((lat, lon))]


def report(name: str, done: int, total: int, started: float) -> None:
    if done % DOWNLOAD_THREADS and done != total:
        return
    spent = time.monotonic() - started
    left = spent / done * (total - done)
    log.info("%s: %d of %d files, %.0f s so far, about %.0f s left", name, done, total, spent, left)


def nomads_prefetch(route: Route, jobs: Sequence[Job]) -> None:
    """forecast.py's own download, one file at a time as the spacing makes it, with progress."""
    started = time.monotonic()
    for done, (url, path) in enumerate(jobs, start=1):
        body = cast("bytes", forecast.get(url, timeout=120))  # pyright: ignore[reportUnknownMemberType]
        _ = Path(path).write_bytes(body)
        route.requests += 1
        route.megabytes += len(body) / BYTES_PER_MB
        report(route.name, done, len(jobs), started)
    route.downloading_s += time.monotonic() - started


def read_models(route: Route, mountain: Mountain, runs: dict[str, dt.datetime]) -> None:
    started = time.monotonic()
    points = forecast.model_points(mountain)
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(forecast, "GRIB_DIR", folder):
        for model, fetch, box in (
            (GFS, forecast.fetch_gfs, mountain.nomads.gfs_box),
            (HRRR, forecast.fetch_hrrr, mountain.nomads.hrrr_box),
        ):
            route.raw[model] = cast("Raw", {model: fetch(runs[model], points, box)})[model]
            log.info("%s: %s read", route.name, model)
    route.seconds = time.monotonic() - started


def from_aws(mountain: Mountain, runs: dict[str, dt.datetime]) -> Route:
    route = Route("AWS")
    points = forecast.model_points(mountain).values()
    places = [(cast("float", p["lat"]), cast("float", p["lon"])) for p in points]

    def prefetch(jobs: Sequence[Job], **options: int) -> None:
        model, _hour = model_and_hour(jobs[0][1])
        files[model].prefetch(jobs, **options)

    files = {model: AwsFiles(run, places, route) for model, run in runs.items()}
    with mock.patch.multiple(
        forecast,
        prefetch=prefetch,
        bilinear_many=files[GFS].bilinear_many,
        idw4=files[HRRR].idw4,
    ):
        read_models(route, mountain, runs)
    return route


def from_nomads(mountain: Mountain, runs: dict[str, dt.datetime]) -> Route:
    route = Route("NOMADS")

    def prefetch(jobs: Sequence[Job], **_options: int) -> None:
        nomads_prefetch(route, jobs)

    with mock.patch.object(forecast, "prefetch", prefetch):
        read_models(route, mountain, runs)
    return route


def leaves(value: object, path: str = "") -> Iterator[tuple[str, Leaf]]:
    """Every number, text and null in nested lists, tuples and objects, by its path."""
    if isinstance(value, dict):
        for key, inner in cast("dict[str, object]", value).items():
            yield from leaves(inner, f"{path}.{key}")
    elif isinstance(value, list | tuple):
        for index, inner in enumerate(cast("Sequence[object]", value)):
            yield from leaves(inner, f"{path}[{index}]")
    elif isinstance(value, dt.datetime):
        yield path, value.isoformat()
    else:
        yield path, cast("Leaf", value)


def built(route: Route, mountain: Mountain, runs: dict[str, dt.datetime]) -> dict[str, Leaf]:
    """forecast.json's leaves from this route's two models, with nothing else fetched."""

    def no_fetch(*_args: object, **_options: object) -> bytes:
        raise OSError("not fetched in this comparison")

    now = max(runs.values()) + dt.timedelta(hours=6)
    with (
        tempfile.TemporaryDirectory() as folder,
        mock.patch.object(forecast, "get", no_fetch),
        mock.patch.object(forecast, "fetch_snotel", no_fetch),
    ):
        out = Path(folder) / "forecast.json"
        paths = SimpleNamespace(out=str(out), log=str(Path(folder) / "log.json"), notes=None)
        forecast.finish(paths, mountain, runs, route.raw, {}, {}, lambda: now)
        return dict(leaves(cast("object", json.loads(out.read_text(encoding="utf-8")))))


def one_step(value: Leaf) -> float:
    """One step of the last digit written: 0.1 for 3.4, 1 for 12."""
    _whole, _point, decimals = str(value).partition(".")
    return 10.0 ** -len(decimals)


def is_rounding(one: Leaf, other: Leaf) -> bool:
    """Whether two numbers are at most one step of their last digit apart."""
    if not isinstance(one, int | float) or not isinstance(other, int | float):
        return False
    step = max(one_step(one), one_step(other))
    return abs(one - other) <= step * 1.001


def largest_by_field(one: Raw, other: Raw) -> dict[str, float]:
    """The largest difference at any place and hour, by model and field."""
    theirs = dict(leaves(other))
    largest: dict[str, float] = {}
    for path, value in leaves(one):
        name = re.sub(r"\[\d+\]", "", path.split(".")[1]) + " " + path.rsplit(".", 1)[-1]
        name = re.sub(r"prof\[\d+\]", "prof", name)
        match = theirs.pop(path, "missing")
        if isinstance(value, float) and isinstance(match, float):
            largest[name] = max(largest.get(name, 0.0), abs(value - match))
        elif value != match:
            largest[name] = float("inf")
    if theirs:
        largest["only from NOMADS"] = float("inf")
    return largest


def differing(aws: dict[str, Leaf], nomads: dict[str, Leaf]) -> tuple[int, int]:
    """Logs every number that differs; returns how many, and how many by more than rounding."""
    count, large = 0, 0
    for path in sorted(aws.keys() | nomads.keys()):
        one, other = aws.get(path, "missing"), nomads.get(path, "missing")
        if one == other:
            continue
        count += 1
        rounding = is_rounding(one, other)
        large += not rounding
        log.info("differs%s %s: AWS %s, NOMADS %s", "" if rounding else " A LOT", path, one, other)
    return count, large


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", stream=sys.stdout)
    parser = argparse.ArgumentParser(description=__doc__)
    _ = parser.add_argument(
        "--to-hour", type=int, default=WHOLE_RUN_H, help="stop at this forecast hour, for a trial"
    )
    to_hour = int(str(parser.parse_args().to_hour))  # pyright: ignore[reportAny]
    mountain = read_mountain(config_path(DEFAULT_MOUNTAIN))
    now = dt.datetime.now(dt.UTC)
    # From NOMADS, as a refresh finds them. NOAA fills both from the same runs.
    runs = {GFS: forecast.latest_gfs(now), HRRR: forecast.latest_hrrr(now)}
    log.info("Runs: %s", {model: f"{run:%Y-%m-%d %H}Z" for model, run in runs.items()})
    with mock.patch.multiple(
        forecast,
        GFS_HOURS=range(0, to_hour + 1, STEP_H),
        HRRR_HOURS=range(0, min(to_hour, HRRR_LAST_H) + 1, STEP_H),
    ):
        aws = from_aws(mountain, runs)
        nomads = from_nomads(mountain, runs)
    for route in (aws, nomads):
        log.info(
            "%s: %.1f min in all, %.1f of it downloading; %d requests, %.0f MB",
            route.name,
            route.seconds / 60,
            route.downloading_s / 60,
            route.requests,
            route.megabytes,
        )
    for name, largest in sorted(largest_by_field(aws.raw, nomads.raw).items()):
        log.info("largest difference, %s: %.3g", name, largest)
    pages = built(aws, mountain, runs), built(nomads, mountain, runs)
    count, large = differing(*pages)
    log.info("%d of %d values in forecast.json differ, %d A LOT", count, len(pages[1]), large)
    faster = (nomads.seconds - aws.seconds) / 60
    log.info("AWS is %.1f minutes faster; the plan asks for %.0f", faster, FASTER_BY_MIN)
    is_fast_enough = to_hour < WHOLE_RUN_H or faster >= FASTER_BY_MIN
    return 0 if is_fast_enough and large == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
