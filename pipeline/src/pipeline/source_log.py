"""The source log: what every source said at each station and level, every refresh (plan 13).

    msh-source-log FORECAST_JSON --rows ROWS_JSON --out-dir DIR
                   [--candidates CANDIDATES_JSON] [--mountain ID]
        reads this run's forecast.json and the rows.json msh-forecast wrote
        beside it, adds the candidate inputs when msh-candidates made any and
        the Salem balloon's recent flights, and writes one file,
        DIR/<YYYY-MM>/<refresh time>.json

One file per refresh, written once and never rewritten, so no run can lose an
earlier one: the workflow uploads only the new file. A rerun of the same
refresh writes the same name. Its shape is in source_log_settings.py. It
changes no number the page shows.

The forecast and its rows must both be there and from the same forecast; a
run that kept the live forecast.json has no rows, and is not logged (exit 1).
The candidate inputs and the balloon are extras: when either is missing or
unreadable the log says why and the entry is written without it.
"""

import argparse
import datetime as dt
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pipeline.balloon import recent_flights
from pipeline.json_shape import JsonObject, ShapeError, as_str, read_json
from pipeline.mountain import Mountain
from pipeline.mountain_read import config_path, read_mountain
from pipeline.settings import DEFAULT_MOUNTAIN
from pipeline.source_log_entry import Extras, entry_path, log_entry
from pipeline.source_log_settings import EntryField
from pipeline.web import SourceError, fetch_bytes

log = logging.getLogger("source_log")

COMPACT = (",", ":")


class SourceLogError(Exception):
    """This refresh could not be logged; nothing was written."""


@dataclass(frozen=True)
class RunFiles:
    forecast: Path
    rows: Path
    candidates: Path | None


def read_candidates(path: Path | None) -> object | None:
    """This run's candidates.json, or None (and a warning) when there is none to read."""
    if path is None or not path.is_file():
        log.warning("No candidate inputs this run (%s); the entry goes without them", path)
        return None
    try:
        return read_json(path)
    except (OSError, ShapeError) as error:
        log.warning("Candidate inputs unreadable, the entry goes without them: %s", error)
        return None


def read_flights(flights: Callable[[], list[JsonObject]]) -> tuple[JsonObject, ...]:
    """The balloon's recent flights, or none (and a warning) when they could not be read."""
    try:
        return tuple(flights())
    except (SourceError, ShapeError) as error:
        log.warning("Balloon flights not read, the entry goes without them: %s", error)
        return ()


def write_entry(path: Path, entry: JsonObject) -> None:
    """Write the entry whole, then put it in place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    _ = temporary.write_text(
        json.dumps(entry, separators=COMPACT, ensure_ascii=False), encoding="utf-8"
    )
    _ = temporary.replace(path)


def log_refresh(
    files: RunFiles, out_dir: Path, mountain: Mountain, flights: Callable[[], list[JsonObject]]
) -> Path:
    """Write this refresh's entry under out_dir; the file written."""
    try:
        forecast = read_json(files.forecast)
        rows = read_json(files.rows)
    except (OSError, ShapeError) as error:
        raise SourceLogError(f"Reading this run's forecast and rows: {error}") from error
    extras = Extras(read_candidates(files.candidates), read_flights(flights))
    try:
        entry = log_entry(forecast, rows, mountain, extras)
        path = entry_path(out_dir, as_str(entry[EntryField.REFRESH_UTC], "refresh_utc"))
    except ShapeError as error:
        raise SourceLogError(f"Building the entry from {files.forecast}: {error}") from error
    write_entry(path, entry)
    return path


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="msh-source-log",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _ = parser.add_argument("forecast", type=Path, help="this run's forecast.json")
    _ = parser.add_argument(
        "--rows", type=Path, required=True, help="the rows.json msh-forecast wrote with it"
    )
    _ = parser.add_argument(
        "--out-dir", type=Path, required=True, help="the folder this run's entry goes under"
    )
    _ = parser.add_argument(
        "--candidates", type=Path, help="this run's candidates.json, when msh-candidates made one"
    )
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = _parser().parse_args(argv)
    candidates = None if args.candidates is None else Path(str(args.candidates))  # pyright: ignore[reportAny]
    files = RunFiles(
        Path(str(args.forecast)),  # pyright: ignore[reportAny]
        Path(str(args.rows)),  # pyright: ignore[reportAny]
        candidates,
    )
    out_dir = Path(str(args.out_dir))  # pyright: ignore[reportAny]
    try:
        mountain = read_mountain(config_path(str(args.mountain)))  # pyright: ignore[reportAny]
        path = log_refresh(
            files, out_dir, mountain, lambda: recent_flights(fetch_bytes, dt.datetime.now(dt.UTC))
        )
    except (OSError, ShapeError, SourceLogError) as error:
        failure = str(error)
    else:
        log.info("Logged this refresh's sources in %s", path)
        return 0
    log.error("Source log not written: %s", failure)
    return 1
