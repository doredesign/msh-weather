import numpy as np
from numpy.typing import NDArray

from pipeline.satellite_composite import (
    NO_PASS,
    ColorBands,
    SceneLayers,
    add_pass,
    empty_composite,
    open_and_clear,
    reflectance,
    shown_colors,
    tone,
)
from pipeline.satellite_settings import NO_DATA_GRAY, SceneClass

SIZE = 4
CLOUD_HIGH_PROBABILITY = 9  # an L2A scene class the composite never takes
SNOW_DN = 9000  # digital number of fresh snow in the visible bands (0.8 reflectance)
SNOW_SWIR_DN = 1500  # dark in shortwave infrared: a snow index well above 0.4
CLOUD_SWIR_DN = 8000  # bright in shortwave infrared, as cloud is


def grid(value: int) -> NDArray[np.int32]:
    return np.full((SIZE, SIZE), value, dtype=np.int32)


def layers(scene: int, cloud: int = 0) -> SceneLayers:
    return SceneLayers(scene=grid(scene), cloud=grid(cloud))


def snow_bands(swir: int = SNOW_SWIR_DN) -> ColorBands:
    return ColorBands(red=grid(SNOW_DN), green=grid(SNOW_DN), blue=grid(SNOW_DN), swir=grid(swir))


def test_the_newest_clear_pass_wins_and_older_passes_fill_only_the_gaps() -> None:
    composite = empty_composite(SIZE)
    newest = layers(SceneClass.SNOW)
    newest.scene[:, :2] = CLOUD_HIGH_PROBABILITY  # the west half is cloud
    _ = add_pass(composite, 0, newest, snow_bands())
    _ = add_pass(composite, 1, layers(SceneClass.VEGETATION), snow_bands())
    assert np.equal(composite.pass_index[:, 2:], 0).all()
    assert np.equal(composite.pass_index[:, :2], 1).all()


def test_a_cloudy_pass_fills_nothing() -> None:
    composite = empty_composite(SIZE)
    filled = add_pass(composite, 0, layers(CLOUD_HIGH_PROBABILITY), snow_bands())
    assert not filled.any()
    assert np.equal(composite.pass_index, NO_PASS).all()


def test_high_cloud_probability_is_not_clear_even_when_the_class_says_snow() -> None:
    composite = empty_composite(SIZE)
    assert not open_and_clear(composite, layers(SceneClass.SNOW, cloud=31)).any()
    assert open_and_clear(composite, layers(SceneClass.SNOW, cloud=30)).all()


def test_snow_that_is_bright_in_shortwave_infrared_is_cloud() -> None:
    composite = empty_composite(SIZE)
    filled = add_pass(composite, 0, layers(SceneClass.SNOW), snow_bands(swir=CLOUD_SWIR_DN))
    assert not filled.any()


def test_the_snow_index_check_applies_only_to_snow_pixels() -> None:
    composite = empty_composite(SIZE)
    bright_rock = layers(SceneClass.NOT_VEGETATED)
    filled = add_pass(composite, 0, bright_rock, snow_bands(swir=CLOUD_SWIR_DN))
    assert filled.all()


def test_pixels_with_no_data_stay_open() -> None:
    composite = empty_composite(SIZE)
    bands = snow_bands()
    bands.blue[0, 0] = 0
    filled = add_pass(composite, 0, layers(SceneClass.SNOW), bands)
    assert not filled[0, 0]
    assert int(filled.sum()) == SIZE * SIZE - 1


def test_a_filled_pixel_is_not_open_to_older_passes() -> None:
    composite = empty_composite(SIZE)
    _ = add_pass(composite, 0, layers(SceneClass.SNOW), snow_bands())
    assert not open_and_clear(composite, layers(SceneClass.SNOW)).any()


def test_reflectance_and_tone() -> None:
    assert np.allclose(reflectance(np.array([0, 10000], dtype=np.int32)), [-0.1, 0.9])
    colors = tone(np.array([[-0.1, 0.0, 1.15, 2.0]], dtype=np.float32))
    assert colors.tolist() == [[0, 0, 255, 255]]


def test_snow_shows_near_white_and_never_clear_ground_shows_gray() -> None:
    composite = empty_composite(SIZE)
    half_cloud = layers(SceneClass.SNOW)
    half_cloud.scene[:2] = CLOUD_HIGH_PROBABILITY
    _ = add_pass(composite, 0, half_cloud, snow_bands())
    colors = shown_colors(composite)
    assert (colors[2:] > 200).all()
    assert np.equal(colors[:2], NO_DATA_GRAY).all()
