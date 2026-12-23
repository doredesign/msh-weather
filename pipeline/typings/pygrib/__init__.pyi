# Type information for the parts of pygrib the pipeline uses. pygrib ships
# none, so without this every value it returns is unknown to basedpyright.
# Only what src/pipeline/candidate_grib.py and its tests call is declared;
# extend it when they call something new. Checked against pygrib 2.1.8.
# (src/pipeline/forecast.py also reads GRIB files, but the type checker skips
# it: see pyproject.toml.)

import numpy as np
from numpy.typing import NDArray

class gribmessage:  # noqa: N801 (pygrib's own name)
    # A message's keys read as attributes, under ecCodes' own names.
    @property
    def gridType(self) -> str: ...  # noqa: N802 (ecCodes' own name)
    @property
    def units(self) -> str: ...
    @property
    def shortName(self) -> str: ...  # noqa: N802 (ecCodes' own name)
    @property
    def typeOfLevel(self) -> str: ...  # noqa: N802 (ecCodes' own name)
    @property
    def level(self) -> int: ...
    # "24", or "18-24" for an amount over hours.
    @property
    def stepRange(self) -> str: ...  # noqa: N802 (ecCodes' own name)
    @property
    def latitudeOfFirstGridPointInDegrees(self) -> float: ...  # noqa: N802 (ecCodes' own name)
    @property
    def longitudeOfFirstGridPointInDegrees(self) -> float: ...  # noqa: N802 (ecCodes' own name)
    # A masked array when the message has a bitmap of missing points.
    @property
    def values(self) -> NDArray[np.float64]: ...
    # Every point's latitude and longitude, each shaped like `values`.
    def latlons(self) -> tuple[NDArray[np.float64], NDArray[np.float64]]: ...

# Raises RuntimeError on bytes ecCodes cannot read, and ends the process
# (a segmentation fault) on empty bytes.
def fromstring(gribstring: bytes) -> gribmessage: ...
