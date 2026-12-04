"""One request at a time to a host that asks for a wait between fetches.

NOMADS asks scripts to wait 10 seconds between grib filter fetches. forecast.py
downloads GFS and HRRR files from several threads at once, so the wait has to
be shared: each request under the prefix takes the turn, waits until the
spacing has passed since the previous one finished, runs, and records when it
finished. Requests to any other URL pass straight through.
"""

import threading
from collections.abc import Callable, Generator
from contextlib import contextmanager


class RequestSpacing:
    def __init__(
        self,
        url_prefix: str,
        spacing_s: float,
        clock: Callable[[], float],
        sleep: Callable[[float], None],
    ) -> None:
        self._url_prefix: str = url_prefix
        self._spacing_s: float = spacing_s
        self._clock: Callable[[], float] = clock
        self._sleep: Callable[[float], None] = sleep
        self._lock: threading.Lock = threading.Lock()
        self._last_finished: float | None = None

    @contextmanager
    def turn(self, url: str) -> Generator[None]:
        if not url.startswith(self._url_prefix):
            yield
            return
        with self._lock:
            if self._last_finished is not None:
                wait_s = self._last_finished + self._spacing_s - self._clock()
                if wait_s > 0:
                    self._sleep(wait_s)
            try:
                yield
            finally:
                self._last_finished = self._clock()
