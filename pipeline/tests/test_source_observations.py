"""What Peter saw falling, beside what each source's day said (plan 13, stage B)."""

import datetime as dt

import pytest

from pipeline.json_shape import ShapeError
from pipeline.mountain_read import config_path, read_mountain
from pipeline.source_entries import DayNumbers, Entry, FreezingSeries, PlaceDay
from pipeline.source_observations import observation_rows, read_seen, said_type
from pipeline.source_score_settings import PrecipType

ST_HELENS = read_mountain(config_path("mt-st-helens"))
PACIFIC = dt.timezone(dt.timedelta(hours=-8))  # winter: Pacific Standard Time
DEC_16 = dt.date(2026, 12, 16)
DEC_17 = dt.date(2026, 12, 17)
MORNING = dt.datetime(2026, 12, 16, 4, 52, tzinfo=PACIFIC)
AFTERNOON = dt.datetime(2026, 12, 16, 14, 52, tzinfo=PACIFIC)
GFS = DayNumbers(tmax_f=38, tmin_f=29, precip_in=1.0, snow_share=0.2)
NWS = DayNumbers(tmax_f=35, tmin_f=31, precip_in=0.5, snow_share=0.9)
MIDDLE = DayNumbers(tmax_f=36, tmin_f=30, precip_in=0.75, snow_share=None)

type Json = dict[str, object]


def place_day(date: dt.date, today: dt.date, numbers: dict[str, DayNumbers]) -> PlaceDay:
    start = dt.datetime.combine(date, dt.time(0), PACIFIC).astimezone(dt.UTC)
    return PlaceDay(date, (date - today).days + 1, start, start + dt.timedelta(days=1), numbers)


def entry(refresh: dt.datetime, parks: dict[str, list[PlaceDay]] | None = None) -> Entry:
    in_utc = refresh.astimezone(dt.UTC)
    today = refresh.astimezone(PACIFIC).date()
    days = {key: tuple(found) for key, found in (parks or {}).items()}
    return Entry(in_utc.isoformat(), in_utc, today, {}, days, FreezingSeries((), {}), ())


def observations(**changes: object) -> Json:
    seen: Json = {
        "date": "2026-12-16",
        "time": "12:00",
        "place": "marble",
        "snow_depth_in": 6,
        "falling": "snow",
    }
    return {"observations": [{**seen, **changes}]}


@pytest.mark.parametrize(
    ("numbers", "said"),
    [
        (DayNumbers(None, None, 1.0, 0.75), PrecipType.SNOW),
        (DayNumbers(None, None, 1.0, 0.74), PrecipType.MIX),
        (DayNumbers(None, None, 1.0, 0.26), PrecipType.MIX),
        (DayNumbers(None, None, 1.0, 0.25), PrecipType.RAIN),
        (DayNumbers(None, None, 0.0, 0.0), PrecipType.NONE),
        (DayNumbers(None, None, None, 0.9), None),
        (DayNumbers(None, None, 1.0, None), None),
    ],
)
def test_a_sources_day_is_named_by_the_pages_own_thresholds(
    numbers: DayNumbers, said: PrecipType | None
) -> None:
    assert said_type(numbers) == said


def test_what_peter_saw_is_listed_beside_each_earlier_refreshs_sources() -> None:
    (seen,) = read_seen(observations(), ST_HELENS)
    assert (seen.park, seen.date, seen.time, seen.falling) == ("marble", DEC_16, "12:00", "snow")
    assert seen.moment == dt.datetime(2026, 12, 16, 20, tzinfo=dt.UTC)
    numbers = {"gfs": GFS, "nws": NWS, "hrrr": DayNumbers(34, 30, None, None), "middle": MIDDLE}
    yesterday = MORNING - dt.timedelta(days=1)
    entries = [
        entry(yesterday, parks={"marble": [place_day(DEC_16, dt.date(2026, 12, 15), numbers)]}),
        entry(MORNING, parks={"marble": [place_day(DEC_16, DEC_16, numbers)]}),
        # A refresh after he looked, one without the sno-park and one without the day.
        entry(AFTERNOON, parks={"marble": [place_day(DEC_16, DEC_16, numbers)]}),
        entry(MORNING + dt.timedelta(minutes=1)),
        entry(
            MORNING + dt.timedelta(minutes=2),
            parks={"marble": [place_day(DEC_17, DEC_16, numbers)]},
        ),
    ]
    assert observation_rows([seen], entries) == [
        {
            "date": "2026-12-16",
            "time": "12:00",
            "place": "marble",
            "falling": "snow",
            "said": [
                {
                    "refresh_utc": "2026-12-15T12:52:00+00:00",
                    "lead_day": 2,
                    "sources": {"gfs": "rain", "nws": "snow"},
                },
                {
                    "refresh_utc": "2026-12-16T12:52:00+00:00",
                    "lead_day": 1,
                    "sources": {"gfs": "rain", "nws": "snow"},
                },
            ],
        }
    ]


def test_an_observation_no_entry_covers_is_listed_with_nothing_said() -> None:
    rows = observation_rows(read_seen(observations(), ST_HELENS), [])
    assert [row["said"] for row in rows] == [[]]


def test_an_observation_that_does_not_say_what_fell_is_passed_over() -> None:
    depth_only: Json = {
        "observations": [
            {"date": "2026-12-16", "time": "12:00", "place": "marble", "snow_depth_in": 6}
        ]
    }
    assert read_seen(depth_only, ST_HELENS) == []


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"falling": "sleet"}, "'sleet' is not one of"),
        ({"falling": 1}, "expected a string"),
        ({"place": "paradise"}, "'paradise' is not one of"),
        ({"date": "Dec 16"}, "'Dec 16' is not a date"),
        ({"time": "noon"}, "'noon' is not a time like 12:00"),
    ],
)
def test_an_observation_of_the_wrong_shape_is_refused(changes: Json, reason: str) -> None:
    with pytest.raises(ShapeError, match=reason):
        _ = read_seen(observations(**changes), ST_HELENS)
