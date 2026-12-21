"""The Salem weather balloon's freezing level, read from api.weather.gov (plan 13).

The one measurement of the free air near the mountain: where the balloon
crossed freezing on its way up, twice a day. It is 156 km from the summit, in
the Willamette Valley, so it checks the sources' freezing level, not the
mountain's weather. The coded line and where its definition comes from are in
balloon_settings.py. The fetch and the clock are passed in.
"""

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass

from pipeline.balloon_settings import (
    BALLOON_LOOKBACK_HOURS,
    BALLOON_PRODUCT_TYPE,
    BALLOON_STATION,
    BELOW_FREEZING,
    FEET_PER_HEIGHT_UNIT,
    FLIGHT_MAX_HOURS_FROM_ISSUE,
    FLIGHT_TIME_FORMAT,
    HEIGHT_DIGITS,
    LIST_GRAPH,
    MAX_CODED_LEVELS,
    PRODUCT_ID,
    PRODUCT_ISSUED,
    PRODUCT_LIST_URL,
    PRODUCT_TEXT,
    PRODUCT_URL,
    RADAT_LEVELS,
    RADAT_LINE,
)
from pipeline.json_shape import (
    JsonObject,
    ShapeError,
    as_list,
    as_object,
    as_str,
    field,
    parse_json,
)
from pipeline.source_log_settings import FlightField

NEARBY_DAYS = (-1, 0, 1)


@dataclass(frozen=True)
class Product:
    """One FZL product in api.weather.gov's list."""

    id: str
    issued: dt.datetime


def decode_radat(group: str, where: str) -> list[int]:
    """The heights in ft at which the balloon crossed freezing, lowest first.

    Empty when the whole flight was below freezing. Raises ShapeError on a
    group the code in balloon_settings.py does not cover.
    """
    if group == BELOW_FREEZING:
        return []
    found = RADAT_LEVELS.fullmatch(group)
    if found is None:
        raise ShapeError(f"{where}: {group!r} is not a RADAT group (humidity, then heights)")
    digits = found.group("heights")
    heights = [
        int(digits[start : start + HEIGHT_DIGITS]) * FEET_PER_HEIGHT_UNIT
        for start in range(0, len(digits), HEIGHT_DIGITS)
    ]
    wants_letter = len(heights) > 1
    if (found.group("which") is not None) != wants_letter:
        expected = "there" if wants_letter else "absent"
        levels = f"codes {len(heights)} freezing levels"
        raise ShapeError(f"{where}: {group!r} {levels}, so its letter must be {expected}")
    if found.group("more") is not None and len(heights) < MAX_CODED_LEVELS:
        raise ShapeError(
            f"{where}: {group!r} counts more crossings than the {len(heights)} it codes"
        )
    return sorted(heights)


def flight_time(clock: str, issued: dt.datetime, where: str) -> dt.datetime:
    """The flight's nominal time: the line's hour and minute on the day nearest the issue."""
    try:
        at = dt.datetime.strptime(clock, FLIGHT_TIME_FORMAT).replace(tzinfo=dt.UTC).timetz()
    except ValueError as error:
        raise ShapeError(f"{where}: {clock!r} is not a time of day ({error})") from error
    nearby = [
        dt.datetime.combine(issued.date() + dt.timedelta(days=days), at) for days in NEARBY_DAYS
    ]
    nearest = min(nearby, key=lambda moment: abs(moment - issued))
    if abs(nearest - issued) > dt.timedelta(hours=FLIGHT_MAX_HOURS_FROM_ISSUE):
        limit = f"more than {FLIGHT_MAX_HOURS_FROM_ISSUE} h from its product's issue"
        raise ShapeError(f"{where}: a flight at {clock} UTC is {limit} at {issued.isoformat()}")
    return nearest


def read_flight(text: str, product: Product, where: str) -> tuple[dt.datetime, JsonObject]:
    """One product's flight: its time, and the flight as the source log keeps it."""
    lines = list(RADAT_LINE.finditer(text))
    if len(lines) != 1:
        raise ShapeError(f"{where}: expected one RADAT line, found {len(lines)} in {text!r}")
    found = lines[0]
    if found.group("station") != BALLOON_STATION:
        raise ShapeError(
            f"{where}: the RADAT line is for {found.group('station')}, not {BALLOON_STATION}"
        )
    group = found.group("group")
    at = flight_time(found.group("time"), product.issued, where)
    return at, {
        FlightField.STATION: BALLOON_STATION,
        FlightField.TIME_UTC: at.isoformat(),
        FlightField.PRODUCT_ID: product.id,
        FlightField.FREEZING_LEVELS_FT: decode_radat(group, where),
        FlightField.RADAT: group,
    }


def listed_products(listing: object, where: str) -> list[Product]:
    """The products api.weather.gov lists, in the order they were issued."""
    graph = as_list(field(as_object(listing, where), LIST_GRAPH, where), f"{where} {LIST_GRAPH}")
    products: list[Product] = []
    for index, item in enumerate(graph):
        here = f"{where} {LIST_GRAPH}[{index}]"
        entry = as_object(item, here)
        issued_text = as_str(field(entry, PRODUCT_ISSUED, here), f"{here}.{PRODUCT_ISSUED}")
        try:
            issued = dt.datetime.fromisoformat(issued_text)
        except ValueError as error:
            raise ShapeError(f"{here}: {issued_text!r} is not a time ({error})") from error
        if issued.tzinfo is None:
            raise ShapeError(f"{here}: {issued_text!r} has no time zone")
        products.append(
            Product(as_str(field(entry, PRODUCT_ID, here), f"{here}.{PRODUCT_ID}"), issued)
        )
    return sorted(products, key=lambda product: (product.issued, product.id))


def recent_flights(fetch: Callable[[str], bytes], now: dt.datetime) -> list[JsonObject]:
    """Each Salem flight of the last BALLOON_LOOKBACK_HOURS, oldest first, keyed by FlightField.

    A flight sent twice (the office follows each product with a correction a
    minute later) is kept once, from the product issued last. Raises
    SourceError when a fetch fails and ShapeError, naming the URL, when a
    reply or a RADAT line is not what the code describes.
    """
    earliest = now - dt.timedelta(hours=BALLOON_LOOKBACK_HOURS)
    list_url = PRODUCT_LIST_URL.format(type=BALLOON_PRODUCT_TYPE, station=BALLOON_STATION)
    flights: dict[dt.datetime, JsonObject] = {}
    for product in listed_products(parse_json(fetch(list_url), list_url), list_url):
        if product.issued < earliest:
            continue
        url = PRODUCT_URL.format(id=product.id)
        reply = as_object(parse_json(fetch(url), url), url)
        text = as_str(field(reply, PRODUCT_TEXT, url), f"{url} {PRODUCT_TEXT}")
        at, flight = read_flight(text, product, url)
        if at >= earliest:
            flights[at] = flight
    return [flights[at] for at in sorted(flights)]
