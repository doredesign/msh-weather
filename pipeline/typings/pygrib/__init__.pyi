# Type information for the parts of pygrib the pipeline uses. pygrib ships
# none, so without this every value it returns is unknown to basedpyright.
# Only what src/pipeline/grib_read.py calls is declared; extend it when it
# calls something new. Checked against pygrib 2.1.8, where a message's keys
# are read as attributes as well as by name.

from collections.abc import Iterator

import numpy as np
from numpy.typing import NDArray

class gribmessage:  # noqa: N801 (pygrib's own name)
    typeOfLevel: str  # noqa: N815 (pygrib's own name)
    shortName: str  # noqa: N815 (pygrib's own name)
    level: int
    stepRange: str | int  # noqa: N815 (pygrib's own name)
    units: str
    @property
    def values(self) -> NDArray[np.float64]: ...
    def latlons(self) -> tuple[NDArray[np.float64], NDArray[np.float64]]: ...
    def __getitem__(self, key: str) -> int | float | str: ...

class open:  # noqa: N801, A001 (pygrib's own name)
    def __init__(self, filename: str) -> None: ...
    def __iter__(self) -> Iterator[gribmessage]: ...
    def __next__(self) -> gribmessage: ...

def fromstring(string: bytes) -> gribmessage: ...
