"""Plain HTTPS fetches with the site's User-Agent (docs/Data-sources.md)."""

import urllib.error
import urllib.request
from collections.abc import Mapping
from http import HTTPStatus
from typing import TYPE_CHECKING, cast

from pipeline.settings import FETCH_TIMEOUT_S, USER_AGENT

if TYPE_CHECKING:
    from http.client import HTTPResponse

HTTPS_SCHEME = "https://"
RANGE_HEADER = "Range"


class SourceError(Exception):
    """A written source could not be fetched or did not have the expected shape."""


class MissingError(SourceError):
    """The server answered that the URL does not exist (HTTP 404)."""


def fetch_bytes(url: str) -> bytes:
    return _read(url, {}, None)


def fetch_range(url: str, offset: int, length: int | None) -> bytes:
    """`length` bytes of a file from `offset`, or all from `offset` on when `length` is None.

    Refuses an answer that is not the part asked for, so a server that ignores
    the range never has its whole file read.
    """
    last = "" if length is None else str(offset + length - 1)
    span = f"bytes={offset}-{last}"
    body = _read(url, {RANGE_HEADER: span}, HTTPStatus.PARTIAL_CONTENT)
    if length is not None and len(body) != length:
        raise SourceError(f"Fetching {url} ({span}): asked for {length} bytes, got {len(body)}")
    return body


def _read(url: str, headers: Mapping[str, str], expected_status: HTTPStatus | None) -> bytes:
    if not url.startswith(HTTPS_SCHEME):
        raise SourceError(f"Fetching {url}: only https URLs are fetched")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})  # noqa: S310 (https only, checked above)
    try:
        response = cast(
            "HTTPResponse",
            urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_S),  # noqa: S310 (https only, checked above)
        )
        with response:
            if expected_status is not None:
                _check_status(url, response.status, expected_status)
            body = response.read()
    except urllib.error.HTTPError as error:
        if error.code == HTTPStatus.NOT_FOUND:
            raise MissingError(f"Fetching {url}: {error}") from error
        raise SourceError(f"Fetching {url}: {error}") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise SourceError(f"Fetching {url}: {error}") from error
    return body


def _check_status(url: str, status: int, expected: HTTPStatus) -> None:
    if status != expected:
        raise SourceError(f"Fetching {url}: expected HTTP {expected.value}, got {status}")
