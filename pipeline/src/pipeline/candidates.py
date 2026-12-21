"""Fetch the candidate inputs: what later rules can be tested against (plan 13, stage A).

No number on the page uses these yet. Each refresh keeps them so a candidate
rule (rain or snow by wet-bulb temperature, a finer grid, a new source) can
be replayed over the same weeks the scores cover. At every SNOTEL station and
sno-park of the mountain, seven sets (source_log_settings.CandidateSet): the
2 m temperature and dew point of GFS, HRRR, ECMWF IFS and AIFS and the NWS
gridpoint forecast, each on its own ground, and the same from two sources the
forecast does not read, ECMWF IFS at 0.1 degree and NOAA's RRFS, with their
precipitation totals.

    msh-candidates --out candidates.json [--mountain ID]

The file's shape is in source_log_settings.py. Each set stands alone: one
that fails is named under `errors` with what was being done, the URL and the
reason, and the others are still written. Exit 0 when at least one set was
written, 1 when none was (the file then holds only the errors) or the
mountain's config could not be read (no file).
"""

import argparse
import datetime as dt
import json
import logging
from collections.abc import Callable
from pathlib import Path

from pipeline.candidate_grib import GribError
from pipeline.candidate_models import read_model_set
from pipeline.candidate_nws import read_nws_set
from pipeline.candidate_places import Place, places_of
from pipeline.candidate_settings import GRIB_SOURCES
from pipeline.candidate_web import REAL_WEB, Downloads, Web
from pipeline.json_shape import JsonObject, ShapeError
from pipeline.mountain_read import config_path, read_mountain
from pipeline.settings import DEFAULT_MOUNTAIN
from pipeline.source_log_settings import CANDIDATES_FILE, CandidateField, CandidateSet
from pipeline.web import SourceError

log = logging.getLogger("candidates")

type Clock = Callable[[], dt.datetime]
type ReadSet = Callable[[Downloads], JsonObject]


def _utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def set_readers(places: tuple[Place, ...], now: dt.datetime) -> dict[CandidateSet, ReadSet]:
    """How to read each set, in the order they are fetched and written."""
    readers: dict[CandidateSet, ReadSet] = {
        source.candidate_set: lambda downloads, source=source: read_model_set(
            source, places, now, downloads
        )
        for source in GRIB_SOURCES
    }
    readers[CandidateSet.NWS] = lambda downloads: read_nws_set(places, downloads)
    return {name: readers[name] for name in CandidateSet}


def read_sets(readers: dict[CandidateSet, ReadSet], web: Web) -> tuple[JsonObject, JsonObject]:
    """Every set that could be read, and for each that could not, why."""
    sets: JsonObject = {}
    errors: JsonObject = {}
    for name, read in readers.items():
        downloads = Downloads(web)
        try:
            sets[name] = read(downloads)
        except (SourceError, ShapeError, GribError) as error:
            errors[name] = f"Reading the {name} set: {error}"
            log.error("%s; the other sets go on", errors[name])  # noqa: TRY400 (the error is the message)
            continue
        log.info("%s: read, %.1f MB downloaded", name, downloads.megabytes)
    return sets, errors


def main(argv: list[str] | None = None, clock: Clock = _utc_now, web: Web = REAL_WEB) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="msh-candidates", description=__doc__)
    _ = parser.add_argument("--out", type=Path, required=True, help=CANDIDATES_FILE)
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    args = parser.parse_args(argv)
    out_path = Path(str(args.out))  # pyright: ignore[reportAny]
    mountain_id = str(args.mountain)  # pyright: ignore[reportAny]
    try:
        mountain = read_mountain(config_path(mountain_id))
    except (OSError, ShapeError) as error:
        log.error("Reading the config of mountain %s: %s", mountain_id, error)  # noqa: TRY400 (the error is the message)
        return 1
    now = clock().astimezone(dt.UTC)
    sets, errors = read_sets(set_readers(places_of(mountain), now), web)
    candidates: JsonObject = {
        CandidateField.GENERATED_UTC: now.replace(microsecond=0).isoformat(),
        CandidateField.ERRORS: errors,
        CandidateField.SETS: sets,
    }
    text = json.dumps(candidates, separators=(",", ":"), allow_nan=False)
    _ = out_path.write_text(text + "\n", encoding="utf-8")
    log.info(
        "Wrote %s: %d of %d sets (%s)%s",
        out_path,
        len(sets),
        len(sets) + len(errors),
        ", ".join(sets) or "none",
        f"; failed: {', '.join(errors)}" if errors else "",
    )
    return 0 if sets else 1
