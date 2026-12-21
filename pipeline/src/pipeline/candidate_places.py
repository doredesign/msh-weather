"""The places the candidate inputs are read at: every SNOTEL station and every sno-park.

The same places, under the same keys, as forecast.py's rows.json: a station
at its own latitude and longitude, a sno-park at its point's.
"""

from dataclasses import dataclass

from pipeline.mountain import Mountain


@dataclass(frozen=True)
class Place:
    key: str
    lat: float
    lon: float
    nws_grid: str  # the NWS grid cell of its forecast, "PQR/136,128"


def places_of(mountain: Mountain) -> tuple[Place, ...]:
    points = {point.key: point for point in mountain.points}
    stations = [
        Place(station.key, station.lat, station.lon, station.nws_grid)
        for station in mountain.stations
    ]
    parks = [
        Place(park.key, points[park.point].lat, points[park.point].lon, points[park.point].nws_grid)
        for park in mountain.parks
    ]
    return (*stations, *parks)
