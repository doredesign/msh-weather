"""A mountain with no SNOTEL station at all (Mount Shasta, plan 08 stage E).

Its refresh must ask NRCS AWDB and NOAA NOHRSC nothing: AWDB answers a request
for no stations with HTTP 400, which before this fix stopped the forecast log
from being written (so the run's sanity check failed on a missing log) and
logged "AWDB failed" on every run, then asked NOHRSC for a month of files to
find no readings in them.
"""

import datetime as dt

import pytest

from pipeline import forecast_fetch, forecast_log, snow_history, update_fetch

TODAY = dt.date(2026, 12, 7)
NOW = dt.datetime(2026, 12, 7, 20, 0, tzinfo=dt.UTC)
HISTORY_DAYS = 30


def test_no_stations_reads_no_snow_and_asks_no_one(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[str] = []

    def no_network(url: str, timeout: float = 0) -> str:
        asked.append(url)
        raise AssertionError(f"asked {url} for a mountain with no stations (timeout {timeout})")

    monkeypatch.setattr(update_fetch, "get", no_network)
    readings = snow_history.read_snow([], NOW, TODAY, HISTORY_DAYS)
    assert asked == []
    assert readings == snow_history.SnowReadings(history={}, latest={})


def test_no_stations_gives_the_forecast_log_no_observations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[str] = []

    def no_network(url: str, *_args: object, **_kwargs: object) -> bytes:
        asked.append(url)
        raise AssertionError(f"asked {url} for a mountain with no stations")

    monkeypatch.setattr(forecast_fetch, "get", no_network)
    assert forecast_log.fetch_snotel([], TODAY) == {}
    assert asked == []
