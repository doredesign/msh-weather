"""The top-down photo the 3D view lays on the terrain (plan 03).

Pure numpy. The composite's colors, as they lie on the grid, cut to a circle
around the grid's middle (MOUNTAIN_CENTER, which grid_frame centers on) and
transparent outside it, at the grid's own size and smaller for phones.
"""

from typing import cast

import numpy as np
from numpy.typing import NDArray

from pipeline.satellite_composite import Colors
from pipeline.satellite_render import ALPHA_OPAQUE

type Rgba = NDArray[np.uint8]

ALPHA_CLEAR = 0


def cut_to_circle(colors: Colors, radius_cells: float) -> Rgba:
    """RGBA: the grid's colors where a cell's middle lies within the circle.

    Elsewhere clear and black, so no ground outside the circle is published.
    """
    size, width, _ = cast("tuple[int, int, int]", colors.shape)
    if size != width:
        raise ValueError(f"Cutting the map: the grid is {size} by {width}, expected a square")
    if radius_cells * 2 > size:
        raise ValueError(f"Cutting the map: a {radius_cells} cell radius runs off a {size} grid")
    offsets = np.arange(size) + 0.5 - size / 2
    inside = np.hypot(offsets[np.newaxis, :], offsets[:, np.newaxis]) <= radius_cells
    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    rgba[inside, :3] = colors[inside]
    rgba[..., 3] = np.where(inside, ALPHA_OPAQUE, ALPHA_CLEAR)
    return rgba


def shrink(rgba: Rgba, factor: int) -> Rgba:
    """Each factor by factor block averaged into one pixel.

    Colors are weighted by their opacity, so clear ground outside the circle
    adds no color to the pixels along its edge; the edge's opacity averages.
    """
    size, width, _ = cast("tuple[int, int, int]", rgba.shape)
    if size % factor or width % factor:
        raise ValueError(f"Shrinking the map: {width} by {size} does not divide by {factor}")
    blocks = rgba.astype(np.float64).reshape(size // factor, factor, width // factor, factor, 4)
    alpha = blocks[..., 3:]
    weight = alpha.sum(axis=(1, 3))
    color = (blocks[..., :3] * alpha).sum(axis=(1, 3)) / np.maximum(weight, 1.0)
    shrunk = np.concatenate([color, weight / (factor * factor)], axis=-1)
    return np.round(shrunk).astype(np.uint8)


def map_images(colors: Colors, radius_cells: float, factors: tuple[int, ...]) -> list[Rgba]:
    """The cut photo once for each factor: 1 is the grid's own size, 2 half of it across."""
    full = cut_to_circle(colors, radius_cells)
    return [shrink(full, factor) for factor in factors]
