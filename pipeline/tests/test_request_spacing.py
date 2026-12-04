import pytest

from pipeline.request_spacing import RequestSpacing

PREFIX = "https://nomads.example/cgi-bin/filter_"
SPACING_S = 10.0


class FakeClock:
    def __init__(self) -> None:
        self.now: float = 100.0
        self.slept: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def make_spacing(clock: FakeClock) -> RequestSpacing:
    return RequestSpacing(PREFIX, SPACING_S, clock.time, clock.sleep)


def test_first_grib_filter_request_does_not_wait() -> None:
    clock = FakeClock()
    with make_spacing(clock).turn(f"{PREFIX}gfs_0p25.pl?file=a"):
        clock.now += 3.0
    assert clock.slept == []


def test_next_grib_filter_request_waits_ten_seconds_after_the_last_finished() -> None:
    clock = FakeClock()
    spacing = make_spacing(clock)
    with spacing.turn(f"{PREFIX}gfs_0p25.pl?file=a"):
        clock.now += 3.0
    clock.now += 4.0
    with spacing.turn(f"{PREFIX}hrrr_2d.pl?file=b"):
        pass
    assert clock.slept == [6.0]


def test_no_wait_when_the_spacing_has_already_passed() -> None:
    clock = FakeClock()
    spacing = make_spacing(clock)
    with spacing.turn(f"{PREFIX}a"):
        pass
    clock.now += 25.0
    with spacing.turn(f"{PREFIX}b"):
        pass
    assert clock.slept == []


def test_other_hosts_never_wait() -> None:
    clock = FakeClock()
    spacing = make_spacing(clock)
    with spacing.turn(f"{PREFIX}a"):
        pass
    with spacing.turn("https://data.ecmwf.int/forecasts/x.index"):
        pass
    assert clock.slept == []


def test_a_failed_request_still_counts_as_the_last_one() -> None:
    clock = FakeClock()
    spacing = make_spacing(clock)
    with pytest.raises(OSError, match="refused"), spacing.turn(f"{PREFIX}a"):
        raise OSError("refused")
    with spacing.turn(f"{PREFIX}b"):
        pass
    assert clock.slept == [SPACING_S]
