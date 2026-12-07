"""Fetching for the setup script: the site's User-Agent, a gap per host, retries, and a cache.

No name, address or account goes with any request: only USER_AGENT, the
site's own.
"""

import hashlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

USER_AGENT = "msh-weather (+https://msh-weather.nodecreek.com)"
POLITE_GAP_S = 1.0  # at least this long between two requests to the same host
FETCH_TRIES = 3
FETCH_RETRY_S = 5
FETCH_TIMEOUT_S = 90
# A 10 m elevation grid is tens of megabytes, which the service takes a while to cut.
LARGE_FETCH_TIMEOUT_S = 300
HTTP_SERVER_ERROR = 500

type Fetch = Callable[[str], bytes]


def log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", file=sys.stderr)


def fixture_name(url: str) -> str:
    """The file a recorded response is saved under: host, then a hash of the URL."""
    host = urllib.parse.urlsplit(url).hostname or "unknown"
    return f"{host}-{hashlib.sha1(url.encode()).hexdigest()[:12]}.txt"


def polite_fetcher(record: Path | None = None, timeout_s: float = FETCH_TIMEOUT_S) -> Fetch:
    """A fetch with the site's User-Agent, a gap per host, retries on server errors."""
    last_at: dict[str, float] = {}

    def fetch(url: str) -> bytes:
        host = urllib.parse.urlsplit(url).hostname or ""
        wait = POLITE_GAP_S - (time.monotonic() - last_at.get(host, -POLITE_GAP_S))
        if wait > 0:
            time.sleep(wait)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(1, FETCH_TRIES + 1):
            try:
                with urllib.request.urlopen(request, timeout=timeout_s) as response:
                    body = response.read()
                break
            except urllib.error.HTTPError as error:
                last_at[host] = time.monotonic()
                if error.code < HTTP_SERVER_ERROR or attempt == FETCH_TRIES:
                    raise
                log(f"{host} answered {error.code}; retrying in {FETCH_RETRY_S} s")
                time.sleep(FETCH_RETRY_S)
        last_at[host] = time.monotonic()
        if record is not None:
            record.mkdir(parents=True, exist_ok=True)
            (record / fixture_name(url)).write_bytes(body)
        return body

    return fetch


def cached(fetch: Fetch, folder: Path | None) -> Fetch:
    """fetch, but answered from folder when the same URL was fetched into it before."""
    if folder is None:
        return fetch

    def from_cache(url: str) -> bytes:
        path = folder / fixture_name(url)
        if path.exists():
            return path.read_bytes()
        body = fetch(url)
        folder.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        return body

    return from_cache
