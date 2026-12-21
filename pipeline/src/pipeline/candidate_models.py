"""A candidate set read from a weather model's GRIB files, a field at a time by byte range.

For one source in candidate_settings.GRIB_SOURCES: find its newest complete
model run, then for each forecast hour read the hour's index, fetch only the
bytes of the fields wanted, and read each at every place. The height of the
source's own ground comes once, from the first hour's file.

A field an hour's index does not list is written as null for that hour (the
RRFS has no precipitation total at its first hour). Anything else that goes
wrong fails the whole set, naming the URL.
"""

import datetime as dt
import logging
import math
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial

from pipeline.candidate_grib import GribPlaces, PlaceValues
from pipeline.candidate_index import find_field, parse_index
from pipeline.candidate_places import Place
from pipeline.candidate_settings import (
    CONVERSIONS,
    DECIMALS,
    DOWNLOAD_THREADS,
    RUN_EVERY_H,
    RUN_SEARCH_BACK_H,
    FieldKey,
    GribSource,
)
from pipeline.candidate_web import Downloads
from pipeline.json_shape import JsonObject
from pipeline.source_log_settings import CandidateField
from pipeline.web import MissingError, SourceError

log = logging.getLogger("candidates")

RUN_DATE_FORMAT = "%Y%m%d"
RUN_HOUR_FORMAT = "%H"

type Written = tuple[float | None, ...]
type StepValues = dict[CandidateField, Written]


@dataclass(frozen=True)
class Reading:
    """What reading one model run takes: the source, its run, the places and the tools."""

    source: GribSource
    run: dt.datetime
    places: Sequence[Place]
    downloads: Downloads
    grib: GribPlaces


def file_url(source: GribSource, run: dt.datetime, step: int) -> str:
    """A forecast hour's file, without the suffix of its data or its index."""
    return source.file_url.format(
        date=run.strftime(RUN_DATE_FORMAT), run=run.strftime(RUN_HOUR_FORMAT), step=step
    )


def latest_run(source: GribSource, now: dt.datetime, downloads: Downloads) -> dt.datetime:
    """The newest model run whose last hour's index is on the server."""
    newest = now.replace(hour=now.hour - now.hour % RUN_EVERY_H, minute=0, second=0, microsecond=0)
    tried = ""
    for back in range(0, RUN_SEARCH_BACK_H + 1, RUN_EVERY_H):
        run = newest - dt.timedelta(hours=back)
        tried = file_url(source, run, source.hours[-1]) + source.index_suffix
        try:
            _ = downloads.whole(tried)
        except MissingError:
            continue
        return run
    looked = f"none is complete to hour {source.hours[-1]} in the last {RUN_SEARCH_BACK_H} hours"
    raise SourceError(
        f"Finding the latest {source.candidate_set} run: {looked}; the oldest tried was {tried}"
    )


def read_model_set(
    source: GribSource, places: Sequence[Place], now: dt.datetime, downloads: Downloads
) -> JsonObject:
    """One set of candidates.json: the run, and each place's numbers hour by hour."""
    run = latest_run(source, now, downloads)
    log.info("%s: run %s, %d hours", source.candidate_set, run.isoformat(), len(source.hours))
    grib = GribPlaces([(place.lat, place.lon) for place in places])
    reading = Reading(source, run, places, downloads, grib)
    steps: list[StepValues] = []
    pool = ThreadPoolExecutor(DOWNLOAD_THREADS)
    try:
        for values in pool.map(partial(read_step, reading), source.hours):
            steps.append(values)
            log.info(
                "%s: %d of %d hours read, %.1f MB so far",
                source.candidate_set,
                len(steps),
                len(source.hours),
                downloads.megabytes,
            )
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    return {
        CandidateField.RUN_UTC: run.isoformat(),
        CandidateField.START_UTC: run.isoformat(),
        CandidateField.PLACES: {
            place.key: _place_block(source, steps, index) for index, place in enumerate(places)
        },
    }


def read_step(reading: Reading, step: int) -> StepValues:
    """Every wanted field of one forecast hour, at each place, in the written units."""
    source = reading.source
    wanted: Mapping[CandidateField, FieldKey] = source.fields
    if step == source.hours[0]:
        wanted = {**wanted, CandidateField.SURFACE_ELEV_M: source.surface}
    stem = file_url(source, reading.run, step)
    index_url = stem + source.index_suffix
    index_text = reading.downloads.whole(index_url).decode("utf-8", "replace")
    entries = parse_index(index_text, source.index_format, index_url)
    values: StepValues = {}
    for name, key in wanted.items():
        span = find_field(entries, key)
        if span is None:
            log.info("%s lists no %s at %s; written as null", index_url, key.name, key.level)
            values[name] = (None,) * len(reading.places)
            continue
        where = f"{stem}{source.data_suffix} (bytes from {span.offset})"
        message = reading.downloads.part(stem + source.data_suffix, span)
        values[name] = written(name, reading.grib.read(message, where), where)
    return values


def written(name: CandidateField, read: PlaceValues, where: str) -> Written:
    """A field's values in the units candidates.json states, rounded; null where there is none."""
    conversion = CONVERSIONS.get((name, read.units))
    if conversion is None:
        raise SourceError(f"Reading {where}: {name} came in {read.units!r}, which has no rule")
    return tuple(
        round(value * conversion.scale + conversion.offset, DECIMALS[name])
        if math.isfinite(value)
        else None
        for value in read.values
    )


def _place_block(source: GribSource, steps: list[StepValues], index: int) -> JsonObject:
    block: JsonObject = {
        CandidateField.SURFACE_ELEV_M: steps[0][CandidateField.SURFACE_ELEV_M][index],
        CandidateField.HOURS: list(source.hours),
    }
    for name in source.fields:
        block[name] = [values[name][index] for values in steps]
    return block
