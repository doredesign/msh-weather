"""The forecast's fetches: retries, the NOMADS spacing, and a few downloads at a time.

Every module of the forecast fetches through `get` here, read as
`forecast_fetch.get` at call time, so the tests replace the network in one place.
"""

import concurrent.futures as cf
import time
import urllib.request
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, cast

from pipeline.forecast_settings import (
    FETCH_TIMEOUT_S,
    FETCH_TRIES,
    GRIB_TIMEOUT_S,
    PREFETCH_WORKERS,
    PROBE_TIMEOUT_S,
    RETRY_BACKOFF_S,
    RETRY_WAIT_S,
)
from pipeline.request_spacing import RequestSpacing
from pipeline.settings import GRIB_FILTER_SPACING_S, GRIB_FILTER_URL_PREFIX, USER_AGENT

if TYPE_CHECKING:
    from http.client import HTTPResponse

UA = {"User-Agent": USER_AGENT}
RANGE_HEADER = "Range"
GRIB_FILTER_TURNS = RequestSpacing(
    GRIB_FILTER_URL_PREFIX, GRIB_FILTER_SPACING_S, time.monotonic, time.sleep
)

type ByteRange = tuple[int, int]  # the first byte and how many


def _fetch_once(url: str, rng: ByteRange | None, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers=UA)  # noqa: S310 (fixed https addresses)
    if rng:
        req.add_header(RANGE_HEADER, f"bytes={rng[0]}-{rng[0] + rng[1] - 1}")
    with GRIB_FILTER_TURNS.turn(url):
        response = cast("HTTPResponse", urllib.request.urlopen(req, timeout=timeout))  # noqa: S310 (fixed https addresses)
        with response:
            return response.read()


def get(
    url: str,
    rng: ByteRange | None = None,
    timeout: float = FETCH_TIMEOUT_S,
    tries: int = FETCH_TRIES,
) -> bytes:
    """The body, trying again after a wait that grows with each failure."""
    attempt = 0
    while True:
        try:
            return _fetch_once(url, rng, timeout)
        except Exception:
            time.sleep(RETRY_WAIT_S + RETRY_BACKOFF_S * attempt)
            attempt += 1
            if attempt >= tries:
                raise


def exists(url: str) -> bool:
    """Whether the file is there yet: any failure to read its first byte means no."""
    try:
        _ = get(url, rng=(0, 1), timeout=PROBE_TIMEOUT_S, tries=1)
    except Exception:  # noqa: BLE001 (a run still being written fails in many ways)
        return False
    return True


def _download(job: tuple[str, Path]) -> None:
    url, path = job
    _ = path.write_bytes(get(url, timeout=GRIB_TIMEOUT_S))


def prefetch(jobs: Iterable[tuple[str, Path]]) -> None:
    """Download (url, path) pairs a few at a time.

    The NOMADS filters are slow per file, not per hit.
    """
    with cf.ThreadPoolExecutor(PREFETCH_WORKERS) as ex:
        _ = list(ex.map(_download, jobs))
