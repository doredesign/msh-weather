import numpy as np
from numpy.typing import NDArray

def transform(
    src_crs: str, dst_crs: str, xs: NDArray[np.float64], ys: NDArray[np.float64]
) -> tuple[list[float], list[float]]: ...
