#!/usr/bin/env python3
"""Checks scripts/msh-year.py's made-up days on a made-up slope, with no network.

A strip of ground rises from 1,000 m to 2,000 m. It is snow on day 0 and bare on day
20, and the snowline climbs straight up the slope between them, so the low end should
melt out early and the high end late. The real run reads Sentinel-2; these tests only
check the drawing rules.

Usage: pipeline/.venv/bin/python -I scripts/test_msh_year.py
"""

import importlib.util
import sys
from pathlib import Path

import numpy as np

SCRIPT = Path(__file__).with_name("msh-year.py")
spec = importlib.util.spec_from_file_location("msh_year", SCRIPT)
assert spec is not None and spec.loader is not None
year = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = year
spec.loader.exec_module(year)

SIZE = 101  # 10 m of height per column, finer than the fit's steps
LOW_M, HIGH_M = 1000.0, 2000.0
SNOW = np.array([250, 250, 250], dtype=np.uint8)
BARE = np.array([40, 90, 40], dtype=np.uint8)
GAP_DAYS = 20


def slope() -> np.ndarray:
    """Height rising west to east, the same down every column."""
    row = np.linspace(LOW_M, HIGH_M, SIZE, dtype=np.float32)
    return np.tile(row, (SIZE, 1))


def look(day: float, color: np.ndarray, snow: bool) -> "year.Look":
    found = year.Look.empty(SIZE)
    found.day[:] = day
    found.rgb[:] = color
    found.snow[:] = snow
    return found


def climbing_snowline() -> "year.SwitchDays":
    """Every side's snowline climbing from just under LOW_M on day 0 to just over HIGH_M on day GAP_DAYS."""
    days = np.arange(GAP_DAYS + 1)
    line = (LOW_M - 50) + (HIGH_M - LOW_M + 100) * days / GAP_DAYS
    return year.switch_days(np.tile(line, (len(year.Side), 1)))


def is_color(pixel: np.ndarray, color: np.ndarray) -> bool:
    return bool(np.abs(pixel.astype(int) - color.astype(int)).max() <= 1)


def test_the_snowline_fit_finds_the_height_that_splits_snow_from_bare() -> None:
    height = slope()
    bins = year.height_bins(height)
    seen = np.ones(height.shape, dtype=np.bool_)
    fitted = year.fit_snowline(bins, seen, height >= 1500.0)
    assert abs(fitted - 1500.0) <= year.SNOWLINE_STEP_M, fitted


def test_the_snowline_fit_shrugs_off_a_few_stray_pixels() -> None:
    height = slope()
    bins = year.height_bins(height)
    seen = np.ones(height.shape, dtype=np.bool_)
    snow = height >= 1500.0
    snow[0, 0] = True  # one bright rock low down
    fitted = year.fit_snowline(bins, seen, snow)
    assert abs(fitted - 1500.0) <= year.SNOWLINE_STEP_M, fitted


def test_low_ground_melts_out_before_high_ground() -> None:
    height = slope()
    side = np.zeros(height.shape, dtype=np.int8)
    bins = year.height_bins(height)
    before, after = look(0, SNOW, snow=True), look(GAP_DAYS, BARE, snow=False)
    switch = year.switch_day(before, after, side, bins, climbing_snowline())
    middle = year.frame_colors(GAP_DAYS / 2, before, after, year.Method.BLEND, switch)
    assert is_color(middle[0, 0], BARE), f"the low end should be bare by day 10: {middle[0, 0]}"
    assert is_color(middle[0, -1], SNOW), f"the high end should still be snow on day 10: {middle[0, -1]}"
    assert switch[0, 0] < switch[0, -1], (switch[0, 0], switch[0, -1])


def test_a_pixel_never_crossed_by_the_snowline_switches_midway() -> None:
    height = slope()
    side = np.zeros(height.shape, dtype=np.int8)
    bins = year.height_bins(height)
    flat_line = np.full((len(year.Side), GAP_DAYS + 1), 500.0)  # snow everywhere, all along
    before, after = look(0, SNOW, snow=True), look(GAP_DAYS, BARE, snow=False)
    switch = year.switch_day(before, after, side, bins, year.switch_days(flat_line))
    assert np.allclose(switch, GAP_DAYS / 2), switch


def test_a_day_with_a_clear_view_shows_exactly_what_was_seen() -> None:
    switch = np.full((SIZE, SIZE), GAP_DAYS / 2)
    for method in year.Method:
        seen = look(5, BARE, snow=False)
        shown = year.frame_colors(5, seen, seen, method, switch)
        assert all(is_color(pixel, BARE) for pixel in shown.reshape(-1, 3)), method


def test_views_that_agree_on_snow_fade_from_one_to_the_other() -> None:
    lit, shaded = np.array([250, 250, 250], np.uint8), np.array([150, 150, 170], np.uint8)
    before, after = look(0, lit, snow=True), look(GAP_DAYS, shaded, snow=True)
    switch = np.full((SIZE, SIZE), GAP_DAYS / 2)
    quarter = year.frame_colors(GAP_DAYS / 4, before, after, year.Method.BLEND, switch)
    expected = np.rint(lit * 0.75 + shaded * 0.25).astype(np.uint8)
    assert is_color(quarter[3, 3], expected), (quarter[3, 3], expected)


def test_hold_shows_the_last_clear_view_until_the_next() -> None:
    before, after = look(0, SNOW, snow=True), look(GAP_DAYS, BARE, snow=False)
    switch = np.full((SIZE, SIZE), 1.0)
    shown = year.frame_colors(GAP_DAYS - 1, before, after, year.Method.HOLD, switch)
    assert is_color(shown[0, 0], SNOW), shown[0, 0]


def test_ground_never_seen_is_gray_and_ground_seen_only_later_shows_that_view() -> None:
    never = year.Look.empty(SIZE)
    later = look(GAP_DAYS, BARE, snow=False)
    switch = np.full((SIZE, SIZE), 1.0)
    gray = year.frame_colors(3, never, never, year.Method.BLEND, switch)
    assert is_color(gray[0, 0], np.array(year.NO_DATA_GRAY, np.uint8)), gray[0, 0]
    early = year.frame_colors(3, never, later, year.Method.BLEND, switch)
    assert is_color(early[0, 0], BARE), early[0, 0]


def test_sides_follow_the_downhill_direction() -> None:
    rises_east = slope()  # downhill is west
    assert np.all(year.sides(rises_east, 10.0) == year.Side.WEST)
    rises_south = slope().T  # row 0 is north, so downhill is north
    assert np.all(year.sides(rises_south, 10.0) == year.Side.NORTH)
    assert np.all(year.sides(rises_south[::-1], 10.0) == year.Side.SOUTH)


def test_the_cloud_layer_address_matches_the_bucket_layout() -> None:
    """The address of a layer read from the public bucket on 2026-12-07."""
    found = year.cloud_href("S2B_10TES_20241031_0_L2A")
    assert found == "s3://sentinel-s2-l2a/tiles/10/T/ES/2024/10/31/0/qi/CLD_20m.jp2", found


def test_grow_reaches_exactly_the_radius() -> None:
    mask = np.zeros((SIZE, SIZE), dtype=np.bool_)
    mask[50, 50] = True
    grown = year.grow(mask, 3)
    assert grown[47:54, 47:54].all() and grown.sum() == 49, grown.sum()


def test_a_thin_cloud_on_one_pass_is_a_flicker_but_a_snowfall_that_stays_is_not() -> None:
    forest = np.full((1, 3), 30, dtype=np.int16)
    cloud = np.array([[200, 30, 31]], dtype=np.int16)
    found = year.flickers(cloud, forest, forest)
    assert found.tolist() == [[True, False, False]], found
    snowfall = np.full((1, 1), 240, dtype=np.int16)
    stays = year.flickers(snowfall, np.full((1, 1), 30, np.int16), np.full((1, 1), 235, np.int16))
    assert not stays.any(), "snow seen on the next pass too is real"


def test_a_cloud_shadow_on_snow_is_a_flicker() -> None:
    snow = np.full((1, 1), 240, dtype=np.int16)
    shadow = np.full((1, 1), 90, dtype=np.int16)
    assert year.flickers(shadow, snow, snow).all()


def test_a_pixel_with_no_view_on_one_side_is_never_a_flicker() -> None:
    none = np.full((1, 1), -1, dtype=np.int16)
    assert not year.flickers(np.full((1, 1), 200, np.int16), none, np.full((1, 1), 30, np.int16)).any()


def test_a_lone_speck_called_cloud_is_not_a_cloud_field_but_a_cloud_is() -> None:
    clear = np.ones((SIZE, SIZE), dtype=np.bool_)
    clear[50, 50] = False  # bright pumice called cloud
    clear[0:40, 0:40] = False  # a cloud
    fields = year.cloud_fields(clear)
    assert not fields[50, 50], "a lone speck should not grow a buffer"
    assert fields[20, 20] and fields[39, 39]


def test_display_colors_read_reflectance_without_the_offset() -> None:
    forest = np.array([[[140, 300, 200]]], dtype=np.uint16)  # reflectance 0.014 to 0.03
    shown = year.display_colors(forest)
    assert (shown > 30).all() and (shown < 90).all(), shown
    snow = year.display_colors(np.array([[[9000, 9000, 9000]]], dtype=np.uint16))
    assert (snow > 230).all() and (snow < 255).all(), snow


def test_a_veil_of_haze_brightens_the_ground_as_a_whole() -> None:
    ground = np.ones((300, 300), dtype=np.bool_)
    before = np.full((300, 300), 45, dtype=np.int16)
    hazy = np.full((300, 300), 70, dtype=np.int16)
    assert year.haze_step(hazy, before, ground) == 25
    assert year.haze_step(hazy, np.full((300, 300), -1, np.int16), ground) is None


def view(day: int, value: int, snow: bool) -> "year.DayView":
    import datetime as dt

    shape = (300, 300)
    return year.DayView(
        day=dt.date(2025, 9, 1) + dt.timedelta(days=day),
        rgb=np.full((*shape, 3), value, dtype=np.uint8),
        clear=np.ones(shape, dtype=np.bool_),
        snow=np.full(shape, snow),
    )


def test_a_hazy_day_is_dropped_but_a_snowy_low_ground_day_is_kept() -> None:
    low = np.full((300, 300), 800.0, dtype=np.float32)
    kept = year.drop_hazy_days([view(0, 45, False), view(1, 75, False), view(2, 46, False)], low)
    assert [v.day.day for v in kept] == [1, 3], [v.day for v in kept]
    # A snowfall reaching the low ground: the snow-free test has nothing to judge, and
    # the low snow keeps the day.
    snowy = year.drop_hazy_days([view(0, 45, False), view(1, 240, True)], low)
    assert len(snowy) == 2


def weather(days: int, sea_level_c: float, storms: dict[int, float]) -> "year.Weather":
    """A made-up year: the same temperature every day, and storms on the given days with these snow levels."""
    precip = np.zeros(days)
    sea_level = np.full(days, sea_level_c)
    for day, level_m in storms.items():
        precip[day] = 2.0
        sea_level[day] = year.SNOW_BELOW_C + year.LAPSE_C_PER_M * level_m
    return year.Weather(precip_in=precip, sea_level_c=sea_level)


def test_a_storm_drops_the_snowline_at_once() -> None:
    made_up = weather(10, 5.0, {4: 800.0})
    line = year.storm_path(1500.0, range(1, 10), made_up, made_up.storm(), made_up.snow_level_m(), 0.0)
    assert np.allclose(line[:3], 1500.0), line
    assert abs(line[3] - 800.0) < 1e-6, line  # day 4
    assert np.allclose(line[3:], 800.0), "with no melt it stays down"


def test_melt_lifts_the_snowline_to_meet_the_next_view() -> None:
    made_up = weather(21, 12.0, {})  # 12 C at sea level: freezing near 1,850 m
    line = year.storm_gap(1000.0, 1400.0, range(1, 21), made_up)
    assert abs(line[-1] - 1400.0) < 1.0, line[-1]
    assert np.all(np.diff(line) >= -1e-9), "with no storm the snowline only climbs"


def test_a_drop_the_records_missed_lands_on_the_wettest_day_not_spread_over_the_gap() -> None:
    made_up = weather(21, 5.0, {})
    made_up.precip_in[12] = 0.2  # rain the records saw, under STORM_PRECIP_IN
    line = year.storm_gap(1500.0, 900.0, range(1, 21), made_up)
    assert line[10] > 1400.0, f"the day before the wettest should still be high: {line[10]}"
    assert abs(line[11] - 900.0) < 50.0, f"the wettest day should drop it: {line[11]}"
    assert abs(line[-1] - 900.0) < 1.0


def test_awdb_daily_values_become_the_mountains_weather() -> None:
    import datetime as dt
    import json

    stations = (
        year.Station("low", "Low", "1:WA:SNTL", 46.0, -122.0, 1000, "PQR/1,1", None),
        year.Station("high", "High", "2:WA:SNTL", 46.0, -122.0, 4000, "PQR/1,1", None),
    )

    def element(code: str, values: list[float | None]) -> dict:
        return {
            "stationElement": {"elementCode": code},
            "values": [
                {"date": f"2024-10-0{day + 1}", "value": value} for day, value in enumerate(values) if value is not None
            ],
        }

    body = json.dumps([
        {"stationTriplet": "1:WA:SNTL", "data": [element("PRCP", [0.0, 1.0, 0.0]), element("TAVG", [50.0, 40.0, None])]},
        {"stationTriplet": "2:WA:SNTL", "data": [element("PRCP", [0.0, 0.5, None]), element("TAVG", [41.0, 32.0, 30.0])]},
    ]).encode()
    found = year.parse_weather(body, stations, dt.date(2024, 10, 1), 3)
    assert np.allclose(found.precip_in, [0.0, 0.75, 0.0]), found.precip_in
    assert found.storm().tolist() == [False, True, False]
    low_c = (40.0 - 32) * 5 / 9 + year.LAPSE_C_PER_M * 1000 * year.METERS_PER_FOOT
    high_c = (32.0 - 32) * 5 / 9 + year.LAPSE_C_PER_M * 4000 * year.METERS_PER_FOOT
    assert abs(found.sea_level_c[1] - (low_c + high_c) / 2) < 1e-6, found.sea_level_c


def test_a_storm_between_two_bare_views_whitens_open_ground_but_not_forest() -> None:
    height = slope()
    side = np.zeros(height.shape, dtype=np.int8)
    bins = year.height_bins(height)
    lines = np.full((len(year.Side), GAP_DAYS + 1), 2500.0)
    lines[:, 8:12] = 1200.0  # a storm on day 8 snows down to 1,200 m, melted off by day 12
    before, after = look(0, BARE, snow=False), look(GAP_DAYS, BARE, snow=False)
    snowy = year.Remembered.empty(SIZE)
    snowy.rgb[:] = SNOW
    snowy.has[:, : SIZE // 2] = True  # the west half is open ground seen snowy once; the rest is forest
    bare = year.Remembered.empty(SIZE)
    shown = year.with_storm_events(BARE_FRAME.copy(), 9, before, after, lines, side, bins, snowy, bare)
    high_open, high_forest = shown[0, SIZE // 2 - 1], shown[0, -1]
    low = shown[0, 0]  # 1,000 m: under the storm's snow level
    assert is_color(high_open, SNOW), high_open
    assert is_color(high_forest, BARE), "forest never seen snowy stays as it is"
    assert is_color(low, BARE), low
    later = year.with_storm_events(BARE_FRAME.copy(), 14, before, after, lines, side, bins, snowy, bare)
    assert is_color(later[0, SIZE // 2 - 1], BARE), "melted off again"


BARE_FRAME = np.tile(BARE, (SIZE, SIZE, 1))


def test_in_the_storms_version_snow_lands_at_once_with_no_see_through_ring() -> None:
    before, after = look(0, BARE, snow=False), look(GAP_DAYS, SNOW, snow=True)
    switch = np.full((SIZE, SIZE), 8.0)  # the storm's day
    on_the_day = year.frame_colors(8, before, after, year.Method.STORMS, switch)
    the_day_before = year.frame_colors(7, before, after, year.Method.STORMS, switch)
    assert is_color(on_the_day[0, 0], SNOW), on_the_day[0, 0]
    assert is_color(the_day_before[0, 0], BARE), the_day_before[0, 0]


def test_every_date_label_is_set_before_its_own_frame_is_drawn() -> None:
    """A label timed after its frame's timestamp shows on the next frame: two frames read Oct 16."""
    import datetime as dt
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "dates.txt"
        year.date_commands(dt.date(2024, 10, 1), [float(day) for day in range(48)], path)
        lines = path.read_text().splitlines()
    for number, line in enumerate(lines):
        at = float(line.split()[0])
        assert at <= number / year.FRAMES_PER_SECOND, f"frame {number}: label set at {at}, frame at {number / year.FRAMES_PER_SECOND}"
        assert number == 0 or at > (number - 1) / year.FRAMES_PER_SECOND, f"frame {number}: label lands on the frame before"


if __name__ == "__main__":
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"ok {test.__name__}")
    print(f"{len(tests)} passed", file=sys.stderr)
