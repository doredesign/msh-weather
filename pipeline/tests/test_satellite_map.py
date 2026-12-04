import numpy as np
import pytest
from numpy.typing import NDArray

from pipeline.satellite_map import cut_to_circle, map_images, shrink

# An 8 by 8 grid; each cell's red is its column, green its row, blue 200.
SIZE = 8
RADIUS_CELLS = 3.0


def colors() -> NDArray[np.uint8]:
    rows, cols = np.meshgrid(np.arange(SIZE), np.arange(SIZE), indexing="ij")
    return np.stack([cols, rows, np.full((SIZE, SIZE), 200)], axis=-1).astype(np.uint8)


def test_the_circle_keeps_the_middle_and_clears_the_corners() -> None:
    rgba = cut_to_circle(colors(), RADIUS_CELLS)
    alpha = rgba[..., 3]
    assert rgba.shape == (SIZE, SIZE, 4)
    # Cell middles sit 0.5, 1.5, 2.5 and 3.5 cells from the grid's middle.
    assert alpha[3, 3] == 255
    assert alpha[3, 1] == 255  # 2.5 across, 0.5 down: 2.55 cells out
    assert alpha[3, 0] == 0  # 3.5 across: off the circle
    assert alpha[0, 0] == 0
    assert alpha[7, 7] == 0
    assert np.array_equal(alpha, alpha.T)  # round, not lopsided
    assert np.array_equal(alpha, alpha[::-1, ::-1])


def test_the_circle_keeps_each_cells_own_color_and_nothing_outside() -> None:
    rgba = cut_to_circle(colors(), RADIUS_CELLS)
    inside = np.equal(rgba[..., 3], 255)
    assert np.array_equal(rgba[inside, :3], colors()[inside])
    assert np.equal(rgba[~inside], 0).all()


def test_a_circle_wider_than_the_grid_fails_loudly() -> None:
    with pytest.raises(ValueError, match="runs off a 8 grid"):
        _ = cut_to_circle(colors(), SIZE)


def test_a_grid_that_is_not_square_fails_loudly() -> None:
    with pytest.raises(ValueError, match="expected a square"):
        _ = cut_to_circle(colors()[:4], RADIUS_CELLS)


def test_half_size_averages_each_block_of_four() -> None:
    small = shrink(cut_to_circle(colors(), RADIUS_CELLS), 2)
    assert small.shape == (SIZE // 2, SIZE // 2, 4)
    # The block at rows 2 and 3, columns 2 and 3 is all inside the circle.
    assert np.array_equal(small[1, 1, :], [round(2.5), round(2.5), 200, 255])
    # The corner blocks are outside it.
    assert small[0, 0, 3] == 0


def test_clear_cells_add_no_color_along_the_edge() -> None:
    rgba = np.zeros((2, 2, 4), dtype=np.uint8)
    rgba[0, 0] = (100, 100, 100, 255)
    rgba[1, 1, :3] = 250  # a color under a clear cell
    small = shrink(rgba, 2)
    assert np.array_equal(small[0, 0, :], [100, 100, 100, round(255 / 4)])


def test_a_size_that_does_not_divide_fails_loudly() -> None:
    with pytest.raises(ValueError, match="does not divide by 3"):
        _ = shrink(cut_to_circle(colors(), RADIUS_CELLS), 3)


def test_one_photo_per_width_asked_for() -> None:
    full, half = map_images(colors(), RADIUS_CELLS, (1, 2))
    assert full.shape == (SIZE, SIZE, 4)
    assert half.shape == (SIZE // 2, SIZE // 2, 4)
    assert np.array_equal(full, cut_to_circle(colors(), RADIUS_CELLS))
