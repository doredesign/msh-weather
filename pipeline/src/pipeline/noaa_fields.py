"""The GFS and HRRR fields forecast.py reads, from NOAA's copies on AWS (plan 17).

The files are the ones NOMADS serves. There is no way to ask AWS for a small
box, so each forecast hour's index is read first and only the messages wanted
are fetched, by byte range, neighbors in one request. Each is decoded over the
whole grid and read at the forecast's points.

Nothing here is a rule: a field comes back as its message names it, and
forecast.py turns it into weather. A field the index does not list, or one with
no value at a point, fails the model, naming the file: a forecast with a level
quietly missing would still look right.
"""

import datetime as dt
import math
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial

from pipeline.candidate_grib import GribPlaces, NamedField
from pipeline.candidate_grid import LatLon
from pipeline.candidate_index import ByteRange, parse_index
from pipeline.candidate_models import file_url
from pipeline.candidate_settings import (
    DOWNLOAD_THREADS,
    GRIB_SOURCES,
    GribSource,
    IdxLevel,
    IdxVariable,
)
from pipeline.candidate_web import Downloads
from pipeline.source_log_settings import CandidateSet
from pipeline.web import SourceError

type VariableAtLevel = tuple[str, str]

SOURCES: Mapping[CandidateSet, GribSource] = {
    source.candidate_set: source for source in GRIB_SOURCES
}
GFS_SOURCE = SOURCES[CandidateSet.GFS]
HRRR_SOURCE = SOURCES[CandidateSet.HRRR]

GFS_PRESSURES_MB = (500, 600, 650, 700, 750, 800, 850, 900, 925, 950)
HRRR_PRESSURES_MB = (700, 850)
PROFILE = (
    IdxVariable.HEIGHT,
    IdxVariable.TEMPERATURE,
    IdxVariable.WIND_EAST,
    IdxVariable.WIND_NORTH,
)
WIND_10M: frozenset[VariableAtLevel] = frozenset(
    {
        (IdxVariable.WIND_EAST, IdxLevel.TEN_METERS),
        (IdxVariable.WIND_NORTH, IdxLevel.TEN_METERS),
    }
)
# Every amount the hour lists: the run's total, and the one since the last bucket began.
PRECIPITATION: VariableAtLevel = (IdxVariable.PRECIPITATION, IdxLevel.SURFACE)


def profile_fields(pressures_mb: Sequence[int]) -> frozenset[VariableAtLevel]:
    """Height, temperature and wind at each pressure level, as a .idx line names it."""
    return frozenset((name, f"{pressure} mb") for pressure in pressures_mb for name in PROFILE)


# What each model is read for at every hour. Precipitation is added after the
# first hour, where nothing has fallen yet and the GFS lists none.
FORECAST_FIELDS: Mapping[CandidateSet, frozenset[VariableAtLevel]] = {
    CandidateSet.GFS: profile_fields(GFS_PRESSURES_MB) | WIND_10M,
    CandidateSet.HRRR: profile_fields(HRRR_PRESSURES_MB)
    | WIND_10M
    | {
        (IdxVariable.TEMPERATURE, IdxLevel.TWO_METERS),
        (IdxVariable.HEIGHT, IdxLevel.SURFACE),
    },
}


@dataclass(frozen=True)
class ModelRun:
    source: GribSource
    run: dt.datetime


def read_hours(
    model: ModelRun, hours: Sequence[int], places: Sequence[LatLon], downloads: Downloads
) -> list[list[NamedField]]:
    """Each hour's fields, in the order of `hours`, each field at every place."""
    grib = GribPlaces(places)
    pool = ThreadPoolExecutor(DOWNLOAD_THREADS)
    try:
        return list(pool.map(partial(_read_hour, model, grib, downloads), hours))
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def _read_hour(
    model: ModelRun, grib: GribPlaces, downloads: Downloads, hour: int
) -> list[NamedField]:
    url = file_url(model.source, model.run, hour)
    fields: list[NamedField] = []
    for block in neighbors(_wanted_spans(model, hour, downloads)):
        start, last = block[0].offset, block[-1]
        whole = None if last.length is None else last.offset + last.length - start
        body = downloads.part(url, ByteRange(start, whole))
        for span in block:
            first = span.offset - start
            message = body[first : None if span.length is None else first + span.length]
            where = f"{url} (bytes from {span.offset})"
            field = grib.read_named(message, where)
            if not all(math.isfinite(value) for value in field.at_places.values):
                raise SourceError(f"Reading {where}: {field.name} has no value at a point")
            fields.append(field)
    return fields


def _wanted_spans(model: ModelRun, hour: int, downloads: Downloads) -> list[ByteRange]:
    index_url = file_url(model.source, model.run, hour) + model.source.index_suffix
    text = downloads.whole(index_url).decode("utf-8", "replace")
    wanted = FORECAST_FIELDS[model.source.candidate_set]
    if hour:
        wanted |= {PRECIPITATION}
    found = [
        entry
        for entry in parse_index(text, model.source.index_format, index_url)
        if (entry.key.name, entry.key.level) in wanted
    ]
    missing = wanted - {(entry.key.name, entry.key.level) for entry in found}
    if missing:
        names = ", ".join(sorted(f"{name} at {level}" for name, level in missing))
        raise SourceError(f"Reading {index_url}: it lists no {names}")
    spans = {entry.span.offset: entry.span for entry in found}
    if len(spans) != len(found):
        raise SourceError(f"Reading {index_url}: two wanted fields share one message")
    return [spans[offset] for offset in sorted(spans)]


def neighbors(spans: Sequence[ByteRange]) -> list[list[ByteRange]]:
    """Spans in file order, grouped so that each group is one unbroken run of bytes."""
    groups: list[list[ByteRange]] = []
    for span in spans:
        last = groups[-1][-1] if groups else None
        if (
            last is not None
            and last.length is not None
            and last.offset + last.length == span.offset
        ):
            groups[-1].append(span)
        else:
            groups.append([span])
    return groups
