"""The candidate step's downloads: tried again when they fail, and counted.

The network and the wait between tries are passed in (`Web`), so the tests
run with neither.
"""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from pipeline.candidate_index import ByteRange
from pipeline.candidate_settings import RETRY_WAITS_S
from pipeline.web import MissingError, SourceError, fetch_bytes, fetch_range

log = logging.getLogger("candidates")

BYTES_PER_MB = 1_000_000


@dataclass(frozen=True)
class Web:
    """A whole URL, a byte range of one (offset, then length or None), and a wait in seconds."""

    whole: Callable[[str], bytes]
    part: Callable[[str, int, int | None], bytes]
    sleep: Callable[[float], None]


REAL_WEB = Web(whole=fetch_bytes, part=fetch_range, sleep=time.sleep)


class Downloads:
    """One set's fetches. Shared by its download threads."""

    def __init__(self, web: Web) -> None:
        self._web: Web = web
        self._bytes: int = 0
        self._counting: threading.Lock = threading.Lock()

    @property
    def megabytes(self) -> float:
        return self._bytes / BYTES_PER_MB

    def whole(self, url: str) -> bytes:
        return self._fetch(lambda: self._web.whole(url))

    def part(self, url: str, span: ByteRange) -> bytes:
        return self._fetch(lambda: self._web.part(url, span.offset, span.length))

    def _fetch(self, fetch: Callable[[], bytes]) -> bytes:
        """Try, then try again after each wait. A URL that does not exist fails at once."""
        for wait in RETRY_WAITS_S:
            try:
                return self._counted(fetch())
            except MissingError:
                raise
            except SourceError as error:
                log.warning("%s; trying again in %.0f s", error, wait)
                self._web.sleep(wait)
        return self._counted(fetch())

    def _counted(self, body: bytes) -> bytes:
        with self._counting:
            self._bytes += len(body)
        return body
