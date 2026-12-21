"""The source scores step: each source against the stations' measurements (plan 13, stage B).

    msh-source-score --log-dir DIR [--log-dir DIR ...] --out SCORECARD
                     [--mountain ID] [--mountains DIR]
        reads every entry of the source log under each DIR (<YYYY-MM>/*.json;
        a refresh found twice counts once), fetches the stations' hourly
        temperature, precipitation total and water in the snow from NRCS AWDB
        over the days the entries cover, reads the mountain's observations
        (mountains/<id>/observations.json), and writes source_scorecard.json

The readings are fetched now, not kept from each refresh, so NRCS's
corrections are in. The scorecard is rebuilt whole each run, written to a
temporary file and then put in place. It changes no number the page shows. On
any read, fetch or shape error it logs the file or URL and the reason, writes
nothing (the old scorecard stays) and exits 1; the workflow runs it with
continue-on-error, so the refresh never fails on it.
"""

import argparse
import datetime as dt
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from pipeline.json_shape import JsonObject, ShapeError, read_json
from pipeline.mountain import Mountain
from pipeline.mountain_read import MOUNTAINS_DIR, config_path, read_mountain
from pipeline.score import observations_path, write_scorecard
from pipeline.settings import DEFAULT_MOUNTAIN
from pipeline.source_entries import Entry, read_entry
from pipeline.source_freezing import distinct_flights, flight_counts, freezing_pairs
from pipeline.source_log_settings import ENTRY_SUFFIX
from pipeline.source_observations import observation_rows, read_seen
from pipeline.source_pairs import clean_readings, station_pairs, wet_station_days
from pipeline.source_score_settings import READINGS_CHUNK_DAYS, CardField, Question
from pipeline.source_scorecard import Scores, build_source_scorecard, readings_block
from pipeline.source_truth import ONE_HOUR, StationHours, Window, whole_hour
from pipeline.station_readings import Hours, fetch_station_readings, with_retries
from pipeline.station_settings import AWDB_REQUEST_GAP_S, Element
from pipeline.web import SourceError, fetch_bytes

log = logging.getLogger("source_score")

ENTRY_GLOB = f"*/*{ENTRY_SUFFIX}"
HOURLY_ELEMENTS = (Element.TEMP, Element.PRECIP_TOTAL, Element.WATER)


class SourceScoreError(Exception):
    """The source scorecard could not be built; the old one is left as it was."""


@dataclass(frozen=True)
class Edges:
    """The network, the wait between requests and the clock, passed in from main."""

    fetch: Callable[[str], bytes]
    sleep: Callable[[float], None]
    clock: Callable[[], dt.datetime]


def read_entries(folders: Sequence[Path], mountain: Mountain) -> list[Entry]:
    """Every refresh under the folders, once each, in refresh order."""
    entries: dict[dt.datetime, Entry] = {}
    for folder in folders:
        if not folder.is_dir():
            raise SourceScoreError(f"Reading the source log: {folder} is not a folder")
        for path in sorted(folder.glob(ENTRY_GLOB)):
            try:
                entry = read_entry(read_json(path), mountain, str(path))
            except (OSError, ShapeError) as error:
                raise SourceScoreError(f"Reading the source log entry {path}: {error}") from error
            _ = entries.setdefault(entry.refresh, entry)
    return [entries[refresh] for refresh in sorted(entries)]


def readings_window(entries: Sequence[Entry], now: dt.datetime) -> Window | None:
    """The hours to ask NRCS for: every station day the entries cover, up to now.

    From the start of the first day, so the day a refresh ran on can also be
    measured whole, and an hour before that, so the first hour has a neighbor
    to judge a spike by. None when there is nothing to ask for.
    """
    days = [day for entry in entries for days in entry.stations.values() for day in days]
    if not days:
        return None
    start = whole_hour(min(day.start for day in days)) - ONE_HOUR
    end = min(whole_hour(max(day.end for day in days)), whole_hour(now))
    return Window(start, end) if end > start else None


def request_windows(window: Window) -> list[Hours]:
    """The window in requests of at most READINGS_CHUNK_DAYS, each hour in exactly one."""
    step = dt.timedelta(days=READINGS_CHUNK_DAYS)
    requests: list[Hours] = []
    first = window.start
    while first <= window.end:
        requests.append(Hours(first, min(first + step - ONE_HOUR, window.end)))
        first += step
    return requests


def fetch_hours(edges: Edges, mountain: Mountain, window: Window) -> dict[str, StationHours]:
    """Each station's hourly readings over the window, as NRCS has them now."""
    by_element: dict[str, dict[Element, dict[dt.datetime, float]]] = {
        station.key: {element: {} for element in HOURLY_ELEMENTS} for station in mountain.stations
    }
    requests = request_windows(window)
    for index, hours in enumerate(requests):
        if index > 0:
            edges.sleep(AWDB_REQUEST_GAP_S)
        log.info(
            "Asking NRCS for hourly readings, request %d of %d: %s to %s",
            index + 1,
            len(requests),
            hours.first.isoformat(),
            hours.last.isoformat(),
        )
        found = fetch_station_readings(edges.fetch, mountain.stations, HOURLY_ELEMENTS, hours)
        for key, elements in by_element.items():
            for element, hourly in elements.items():
                sent = zip(found.times, found.values[key][element], strict=True)
                hourly.update((hour, value) for hour, value in sent if value is not None)
    return {
        key: StationHours(
            elements[Element.TEMP], elements[Element.PRECIP_TOTAL], elements[Element.WATER]
        )
        for key, elements in by_element.items()
    }


def _observations(path: Path, mountain: Mountain, entries: Sequence[Entry]) -> list[JsonObject]:
    """What Peter saw falling beside what the sources said; none when he has no file."""
    if not path.is_file():
        return []
    try:
        seen = read_seen(read_json(path), mountain)
    except (OSError, ShapeError) as error:
        raise SourceScoreError(f"Reading the observations {path}: {error}") from error
    return observation_rows(seen, entries)


def score_sources(
    folders: Sequence[Path], observations: Path, mountain: Mountain, edges: Edges
) -> JsonObject:
    """Read the log, fetch the readings and build the scorecard; raises on any failure."""
    entries = read_entries(folders, mountain)
    seen = _observations(observations, mountain, entries)
    now = edges.clock()
    window = readings_window(entries, now)
    raw = {} if window is None else fetch_hours(edges, mountain, window)
    readings = clean_readings(raw)
    stations = [station.key for station in mountain.stations]
    tallies = station_pairs(entries, stations, readings, now)
    tallies[Question.FREEZING_LEVEL] = freezing_pairs(entries)
    scores = Scores(
        entries,
        tallies,
        wet_station_days(entries, readings, now),
        flight_counts(distinct_flights(entries)),
        seen,
        readings_block(raw, window),
    )
    return build_source_scorecard(scores, mountain.id, now)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="msh-source-score",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _ = parser.add_argument(
        "--log-dir",
        type=Path,
        required=True,
        action="append",
        help="a folder of source log entries (state/source_log); give it again for another",
    )
    _ = parser.add_argument(
        "--out", type=Path, required=True, help="where to write source_scorecard.json"
    )
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    _ = parser.add_argument(
        "--mountains", type=Path, default=MOUNTAINS_DIR, help="the folder of mountain configs"
    )
    return parser


def run(argv: list[str] | None, edges: Edges) -> int:
    """The step with its edges given: 0 and a new scorecard, or 1 and the old one."""
    args = _parser().parse_args(argv)
    mountain_id = str(args.mountain)  # pyright: ignore[reportAny]
    folder = Path(str(args.mountains))  # pyright: ignore[reportAny]
    log_dirs = [Path(str(log_dir)) for log_dir in args.log_dir]  # pyright: ignore[reportAny]
    out = Path(str(args.out))  # pyright: ignore[reportAny]
    try:
        mountain = read_mountain(config_path(mountain_id, folder))
        scorecard = score_sources(log_dirs, observations_path(mountain_id, folder), mountain, edges)
        write_scorecard(out, scorecard)
    except (OSError, ShapeError, SourceError, SourceScoreError) as error:
        failure = str(error)
    else:
        log.info(
            "Wrote the source scorecard of %s refreshes to %s", scorecard[CardField.ENTRIES], out
        )
        return 0
    log.error("Source scorecard not written, the old one stays: %s", failure)
    return 1


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    fetch = with_retries(fetch_bytes, time.sleep)
    return run(argv, Edges(fetch, time.sleep, lambda: dt.datetime.now(dt.UTC)))


if __name__ == "__main__":
    raise SystemExit(main())
