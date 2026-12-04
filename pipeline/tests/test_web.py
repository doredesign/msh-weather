import io
import urllib.error
import urllib.request

import pytest

from pipeline.settings import USER_AGENT
from pipeline.web import SourceError, fetch_bytes

URL = "https://example.org/page"


def test_fetch_sends_the_site_user_agent_and_returns_the_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[urllib.request.Request] = []

    def fake_urlopen(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        assert timeout > 0
        seen.append(request)
        return io.BytesIO(b"hello")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert fetch_bytes(URL) == b"hello"
    assert seen[0].get_header("User-agent") == USER_AGENT


def test_fetch_failure_names_the_url(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_urlopen(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        raise urllib.error.URLError(f"no route to {request.full_url} in {timeout}")

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)
    with pytest.raises(SourceError, match=r"Fetching https://example\.org/page"):
        _ = fetch_bytes(URL)


def test_only_https_is_fetched() -> None:
    with pytest.raises(SourceError, match="only https"):
        _ = fetch_bytes("file:///etc/passwd")
