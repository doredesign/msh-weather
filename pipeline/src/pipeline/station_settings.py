"""Every setting of the SNOTEL station readings (plan 14): one home, imported everywhere.

The fetch (station_readings.py) and the published stations part
(stations_part.py). The page's own copy of the part's field names is the
contract, src/lib/contractStations.ts.
"""

import datetime as dt
from enum import StrEnum

# --- NRCS AWDB (docs/Data-sources.md) ----------------------------------------

# The data endpoint of the NRCS AWDB REST API, the same service update.py reads.
AWDB_DATA_URL = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"

# AWDB gives an hourly reading's time in the station's local standard time with
# no offset. For every station in Washington and Oregon that is Pacific
# Standard Time, UTC-8, all year (update.py reads it the same way). A mountain
# in another time zone needs its stations' own offset before it is fetched.
AWDB_STANDARD_TIME = dt.timezone(dt.timedelta(hours=-8), "PST")
# How AWDB writes a day and an hour, in a request and in its answer.
AWDB_DAY_FORMAT = "%Y-%m-%d"
AWDB_HOUR_FORMAT = "%Y-%m-%d %H:%M"


class Duration(StrEnum):
    """AWDB's name for how often a value is kept."""

    DAILY = "DAILY"
    HOURLY = "HOURLY"


class Element(StrEnum):
    """AWDB's element codes for what a SNOTEL station records. Inches, or degrees F."""

    DEPTH = "SNWD"  # snow depth
    WATER = "WTEQ"  # the water in the snow (snow water equivalent)
    PRECIP_TOTAL = "PREC"  # precipitation, a running total since Oct 1
    HIGH = "TMAX"  # the day's highest air temperature (daily only)
    LOW = "TMIN"  # the day's lowest air temperature (daily only)
    TEMP = "TOBS"  # the air temperature at the reading (hourly)


class AwdbParam(StrEnum):
    """The data endpoint's query parameters."""

    STATION_TRIPLETS = "stationTriplets"
    ELEMENTS = "elements"
    DURATION = "duration"
    BEGIN_DATE = "beginDate"
    END_DATE = "endDate"


class AwdbField(StrEnum):
    """The fields of the data endpoint's answer that the fetch reads."""

    STATION_TRIPLET = "stationTriplet"
    DATA = "data"
    STATION_ELEMENT = "stationElement"
    ELEMENT_CODE = "elementCode"
    VALUES = "values"
    DATE = "date"
    VALUE = "value"


# The service answers 403 or 502 now and then and is fine a moment later
# (seen 2026-12-20). A step asks this many times in all, this long apart, and
# leaves the same gap between its own requests.
AWDB_TRIES = 3
AWDB_RETRY_WAIT_S = 20.0
AWDB_REQUEST_GAP_S = 20.0

# --- The stations part (plan 14, decision 2) ---------------------------------

# The hourly readings reach this many days back from the refresh.
HOURLY_DAYS = 14


class StationsField(StrEnum):
    """The part's field names, as msh-stations writes them."""

    DAILY_FROM = "daily_from"
    HOURLY_FROM_UTC = "hourly_from_utc"
    STATIONS = "stations"
    NAME = "name"
    ELEV = "elev"
    TRIPLET = "triplet"
    LAT = "lat"
    LON = "lon"
    DAILY = "daily"
    HOURLY = "hourly"


class ReadingField(StrEnum):
    """The lists of readings under a station's `daily` and `hourly`."""

    DEPTH = "depth"
    WATER = "water"
    PRECIP_TOTAL = "precip_total"
    HIGH = "high"
    LOW = "low"
    TEMP = "temp"


# Which AWDB element fills each list, in the order the part writes them.
DAILY_READINGS: dict[ReadingField, Element] = {
    ReadingField.DEPTH: Element.DEPTH,
    ReadingField.WATER: Element.WATER,
    ReadingField.PRECIP_TOTAL: Element.PRECIP_TOTAL,
    ReadingField.HIGH: Element.HIGH,
    ReadingField.LOW: Element.LOW,
}
HOURLY_READINGS: dict[ReadingField, Element] = {
    ReadingField.DEPTH: Element.DEPTH,
    ReadingField.WATER: Element.WATER,
    ReadingField.PRECIP_TOTAL: Element.PRECIP_TOTAL,
    ReadingField.TEMP: Element.TEMP,
}
