"""The ranged fetch in web.py, and the candidate step's retries and counting over it."""

import io
import logging
import urllib.error
import urllib.request
from email.message import Message

import pytest

from pipeline.candidate_index import ByteRange
from pipeline.candidate_settings import RETRY_WAITS_S
from pipeline.candidate_web import REAL_WEB, Downloads, Web
from pipeline.settings import USER_AGENT
from pipeline.web import MissingError, SourceError, fetch_bytes, fetch_range

URL = "https://example.org/file.grib2"


class Answer(io.BytesIO):
    """What urlopen hands back: a body with a status."""

    def __init__(self, body: bytes, status: int) -> None:
        super().__init__(body)
        self.status: int = status


def answer_with(
    monkeypatch: pytest.MonkeyPatch, body: bytes, status: int
) -> list[urllib.request.Request]:
    seen: list[urllib.request.Request] = []

    def fake_urlopen(request: urllib.request.Request, timeout: float) -> Answer:
        assert timeout > 0
        seen.append(request)
        return Answer(body, status)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return seen


def fail_with(monkeypatch: pytest.MonkeyPatch, status: int, reason: str) -> None:
    def failing_urlopen(request: urllib.request.Request, timeout: float) -> Answer:
        assert timeout > 0
        raise urllib.error.HTTPError(request.full_url, status, reason, Message(), None)

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)


def test_a_range_asks_for_its_bytes_with_the_site_user_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = answer_with(monkeypatch, b"GRIB7777", 206)
    assert fetch_range(URL, 100, 8) == b"GRIB7777"
    assert seen[0].get_header("Range") == "bytes=100-107"
    assert seen[0].get_header("User-agent") == USER_AGENT


def test_a_range_with_no_length_runs_to_the_end_of_the_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = answer_with(monkeypatch, b"the rest", 206)
    assert fetch_range(URL, 5000, None) == b"the rest"
    assert seen[0].get_header("Range") == "bytes=5000-"


def test_a_server_that_sends_the_whole_file_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _ = answer_with(monkeypatch, b"the whole file", 200)
    with pytest.raises(SourceError, match=r"file\.grib2: expected HTTP 206, got 200"):
        _ = fetch_range(URL, 100, 8)


def test_a_range_that_comes_back_short_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _ = answer_with(monkeypatch, b"GRIB", 206)
    with pytest.raises(SourceError, match=r"\(bytes=100-107\): asked for 8 bytes, got 4"):
        _ = fetch_range(URL, 100, 8)


def test_a_url_that_does_not_exist_is_told_apart_from_other_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fail_with(monkeypatch, 404, "Not Found")
    with pytest.raises(MissingError, match=r"Fetching https://example\.org/file\.grib2: HTTP"):
        _ = fetch_range(URL, 0, 8)
    with pytest.raises(MissingError, match="Not Found"):
        _ = fetch_bytes(URL)


def test_a_busy_server_is_a_source_error_that_is_not_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fail_with(monkeypatch, 503, "Slow Down")
    with pytest.raises(SourceError, match="Slow Down") as refused:
        _ = fetch_range(URL, 0, 8)
    assert not isinstance(refused.value, MissingError)


def test_a_connection_that_fails_names_the_url(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_urlopen(request: urllib.request.Request, timeout: float) -> Answer:
        raise urllib.error.URLError(f"no route to {request.full_url} in {timeout}")

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)
    with pytest.raises(SourceError, match=r"Fetching https://example\.org/file\.grib2"):
        _ = fetch_range(URL, 0, 8)


def test_only_https_ranges_are_fetched() -> None:
    with pytest.raises(SourceError, match="only https"):
        _ = fetch_range("http://example.org/file.grib2", 0, 8)


def test_the_real_web_is_the_two_fetches_in_web_py() -> None:
    assert REAL_WEB.whole is fetch_bytes
    assert REAL_WEB.part is fetch_range


class Flaky:
    """A server that fails a set number of times, then answers; it notes every wait."""

    def __init__(self, failures: int, error: SourceError) -> None:
        self.failures: int = failures
        self.error: SourceError = error
        self.asked: list[tuple[str, int | None, int | None]] = []
        self.waits: list[float] = []

    def whole(self, url: str) -> bytes:
        return self.part(url, None, None)

    def part(self, url: str, offset: int | None, length: int | None) -> bytes:
        self.asked.append((url, offset, length))
        if len(self.asked) <= self.failures:
            raise self.error
        return b"twelve bytes"

    def web(self) -> Web:
        return Web(whole=self.whole, part=self.part, sleep=self.waits.append)


def test_downloads_pass_a_range_through_and_count_what_came() -> None:
    server = Flaky(0, SourceError("unused"))
    downloads = Downloads(server.web())
    assert downloads.part(URL, ByteRange(40, 12)) == b"twelve bytes"
    assert downloads.whole(URL + ".idx") == b"twelve bytes"
    assert server.asked == [(URL, 40, 12), (URL + ".idx", None, None)]
    assert downloads.megabytes == pytest.approx(24 / 1_000_000)
    assert server.waits == []


def test_a_fetch_that_fails_is_tried_again_after_each_wait(
    caplog: pytest.LogCaptureFixture,
) -> None:
    server = Flaky(2, SourceError(f"Fetching {URL}: HTTP Error 503: Slow Down"))
    downloads = Downloads(server.web())
    with caplog.at_level(logging.WARNING):
        assert downloads.part(URL, ByteRange(0, None)) == b"twelve bytes"
    assert server.waits == list(RETRY_WAITS_S[:2])
    assert len(server.asked) == 3
    assert "HTTP Error 503: Slow Down; trying again in 2 s" in caplog.text


def test_a_fetch_that_keeps_failing_gives_up_after_the_last_wait() -> None:
    server = Flaky(99, SourceError(f"Fetching {URL}: timed out"))
    with pytest.raises(SourceError, match="timed out"):
        _ = Downloads(server.web()).whole(URL)
    assert server.waits == list(RETRY_WAITS_S)
    assert len(server.asked) == len(RETRY_WAITS_S) + 1


def test_a_url_that_does_not_exist_is_not_tried_again() -> None:
    server = Flaky(99, MissingError(f"Fetching {URL}: HTTP Error 404: Not Found"))
    downloads = Downloads(server.web())
    with pytest.raises(MissingError):
        _ = downloads.whole(URL)
    assert server.waits == []
    assert len(server.asked) == 1
    assert downloads.megabytes == 0
