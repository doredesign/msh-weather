"""The sno-park update's fetches, as text, with the site's User-Agent (update.py).

Every module of the update fetches through `get` here, read as
`update_fetch.get` at call time, so the tests replace the network in one place.
"""

import urllib.request
from typing import TYPE_CHECKING, cast

from pipeline.settings import USER_AGENT

if TYPE_CHECKING:
    from http.client import HTTPResponse

UA = {"User-Agent": USER_AGENT}
FETCH_TIMEOUT_S = 40
TEXT_ENCODING = "utf-8"
TEXT_ERRORS = "replace"


def get(url: str, timeout: float = FETCH_TIMEOUT_S) -> str:
    req = urllib.request.Request(url, headers=UA)  # noqa: S310 (fixed https addresses)
    response = cast("HTTPResponse", urllib.request.urlopen(req, timeout=timeout))  # noqa: S310 (fixed https addresses)
    with response:
        return response.read().decode(TEXT_ENCODING, TEXT_ERRORS)
