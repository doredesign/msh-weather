"""NRCS down in one step of a refresh: the steps after it do not ask again (ADR-0036)."""

import sys
import time
import urllib.error
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from pipeline import forecast, stations_part, update
from pipeline.nrcs_outage import ask_unless_down
from pipeline.web import SourceError

URL = "https://example.test/data"


def no_wait(_seconds: float) -> None:
    pass


@dataclass
class DownNrcs:
    """An NRCS that times out on every request, and counts them."""

    asked: list[str] = field(default_factory=list)

    def __call__(self, url: str) -> bytes:
        self.asked.append(url)
        raise SourceError(f"Fetching {url}: <urlopen error timed out>")


def test_one_step_finding_nrcs_down_spares_every_later_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marker = tmp_path / "nrcs-down.txt"
    nrcs = DownNrcs()

    def get(url: str, **_options: float) -> str:
        nrcs.asked.append(url)
        raise urllib.error.URLError(TimeoutError("timed out"))

    monkeypatch.setattr(time, "sleep", no_wait)
    monkeypatch.setattr(update, "get", get)
    with pytest.raises(SourceError, match="timed out"):
        _ = forecast.nrcs_fetch(marker, nrcs)(URL)
    assert nrcs.asked == [URL] * 3

    argv = ["msh-update", "--out", str(tmp_path / "data.json"), "--nrcs-down", str(marker)]
    monkeypatch.setattr(sys, "argv", argv)
    assert update.main() == 1
    stations_argv = [str(tmp_path), "--nrcs-down", str(marker)]
    assert stations_part.main(stations_argv, fetch=nrcs, sleep=no_wait) == 1
    assert len(nrcs.asked) == 3


def test_a_skipped_step_says_why_nrcs_was_not_asked(tmp_path: Path) -> None:
    marker = tmp_path / "nrcs-down.txt"
    nrcs = DownNrcs()
    with pytest.raises(SourceError, match="timed out"):
        _ = ask_unless_down(nrcs, marker)(URL)
    with pytest.raises(SourceError, match=r"(?s)not asked.*earlier in this refresh.*timed out"):
        _ = ask_unless_down(nrcs, marker)(URL)
    assert len(nrcs.asked) == 1


def test_an_answer_leaves_no_mark(tmp_path: Path) -> None:
    marker = tmp_path / "nrcs-down.txt"
    assert ask_unless_down(lambda _: b"[]", marker)(URL) == b"[]"
    assert not marker.exists()


def test_with_no_marker_every_step_asks_for_itself() -> None:
    nrcs = DownNrcs()
    for _ in range(2):
        with pytest.raises(SourceError, match="timed out"):
            _ = ask_unless_down(nrcs, None)(URL)
    assert len(nrcs.asked) == 2
