# Type information for the parts of rasterio the pipeline uses. rasterio ships
# none, so without this every value it returns is unknown to basedpyright.
# Only what src/pipeline/satellite_files.py and its tests call is declared;
# extend it when they call something new. Checked against rasterio 1.5.2.
# Values the pipeline only passes back to rasterio (a CRS, an affine
# transform) are declared as `object`.

from pathlib import Path
from types import TracebackType
from typing import Self

import numpy as np
from numpy.typing import NDArray
from rasterio.coords import BoundingBox
from rasterio.enums import Resampling
from rasterio.errors import RasterioIOError as RasterioIOError
from rasterio.windows import Window

class Dataset:
    @property
    def crs(self) -> object: ...
    @property
    def transform(self) -> object: ...
    @property
    def bounds(self) -> BoundingBox: ...
    def read(
        self,
        indexes: int,
        *,
        window: Window | None = None,
        out_shape: tuple[int, int] | None = None,
        resampling: Resampling = ...,
        boundless: bool = False,
        fill_value: float | None = None,
    ) -> NDArray[np.generic]: ...
    def write(self, arr: NDArray[np.generic], indexes: int | None = None) -> None: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

class Env:
    def __init__(self, **options: str) -> None: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

def open(  # noqa: A001 (rasterio's own name)
    fp: str | Path,
    mode: str = "r",
    *,
    driver: str | None = None,
    width: int | None = None,
    height: int | None = None,
    count: int | None = None,
    crs: str | None = None,
    transform: object = None,
    dtype: str | None = None,
    **creation_options: str | int,
) -> Dataset: ...
