"""The only checked module that reads GRIB messages: pygrib (ecCodes) decodes here.

pygrib ships no type information; typings/pygrib/ declares the calls made
here, and every value read is a plain float before it leaves.

A message is one field over a whole grid, about 0.3 to 4 MB. It is decoded
once and read at every place; the grid's weights (candidate_grid.py) are
worked out the first time a grid is seen and kept, so a run of fifty fields
on one grid finds its points once.
"""

import threading
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pygrib

from pipeline.candidate_grid import (
    Floats,
    GridError,
    GridWeights,
    LatLon,
    nearest_weights,
    regular_weights,
    values_at,
)
from pipeline.candidate_settings import GridType

# A GRIB edition 2 message: "GRIB", two reserved bytes, the discipline, the
# edition, its whole length as 8 bytes, the sections, then "7777".
GRIB_START = b"GRIB"
GRIB_END = b"7777"
GRIB_EDITION = 2
EDITION_BYTE = 7
LENGTH_BYTES = slice(8, 16)
HEADER_BYTES = 16

type GridKey = tuple[str, tuple[int, ...], float, float]


class GribError(Exception):
    """A GRIB message could not be read at the places asked for."""


@dataclass(frozen=True)
class PlaceValues:
    """One field at each place, in the message's own units. NaN where the field has no value."""

    units: str
    values: tuple[float, ...]


@dataclass(frozen=True)
class NamedField:
    """A field with the names its message gives it, as ecCodes reads them."""

    name: str  # shortName: "gh", "t", "10u", "tp"
    level_type: str  # typeOfLevel: "isobaricInhPa", "heightAboveGround", "surface"
    level: int
    steps: str  # stepRange, in hours: "24" at a time, "18-24" for an amount over hours
    at_places: PlaceValues


def check_frame(message: bytes, where: str) -> None:
    """Refuse bytes that are not one whole GRIB edition 2 message.

    ecCodes ends the process on empty bytes, so nothing reaches it unchecked.
    """
    if len(message) < HEADER_BYTES or not message.startswith(GRIB_START):
        raise GribError(f"Decoding {where}: not a GRIB message, it starts {message[:8]!r}")
    if message[EDITION_BYTE] != GRIB_EDITION:
        raise GribError(f"Decoding {where}: GRIB edition {message[EDITION_BYTE]}, expected 2")
    declared = int.from_bytes(message[LENGTH_BYTES], "big")
    if declared != len(message):
        raise GribError(
            f"Decoding {where}: the message says it is {declared} bytes and {len(message)} came"
        )
    if not message.endswith(GRIB_END):
        raise GribError(f"Decoding {where}: the message does not end with {GRIB_END.decode()}")


class GribPlaces:
    """Reads GRIB messages at a fixed list of places.

    Safe to share between download threads: decoding takes turns, since
    ecCodes is not known to be safe to call from two threads at once.
    """

    def __init__(self, places: Sequence[LatLon]) -> None:
        self._places: tuple[LatLon, ...] = tuple(places)
        self._weights: dict[GridKey, GridWeights] = {}
        self._turn: threading.Lock = threading.Lock()

    def read(self, message: bytes, where: str) -> PlaceValues:
        """The message's field at each place; `where` names the message in an error."""
        return self.read_named(message, where).at_places

    def read_named(self, message: bytes, where: str) -> NamedField:
        """The same, with what the message says the field is."""
        check_frame(message, where)
        with self._turn:
            try:
                decoded = pygrib.fromstring(message)
                field: Floats = np.ma.filled(decoded.values, np.nan)
                weights = self._grid_weights(decoded, field.shape)
                return NamedField(
                    name=decoded.shortName,
                    level_type=decoded.typeOfLevel,
                    level=decoded.level,
                    steps=str(decoded.stepRange),
                    at_places=PlaceValues(decoded.units, values_at(field, weights)),
                )
            except (RuntimeError, GridError) as error:
                raise GribError(f"Decoding {where}: {error}") from error

    def _grid_weights(self, decoded: pygrib.gribmessage, shape: tuple[int, ...]) -> GridWeights:
        key: GridKey = (
            decoded.gridType,
            shape,
            decoded.latitudeOfFirstGridPointInDegrees,
            decoded.longitudeOfFirstGridPointInDegrees,
        )
        if key not in self._weights:
            self._weights[key] = self._new_weights(decoded)
        return self._weights[key]

    def _new_weights(self, decoded: pygrib.gribmessage) -> GridWeights:
        # The grid is checked before its points are asked for: on a grid this
        # step does not read, ecCodes can take minutes to work them out.
        if decoded.gridType not in set(GridType):
            raise GridError(f"a {decoded.gridType} grid is not one this step reads")
        lats, lons = decoded.latlons()
        if decoded.gridType == GridType.REGULAR:
            return regular_weights(lats[:, 0], lons[0, :], self._places)
        return nearest_weights(lats, lons, self._places)
