"""The page's own words and links for one mountain, the config's "page" block (plan 08).

The pipeline does not use these; it checks them, as the site does
(src/lib/mountainConfigPage.ts), so a config the site would refuse is refused
here too. What a rule can work out from the rest of the config (the page's
title, each station's "used for" line, the view's compass words) is not
written here; only what no rule gives.
"""

from dataclasses import dataclass
from enum import StrEnum

from pipeline.json_shape import JsonObject, ShapeError, as_int, as_list, as_object, as_str, field
from pipeline.mountain_fields import (
    Key,
    int_at,
    number_at,
    object_at,
    objects_at,
    one_of,
    optional_str_at,
    str_at,
)


class RouteLayer(StrEnum):
    """The 3D view's route layers, as the setup scripts write them into routes.json."""

    CLIMBING = "climbing"
    LOOWIT = "loowit"
    ROADS = "roads"
    TRAILS = "trails"


@dataclass(frozen=True)
class RouteLayerText:
    """How the 3D view's routes list names a layer this mountain has."""

    layer: RouteLayer
    name: str
    note: str


@dataclass(frozen=True)
class PageLink:
    """A link under "Other sources worth checking"; park is a sno-park's key or None."""

    title: str
    url: str
    park: str | None


@dataclass(frozen=True)
class PageCopy:
    """The page's words and links that no rule over the rest of the config gives.

    coarse_model_ft is how low the coarse models smooth the mountain, or None
    where it has not been looked up; calibration_credit and about_estimate
    (sno-park key to paragraph) are shown only for fitted estimates.
    """

    aim_height_m: int  # the 3D view circles and aims at this height over the center
    opening_closer: float  # the 3D view opens this share of the still's distance away
    station_order: tuple[str, ...]
    nwac_weather_line: str | None  # None where NWAC's forecast does not cover the mountain
    reports_intro: str
    written_sources: str
    coarse_model_ft: int | None
    calibration_credit: str | None
    about_estimate: tuple[tuple[str, str], ...]
    route_layers: tuple[RouteLayerText, ...]
    links_peek: str
    links: tuple[PageLink, ...]


def _strings(container: JsonObject, key: Key, where: str) -> tuple[str, ...]:
    items = as_list(field(container, key, where), f"{where}.{key}")
    return tuple(as_str(item, f"{where}.{key}[{index}]") for index, item in enumerate(items))


def _optional_int(container: JsonObject, key: Key, where: str) -> int | None:
    value = field(container, key, where)
    return None if value is None else as_int(value, f"{where}.{key}")


def _about_estimate(container: JsonObject, where: str) -> tuple[tuple[str, str], ...]:
    about = as_object(field(container, Key.ABOUT_ESTIMATE, where), f"{where}.{Key.ABOUT_ESTIMATE}")
    return tuple(
        (park, as_str(text, f"{where}.{Key.ABOUT_ESTIMATE}.{park}")) for park, text in about.items()
    )


def page_from(container: JsonObject, where: str) -> PageCopy:
    page = object_at(container, Key.PAGE, where)
    at = f"{where}.{Key.PAGE}"
    return PageCopy(
        aim_height_m=int_at(page, Key.AIM_HEIGHT_M, at),
        opening_closer=number_at(page, Key.OPENING_CLOSER, at),
        station_order=_strings(page, Key.STATION_ORDER, at),
        nwac_weather_line=optional_str_at(page, Key.NWAC_WEATHER_LINE, at),
        reports_intro=str_at(page, Key.REPORTS_INTRO, at),
        written_sources=str_at(page, Key.WRITTEN_SOURCES, at),
        coarse_model_ft=_optional_int(page, Key.COARSE_MODEL_FT, at),
        calibration_credit=optional_str_at(page, Key.CALIBRATION_CREDIT, at),
        about_estimate=_about_estimate(page, at),
        route_layers=tuple(
            RouteLayerText(
                layer=one_of(
                    RouteLayer, str_at(item, Key.LAYER, item_at), f"{item_at}.{Key.LAYER}"
                ),
                name=str_at(item, Key.NAME, item_at),
                note=str_at(item, Key.NOTE, item_at),
            )
            for item, item_at in objects_at(page, Key.ROUTE_LAYERS, at)
        ),
        links_peek=str_at(page, Key.LINKS_PEEK, at),
        links=tuple(
            PageLink(
                title=str_at(item, Key.TITLE, item_at),
                url=str_at(item, Key.URL, item_at),
                park=optional_str_at(item, Key.PARK, item_at),
            )
            for item, item_at in objects_at(page, Key.LINKS, at)
        ),
    )


def check_page(page: PageCopy, stations: list[str], parks: list[str], where: str) -> None:
    """Every station listed once, and every sno-park a link or paragraph names exists."""
    at = f"{where}.{Key.PAGE}"
    if sorted(page.station_order) != sorted(stations):
        order = list(page.station_order)
        raise ShapeError(f"{at}.{Key.STATION_ORDER}: must list each station once, got {order}")
    for link in page.links:
        if link.park is not None and link.park not in parks:
            raise ShapeError(f"{at}.{Key.LINKS}: {link.title} names unknown sno-park {link.park}")
    for park, _ in page.about_estimate:
        if park not in parks:
            raise ShapeError(f"{at}.{Key.ABOUT_ESTIMATE}: {park} is not a sno-park")
    layers = [text.layer for text in page.route_layers]
    if len(set(layers)) != len(layers):
        raise ShapeError(f"{at}.{Key.ROUTE_LAYERS}: layers repeat: {layers}")
