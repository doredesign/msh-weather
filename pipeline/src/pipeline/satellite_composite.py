"""The most recent clear view of every pixel, from passes taken newest first.

Pure numpy. Each pass fills only the pixels no newer pass has filled, and only
where it saw clear ground: the scene classification says vegetation, bare
ground, water or snow, the cloud probability is low, and "snow" passes the
snow index check (in shortwave infrared snow is dark and cloud is bright).
"""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from pipeline.satellite_settings import (
    CLEAR_CLASSES,
    CLOUD_PROBABILITY_MAX,
    NO_DATA_GRAY,
    REFLECTANCE_OFFSET,
    REFLECTANCE_SCALE,
    SNOW_INDEX_MIN,
    TONE_GAMMA,
    TONE_WHITE,
    SceneClass,
)

type Grid = NDArray[np.int32]
type Mask = NDArray[np.bool_]
type Reflectance = NDArray[np.float32]
type Colors = NDArray[np.uint8]

# The pass index of a pixel no pass has seen clear.
NO_PASS = -1
CHANNEL_AXIS = -1


@dataclass(frozen=True)
class SceneLayers:
    """A pass's scene classification and cloud probability, on the grid."""

    scene: Grid
    cloud: Grid


@dataclass(frozen=True)
class ColorBands:
    """A pass's red, green, blue and shortwave infrared, as L2A digital numbers."""

    red: Grid
    green: Grid
    blue: Grid
    swir: Grid


@dataclass(frozen=True)
class Composite:
    """Each pixel's color and the index of the pass it came from (NO_PASS if none)."""

    rgb: Colors
    pass_index: Grid


def empty_composite(size: int) -> Composite:
    return Composite(
        rgb=np.zeros((size, size, 3), dtype=np.uint8),
        pass_index=np.full((size, size), NO_PASS, dtype=np.int32),
    )


def reflectance(digital_number: Grid) -> Reflectance:
    """Surface reflectance; no data (0) comes out at REFLECTANCE_OFFSET."""
    return (digital_number * REFLECTANCE_SCALE + REFLECTANCE_OFFSET).astype(np.float32)


def tone(rgb_reflectance: Reflectance) -> Colors:
    """Reflectance to display color: a gamma curve with headroom so snow keeps its texture."""
    scaled = np.clip(rgb_reflectance / TONE_WHITE, 0.0, 1.0) ** (1.0 / TONE_GAMMA)
    return (scaled * 255).astype(np.uint8)


def open_and_clear(composite: Composite, layers: SceneLayers) -> Mask:
    """Pixels no newer pass filled that this pass's classification calls clear.

    Checked before the color bands are read, so a cloudy pass costs two reads, not six.
    """
    clear_class = np.isin(layers.scene, CLEAR_CLASSES)
    low_cloud = layers.cloud <= CLOUD_PROBABILITY_MAX
    return clear_class & low_cloud & np.equal(composite.pass_index, NO_PASS)


def add_pass(
    composite: Composite, pass_number: int, layers: SceneLayers, bands: ColorBands
) -> Mask:
    """Fill the open, clear pixels whose colors hold up, marking them with pass_number.

    Returns the pixels filled.
    """
    wanted = open_and_clear(composite, layers)
    red, green, blue, swir = (
        reflectance(band) for band in (bands.red, bands.green, bands.blue, bands.swir)
    )
    snow_index = (green - swir) / np.maximum(green + swir, 1e-3)
    cloud_called_snow = np.equal(layers.scene, SceneClass.SNOW) & (snow_index < SNOW_INDEX_MIN)
    has_data = (red > REFLECTANCE_OFFSET) & (green > REFLECTANCE_OFFSET)
    has_data &= blue > REFLECTANCE_OFFSET
    fill = wanted & has_data & ~cloud_called_snow
    composite.rgb[fill] = tone(np.stack([red, green, blue], axis=CHANNEL_AXIS))[fill]
    composite.pass_index[fill] = pass_number
    return fill


def shown_colors(composite: Composite) -> Colors:
    """The composite's colors, with ground no pass saw clear in NO_DATA_GRAY."""
    rgb = composite.rgb.copy()
    rgb[np.equal(composite.pass_index, NO_PASS)] = NO_DATA_GRAY
    return rgb
