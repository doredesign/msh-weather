"""Decoding real GRIB messages.

The messages in fixtures/candidates/ are copies of a few of the small ones
inside fixtures/golden/forecast-responses.json.gz (NOMADS cut them to a box
around the mountain): two on the GFS's regular grid and four on the HRRR's
Lambert grid. The expected numbers were checked against forecast.py's own
bilinear_many and idw4 on the same messages, which agree to eleven decimals.
"""

import threading
from pathlib import Path

import pytest

from pipeline.candidate_grib import GribError, GribPlaces, check_frame
from pipeline.candidate_settings import GribUnits

FIXTURES = Path(__file__).parent / "fixtures" / "candidates"
JUNE_LAKE = (46.14778, -122.15413)
PEPPER_CREEK = (46.10242, -121.95555)
LONE_BUTTE = (46.0443, -121.859)


def message(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def test_a_regular_grid_is_read_between_the_four_corners_of_the_places_cell() -> None:
    read = GribPlaces([JUNE_LAKE]).read(message("gfs-box-orog.grib2.bin"), "gfs orog")
    # The GFS's ground at the corners of June Lake's quarter degree cell.
    south_west, south_east, north_west, north_east = (
        600.539375,
        811.579375,
        1001.179375,
        1011.899375,
    )
    north = (46.14778 - 46.0) / 0.25
    east = (237.84587 - 237.75) / 0.25
    south_side = south_west + east * (south_east - south_west)
    north_side = north_west + east * (north_east - north_west)
    assert read.units == GribUnits.METERS
    assert read.values == (pytest.approx(south_side + north * (north_side - south_side)),)


# The GFS's whole globe at 1 degree, longitudes 0 to 359, as AWS serves every
# grid. forecast.py's old reader folded them to -180 to 180 and read some other
# place without an error (plan 17).
def test_a_whole_globe_counted_0_to_360_is_read_at_the_right_place() -> None:
    read = GribPlaces([JUNE_LAKE]).read(message("gfs-1deg-whole-orog.grib2.bin"), "gfs orog")
    south_west, south_east = 226.30186279296876, 811.5818627929688  # 46 N, 123 W and 122 W
    north_west, north_east = 123.74186279296875, 774.1418627929688  # 47 N
    north, east = 46.14778 - 46, 123 - 122.15413
    south_side = south_west + east * (south_east - south_west)
    north_side = north_west + east * (north_east - north_west)
    assert read.values == (pytest.approx(south_side + north * (north_side - south_side)),)


def test_a_field_says_what_it_is() -> None:
    field = GribPlaces([JUNE_LAKE]).read_named(message("gfs-box-t850.grib2.bin"), "gfs t")
    assert (field.name, field.level_type, field.level) == ("t", "isobaricInhPa", 850)
    assert field.at_places.values == pytest.approx((271.818622,))


def test_every_place_is_read_from_one_decode_in_the_order_given() -> None:
    read = GribPlaces([JUNE_LAKE, PEPPER_CREEK, LONE_BUTTE]).read(
        message("gfs-box-t850.grib2.bin"), "gfs t"
    )
    assert read.units == GribUnits.KELVIN
    assert read.values == pytest.approx((271.818622, 271.608923, 271.569029))


def test_a_lambert_grid_is_read_from_the_four_nearest_points() -> None:
    places = GribPlaces([JUNE_LAKE, PEPPER_CREEK])
    ground = places.read(message("hrrr-box-orog.grib2.bin"), "hrrr orog")
    temperature = places.read(message("hrrr-box-2t.grib2.bin"), "hrrr 2t")
    assert ground.units == GribUnits.METERS
    assert ground.values == pytest.approx((1066.584206, 653.529155))
    assert temperature.values == pytest.approx((275.088637, 277.567940))


def test_the_units_are_the_messages_own() -> None:
    places = GribPlaces([JUNE_LAKE])
    assert places.read(message("hrrr-box-tp.grib2.bin"), "tp").units == GribUnits.KG_PER_M2
    assert places.read(message("hrrr-box-gh700.grib2.bin"), "gh").units == (
        GribUnits.GEOPOTENTIAL_METERS
    )


def test_one_reader_keeps_each_grids_points_apart() -> None:
    places = GribPlaces([JUNE_LAKE])
    first = places.read(message("hrrr-box-orog.grib2.bin"), "hrrr orog")
    other_grid = places.read(message("gfs-box-orog.grib2.bin"), "gfs orog")
    again = places.read(message("hrrr-box-orog.grib2.bin"), "hrrr orog")
    assert other_grid.values == (pytest.approx(872.886233),)
    assert again == first


def test_threads_reading_at_once_get_the_same_numbers() -> None:
    places = GribPlaces([JUNE_LAKE, PEPPER_CREEK])
    names = ["hrrr-box-orog.grib2.bin", "hrrr-box-2t.grib2.bin", "gfs-box-orog.grib2.bin"] * 4
    read: dict[int, tuple[float, ...]] = {}

    def read_one(index: int) -> None:
        read[index] = places.read(message(names[index]), names[index]).values

    threads = [threading.Thread(target=read_one, args=(index,)) for index in range(len(names))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert [read[index] for index in range(3)] * 4 == [read[index] for index in range(len(names))]


def test_a_place_off_the_grid_is_refused_naming_the_message() -> None:
    with pytest.raises(GribError, match=r"Decoding gfs orog: latitude 47\.2 is outside the grid"):
        _ = GribPlaces([(47.2, -122.0)]).read(message("gfs-box-orog.grib2.bin"), "gfs orog")


@pytest.mark.parametrize(
    ("damaged", "reason"),
    [
        pytest.param(b"", "not a GRIB message, it starts b''", id="empty"),
        pytest.param(
            b"<Error><Code>SlowDown</Code></Error>",
            "not a GRIB message, it starts b'<Error><'",
            id="an error page",
        ),
        pytest.param(
            message("gfs-box-orog.grib2.bin")[:100],
            "the message says it is 214 bytes and 100 came",
            id="cut short",
        ),
        pytest.param(
            message("gfs-box-orog.grib2.bin") + b"7777",
            "the message says it is 214 bytes and 218 came",
            id="too long",
        ),
        pytest.param(
            message("gfs-box-orog.grib2.bin")[:-4] + b"0000",
            "the message does not end with 7777",
            id="no end mark",
        ),
        pytest.param(
            b"GRIB\x00\x00\x00\x01" + bytes(8), "GRIB edition 1, expected 2", id="edition 1"
        ),
    ],
)
def test_bytes_that_are_not_one_whole_message_never_reach_the_decoder(
    damaged: bytes, reason: str
) -> None:
    with pytest.raises(GribError) as refused:
        check_frame(damaged, "https://example.org/file.grib2")
    assert str(refused.value) == f"Decoding https://example.org/file.grib2: {reason}"


def test_a_whole_message_passes_the_frame_check() -> None:
    whole = message("hrrr-box-2t.grib2.bin")
    check_frame(whole, "hrrr 2t")
    assert GribPlaces([JUNE_LAKE]).read(whole, "hrrr 2t").values == (pytest.approx(275.088637),)


def test_a_message_the_decoder_cannot_read_is_refused_naming_it() -> None:
    whole = message("gfs-box-orog.grib2.bin")
    scrambled = whole[:16] + bytes(len(whole) - 20) + whole[-4:]
    with pytest.raises(GribError, match=r"Decoding scrambled\.grib2: "):
        _ = GribPlaces([JUNE_LAKE]).read(scrambled, "scrambled.grib2")


def test_a_grid_this_step_does_not_read_is_refused_by_name() -> None:
    whole = message("gfs-box-orog.grib2.bin")
    # The grid section follows the 16 byte start and the identification
    # section; its template number (0, a regular grid) is at bytes 12 and 13.
    grid_section = 16 + int.from_bytes(whole[16:20], "big")
    gaussian = whole[: grid_section + 12] + (40).to_bytes(2, "big") + whole[grid_section + 14 :]
    with pytest.raises(GribError, match=r"Decoding gaussian: a regular_gg grid is not one this"):
        _ = GribPlaces([JUNE_LAKE]).read(gaussian, "gaussian")
