"""NRCS down for one step of a refresh is down for the rest of it (ADR-0036).

Three steps of the data job ask NRCS: msh-forecast (for its log), msh-update
and msh-stations. When one has failed every try, it writes why to the file
named by --nrcs-down, and the steps after it read that file instead of waiting
out the same timeouts. The file lives only as long as the job's machine, so
the next refresh, on another machine, asks again.
"""

from pathlib import Path

from pipeline.station_readings import Fetch
from pipeline.web import SourceError


def ask_unless_down(fetch: Fetch, marker: Path | None) -> Fetch:
    """`fetch`, which already retries, asked only while no step has marked NRCS down.

    With no marker, as in a run by hand, nothing is marked and it always asks.
    """

    def ask(url: str) -> bytes:
        if marker is None:
            return fetch(url)
        if marker.exists():
            why = marker.read_text(encoding="utf-8").strip()
            raise SourceError(f"NRCS was not asked: it failed earlier in this refresh. {why}")
        try:
            return fetch(url)
        except SourceError as error:
            _ = marker.write_text(f"{error}\n", encoding="utf-8")
            raise

    return ask
