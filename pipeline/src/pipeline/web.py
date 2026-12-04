"""Plain HTTPS fetches with the site's User-Agent (docs/Data-sources.md)."""

import urllib.error
import urllib.request
from typing import TYPE_CHECKING, cast

from pipeline.settings import FETCH_TIMEOUT_S, USER_AGENT

if TYPE_CHECKING:
    from http.client import HTTPResponse

HTTPS_SCHEME = "https://"


class SourceError(Exception):
    """A written source could not be fetched or did not have the expected shape."""


def fetch_bytes(url: str) -> bytes:
    if not url.startswith(HTTPS_SCHEME):
        raise SourceError(f"Fetching {url}: only https URLs are fetched")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310 (https only, checked above)
    try:
        response = cast(
            "HTTPResponse",
            urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_S),  # noqa: S310 (https only, checked above)
        )
        with response:
            body = response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise SourceError(f"Fetching {url}: {error}") from error
    return body
