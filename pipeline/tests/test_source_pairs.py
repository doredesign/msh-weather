"""The pairs of the source scores at the stations (plan 13, stage B)."""

import datetime as dt

from pipeline.source_entries import DayNumbers, Entry, FreezingSeries, PlaceDay
from pipeline.source_pairs import (
    PairKey,
    Scored,
    Unscored,
    clean_readings,
    scored_window,
    source_names,
    station_pairs,
    wet_station_days,
)
from pipeline.source_score_settings import Gap, LeftOut, Question
from pipeline.source_truth import StationHours, Window

PACIFIC = dt.timezone(dt.timedelta(hours=-8))  # winter: Pacific Standard Time
DEC_16 = dt.date(2026, 12, 16)
DEC_17 = dt.date(2026, 12, 17)
MORNING = dt.datetime(2026, 12, 16, 4, 52, tzinfo=PACIFIC)
AFTERNOON = dt.datetime(2026, 12, 16, 14, 52, tzinfo=PACIFIC)
LATER = dt.datetime(2026, 12, 20, 12, tzinfo=dt.UTC)  # when the scores are made
NO_FREEZING = FreezingSeries((), {})


def midnight(date: dt.date) -> dt.datetime:
    return dt.datetime.combine(date, dt.time(0), PACIFIC).astimezone(dt.UTC)


def place_day(date: dt.date, today: dt.date, numbers: dict[str, DayNumbers]) -> PlaceDay:
    start = midnight(date)
    return PlaceDay(date, (date - today).days + 1, start, start + dt.timedelta(days=1), numbers)


def entry(
    refresh: dt.datetime,
    stations: dict[str, list[PlaceDay]] | None = None,
    parks: dict[str, list[PlaceDay]] | None = None,
) -> Entry:
    return Entry(
        refresh.astimezone(dt.UTC).isoformat(),
        refresh.astimezone(dt.UTC),
        refresh.astimezone(PACIFIC).date(),
        {key: tuple(days) for key, days in (stations or {}).items()},
        {key: tuple(days) for key, days in (parks or {}).items()},
        NO_FREEZING,
        (),
    )


def hours_from(first: dt.datetime, values: list[float]) -> dict[dt.datetime, float]:
    return {first + dt.timedelta(hours=index): value for index, value in enumerate(values)}


def june_lake() -> StationHours:
    """Dec 16 and 17 at June Lake, by the hour from midnight on Dec 16.

    Dec 16: 30 F at night, 36 F from 8 AM to 4 PM; 0.8 in fell, 0.2 in at
    2 AM and 0.6 in at 4 PM, half of each staying as water in the snow.
    Dec 17: 25 to 31 F and dry.
    """
    cold, warm = [30.0] * 8, [36.0] * 8
    temperatures = cold + warm + cold + [25.0] * 12 + [31.0] * 13
    precip = [38.1] * 2 + [38.3] * 14 + [38.9] * 33
    water = [4.0] * 2 + [4.1] * 14 + [4.4] * 33
    start = midnight(DEC_16)
    return StationHours(
        hours_from(start, temperatures), hours_from(start, precip), hours_from(start, water)
    )


GFS = DayNumbers(tmax_f=38, tmin_f=29, precip_in=1.0, snow_share=0.2)
NWS = DayNumbers(tmax_f=35, tmin_f=31, precip_in=0.5, snow_share=0.9)
MIDDLE = DayNumbers(tmax_f=36, tmin_f=30, precip_in=0.75, snow_share=None)
NUMBERS = {"gfs": GFS, "nws": NWS, "middle": MIDDLE}
READINGS = {"jl": june_lake()}


def pairs_of(
    entries: list[Entry], readings: dict[str, StationHours] | None = None
) -> dict[Question, tuple[list[Scored], list[Unscored]]]:
    found = READINGS if readings is None else readings
    tallies = station_pairs(entries, ["jl"], clean_readings(found), LATER)
    return {question: (tally.scored, tally.left_out) for question, tally in tallies.items()}


def by_source(scored: list[Scored]) -> dict[str, tuple[float, float]]:
    return {pair.key.source: (pair.ours, pair.actual) for pair in scored}


def test_each_sources_day_is_set_beside_what_the_station_measured() -> None:
    yesterday = entry(
        MORNING - dt.timedelta(days=1),
        {"jl": [place_day(DEC_16, dt.date(2026, 12, 15), NUMBERS)]},
    )
    found = pairs_of([yesterday])
    assert by_source(found[Question.HIGH][0]) == {
        "gfs": (38, 36),
        "nws": (35, 36),
        "middle": (36, 36),
    }
    assert by_source(found[Question.LOW][0]) == {
        "gfs": (29, 30),
        "nws": (31, 30),
        "middle": (30, 30),
    }
    assert by_source(found[Question.PRECIP][0]) == {
        "gfs": (1.0, 0.8),
        "nws": (0.5, 0.8),
        "middle": (0.75, 0.8),
    }
    # The whole day's water rose 0.4 in while 0.8 in fell. The middle forecast
    # has no share of snow, and is not a pair here.
    assert by_source(found[Question.RAIN_OR_SNOW][0]) == {"gfs": (0.2, 0.5), "nws": (0.9, 0.5)}
    assert found[Question.HIGH][0][0].key == PairKey("jl", DEC_16, yesterday.refresh_utc, "gfs", 2)
    assert found[Question.HIGH][0][0].miss == 2


def test_the_day_a_refresh_ran_on_counts_from_the_refreshs_hour() -> None:
    day = place_day(DEC_16, DEC_16, NUMBERS)
    assert scored_window(day, MORNING) == Window(
        dt.datetime(2026, 12, 16, 12, tzinfo=dt.UTC), dt.datetime(2026, 12, 17, 8, tzinfo=dt.UTC)
    )
    found = pairs_of([entry(MORNING, {"jl": [day]})])
    # From 4 AM: the 0.2 in before it is not this forecast's to answer for.
    assert by_source(found[Question.PRECIP][0])["gfs"] == (1.0, 0.6)
    assert found[Question.PRECIP][0][0].key.lead_day == 1
    # And a later day starts at its own midnight.
    tomorrow = place_day(DEC_17, DEC_16, NUMBERS)
    assert scored_window(tomorrow, MORNING).start == midnight(DEC_17)


def test_both_refreshes_of_a_day_make_their_own_pairs() -> None:
    day = place_day(DEC_16, DEC_16, {"gfs": GFS, "middle": MIDDLE})
    found = pairs_of([entry(MORNING, {"jl": [day]}), entry(AFTERNOON, {"jl": [day]})])
    highs = [(pair.key.refresh_utc, pair.ours, pair.actual) for pair in found[Question.HIGH][0]]
    assert highs == [
        ("2026-12-16T12:52:00+00:00", 38, 36),
        ("2026-12-16T12:52:00+00:00", 36, 36),
        # From 2 PM the warm hours left are 2 PM and 3 PM, then 30 F.
        ("2026-12-16T22:52:00+00:00", 38, 36),
        ("2026-12-16T22:52:00+00:00", 36, 36),
    ]


def test_a_day_not_yet_over_is_counted_as_not_due() -> None:
    days = [place_day(DEC_16, DEC_16, NUMBERS), place_day(DEC_17, DEC_16, NUMBERS)]
    # 2 AM Pacific on Dec 17: Dec 16 ended two hours ago, its readings may not be in.
    early = dt.datetime(2026, 12, 17, 10, tzinfo=dt.UTC)
    tallies = station_pairs([entry(MORNING, {"jl": days})], ["jl"], READINGS, early)
    assert tallies[Question.HIGH].not_due == 6
    assert tallies[Question.HIGH].scored == []
    # At 3 AM it is three hours over: Dec 16 is scored, Dec 17 waits.
    tallies = station_pairs(
        [entry(MORNING, {"jl": days})], ["jl"], READINGS, early + dt.timedelta(hours=1)
    )
    assert tallies[Question.HIGH].not_due == 3
    assert len(tallies[Question.HIGH].scored) == 3


def test_a_missing_forecast_is_a_gap_by_its_reason() -> None:
    hrrr_short = {"gfs": DayNumbers(None, 29, 1.0, None), "middle": MIDDLE}
    tallies = station_pairs(
        [entry(MORNING, {"jl": [place_day(DEC_16, DEC_16, hrrr_short)]})],
        ["jl", "sw"],
        READINGS,
        LATER,
    )
    high = tallies[Question.HIGH]
    # Swift Creek is not in the entry; ifs, aifs, hrrr and nws gave no day;
    # gfs gave a day with no high.
    assert dict(high.gaps) == {Gap.NO_PLACE: 1, Gap.NO_SOURCE: 4, Gap.NO_NUMBER: 1}
    assert [pair.key.source for pair in high.scored] == ["middle"]
    assert [pair.key.source for pair in tallies[Question.LOW].scored] == ["gfs", "middle"]
    # gfs gave precipitation without a share of snow.
    assert dict(tallies[Question.RAIN_OR_SNOW].gaps) == {
        Gap.NO_PLACE: 1,
        Gap.NO_SOURCE: 4,
        Gap.NO_NUMBER: 1,
    }


def test_a_measurement_turned_down_keeps_the_pair_with_its_reason() -> None:
    lean = june_lake()
    start = midnight(DEC_16)
    gone = {start + dt.timedelta(hours=hour) for hour in (10, 11, 12)}
    readings = StationHours(
        {hour: value for hour, value in lean.temperature_f.items() if hour not in gone},
        {hour: value for hour, value in lean.precip_total_in.items() if hour != start},
        lean.water_in,
    )
    days = {"jl": [place_day(DEC_16, dt.date(2026, 12, 15), {"gfs": GFS, "middle": MIDDLE})]}
    found = pairs_of([entry(MORNING - dt.timedelta(days=1), days)], {"jl": readings})
    assert found[Question.HIGH][0] == []
    assert [(pair.key.source, pair.reason) for pair in found[Question.HIGH][1]] == [
        ("gfs", LeftOut.LONG_GAP),
        ("middle", LeftOut.LONG_GAP),
    ]
    assert {pair.reason for pair in found[Question.PRECIP][1]} == {LeftOut.MISSING_READING}
    assert [(pair.key.source, pair.reason) for pair in found[Question.RAIN_OR_SNOW][1]] == [
        ("gfs", LeftOut.MISSING_READING)
    ]


def test_a_station_that_sent_nothing_leaves_every_pair_out() -> None:
    days = {"jl": [place_day(DEC_16, dt.date(2026, 12, 15), {"gfs": GFS, "middle": MIDDLE})]}
    found = pairs_of([entry(MORNING - dt.timedelta(days=1), days)], {})
    assert {pair.reason for pair in found[Question.LOW][1]} == {LeftOut.TOO_FEW_HOURS}
    assert {pair.reason for pair in found[Question.PRECIP][1]} == {LeftOut.MISSING_READING}


def test_a_spike_is_taken_out_before_the_high_is_read() -> None:
    spiked = june_lake()
    noon = midnight(DEC_16) + dt.timedelta(hours=12)
    readings = StationHours(
        {**spiked.temperature_f, noon: 70.0}, spiked.precip_total_in, spiked.water_in
    )
    days = {"jl": [place_day(DEC_16, dt.date(2026, 12, 15), {"middle": MIDDLE})]}
    found = pairs_of([entry(MORNING - dt.timedelta(days=1), days)], {"jl": readings})
    assert by_source(found[Question.HIGH][0]) == {"middle": (36, 36)}


def test_rain_or_snow_is_scored_on_wet_days_for_sources_that_forecast_some() -> None:
    dry_source = DayNumbers(tmax_f=38, tmin_f=29, precip_in=0.0, snow_share=0.0)
    days = [
        place_day(DEC_16, DEC_16, {"gfs": dry_source, "nws": NWS, "middle": MIDDLE}),
        place_day(DEC_17, DEC_16, {"gfs": GFS, "nws": NWS, "middle": MIDDLE}),
    ]
    tally = station_pairs([entry(MORNING, {"jl": days})], ["jl"], READINGS, LATER)[
        Question.RAIN_OR_SNOW
    ]
    # Dec 16 from 4 AM: 0.6 in fell and the water rose 0.3 in.
    assert [(pair.key.source, pair.ours, pair.actual) for pair in tally.scored] == [
        ("nws", 0.9, 0.5)
    ]
    # gfs forecast none on Dec 16, so it has no share to score.
    assert tally.gaps[Gap.SOURCE_DRY] == 1
    # Dec 17 was dry at the station: gfs and nws are not scored on it.
    assert tally.not_wet == 2


def test_a_source_the_entry_names_beyond_the_five_is_scored_after_them() -> None:
    assert source_names({"rrfs": 1, "gfs": 2, "middle": 3}) == [
        "gfs",
        "ifs",
        "aifs",
        "hrrr",
        "nws",
        "middle",
        "rrfs",
    ]
    days = {"jl": [place_day(DEC_16, DEC_16, {"rrfs": GFS, "middle": MIDDLE})]}
    found = pairs_of([entry(MORNING, days)])
    assert [pair.key.source for pair in found[Question.HIGH][0]] == ["middle", "rrfs"]


def test_wet_station_days_are_whole_days_counted_once() -> None:
    days = [place_day(DEC_16, DEC_16, NUMBERS), place_day(DEC_17, DEC_16, NUMBERS)]
    entries = [entry(MORNING, {"jl": days}), entry(AFTERNOON, {"jl": days})]
    # Dec 16 midnight to midnight: 0.8 in, half of it kept as water. Dec 17 was dry.
    assert wet_station_days(entries, READINGS, LATER) == {("jl", DEC_16): 0.5}
    # Before the day is over, nothing.
    during = dt.datetime(2026, 12, 16, 23, tzinfo=dt.UTC)
    assert wet_station_days(entries, READINGS, during) == {}
    assert wet_station_days(entries, {}, LATER) == {}
