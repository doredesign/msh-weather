#!/usr/bin/env python3
"""A year of Mount St. Helens from above, as a video: snow arriving, peaking and melting out.

A one-off test, not part of the refresh. It reads Sentinel-2 L2A from the same free
sources as the page's satellite view (plan 02) and judges cloud with the same rules
(pipeline/src/pipeline/satellite_composite.py), on the same grid, and uses only passes
from the year asked for, so snow patches from different years never mix.

1. Finds every Sentinel-2 pass over the grid between --start and --end (Element 84
   Earth Search, one search per month) and groups them by day.
2. For each day, keeps the pixels the satellite saw clear, with their color and
   whether they are snow. Partly cloudy days count: every clear pixel is used. Each
   day's band values are cached in --cache, so a second run reads nothing from the
   network. Colors read reflectance without the offset (see DISPLAY_WHITE).
3. Cleans up what the cloud masks let through: drops 100 m of ground around every
   stretch of cloud, and any pixel that is much brighter or darker on one pass than on
   its clear passes either side, when those two agree (thin cloud, cloud shadow), and
   whole days that haze or smoke brightened.
4. Fits a snowline to each day that saw enough ground: per side of the mountain
   (north, east, south, west), the height that best splits snow above from bare
   ground below. Between those days the snowline moves in a straight line.
5. Draws one frame per day. Each pixel shows its clear view on the last day it was
   seen and its clear view on the next day it is seen:
   - blend (the default): where both views agree on snow, it fades from one to the
     other. Where snow came or went between them, it switches on the day the fitted
     snowline crossed that pixel's height on its side of the mountain (the midpoint
     if the snowline never crossed it), so low ground melts out before high ground.
   - storms: as blend, but between fitted days the snowline follows the year's
     weather from the mountain's SNOTEL stations: each storm (STORM_PRECIP_IN) drops
     it at once to that day's snow level (where the air was SNOW_BELOW_C), and melt
     lifts it between storms, at a rate solved per gap so it lands on the next fit.
     So snow arrives in steps, and a storm can whiten ground that the clear views
     either side show bare, then melt off: each pixel borrows its own snowy color from
     its nearest snowy view, and ground never seen snowy (forest) stays as it is.
   - hold: the last clear view, until the next one. Nothing made up.
   Every pixel on a day the satellite saw it clear shows exactly what it saw.
6. Pipes the frames to ffmpeg with a date, a timeline of the days with a pass (each
   bar as tall as the share of the ground seen clear that day) and the credit.

Usage:
  pipeline/.venv/bin/python -I scripts/msh-year.py --start 2024-10-01 --end 2025-09-30 \\
      --cache <folder> --out mockups/year-of-snow [--method blend|hold] [--frames-per-day 1]

Credit for anything shown: "Contains modified Copernicus Sentinel data <years>".
"""

import argparse
import datetime as dt
import json
import logging
import math
import shutil
import subprocess
import time
import urllib.parse
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from pipeline.mountain import Station
from pipeline.mountain_read import config_path, read_mountain
from pipeline.satellite import grid_frame
from pipeline.satellite_composite import (
    SceneLayers,
    empty_composite,
    open_and_clear,
)
from pipeline.satellite_files import RasterError, Sampling, read_layer, to_grid
from pipeline.satellite_render import GridFrame
from pipeline.satellite_search import Pass, parse_passes
from pipeline.satellite_settings import (
    GRID_HALF_M,
    METERS_PER_DEGREE,
    MOUNTAIN_CENTER,
    NO_DATA_GRAY,
    REFLECTANCE_SCALE,
    SENTINEL_COLLECTION,
    SNOW_INDEX_MIN,
    STAC_SEARCH_URL,
    Asset,
    SceneClass,
    StacField,
)
from pipeline.satellite_terrain import load_elevation
from pipeline.settings import DEFAULT_MOUNTAIN
from pipeline.web import fetch_bytes

log = logging.getLogger("msh-year")

# --- Settings ---------------------------------------------------------------

ELEVATION_DIR = Path("r2/ground/mt-st-helens")  # scripts/msh-terrain.py writes it
SEARCH_LIMIT = 100  # passes per month search; a month has about 30
READ_WORKERS = 6  # days read at once
MIN_DAY_CLEAR_SHARE = 0.002  # a day that saw less of the grid clear is left out
PROGRESS_EVERY_S = 20.0

# Earth Search's copy has the 0.1 reflectance offset of processing baseline 04.00
# already taken out ("earthsearch:boa_offset_applied": true; forest red reads
# about 140, a reflectance of 0.014). So reflectance is the value times
# REFLECTANCE_SCALE, with no offset. The page's satellite_composite.py still
# subtracts REFLECTANCE_OFFSET, which is why this script reads its own bands.
DISPLAY_WHITE = 1.0  # reflectance shown as full white; fresh snow is near 0.9
DISPLAY_GAMMA = 2.4  # lifts dark forest (0.015 shows as 44 of 255) and keeps snow's texture

# Cleaning: the page's masks leave cloud edges and cloud shadows that a year of
# frames shows as blobs.
CLOUD_FIELD_RADIUS_PX = 25  # a not clear pixel is part of a cloud field when ...
CLOUD_FIELD_SHARE = 0.2  # ... this share of the square this far around it is not clear too
CLOUD_BUFFER_PX = 10  # and 100 m of ground next to a cloud field is dropped too
FLICKER_MIN_STEP = 15  # brightness (0 to 255) a pass must jump, up or down, against both neighbors
FLICKER_SHARE = 0.4  # ... and at least this share of the neighbors' brightness
FLICKER_AGREE = 0.5  # the neighbors must differ by less than this share of the jump
# A hazy day: snow-free ground this much brighter (median, 0 to 255) than when last
# seen; ordinary days are within about 5, the smoky 2025-09-28 was 28.
HAZE_STEP = 15
HAZE_MIN_PIXELS = 20_000  # a day must share this much snow-free ground with earlier views to judge
HAZE_LOW_M = 1200.0  # ... and have snow on less than HAZE_LOW_SNOW_SHARE of its ground below this
HAZE_LOW_SNOW_SHARE = 0.02

# The snowline fit.
SNOWLINE_LOW_M = 400.0
SNOWLINE_HIGH_M = 2600.0
SNOWLINE_STEP_M = 20.0
MIN_SIDE_CLEAR_SHARE = 0.25  # a side of the mountain needs this much seen to fit its snowline
FLAT_SLOPE = 0.05  # rise over run; flatter ground has no side and joins the north
SWITCH_DAYS = 2.0  # a pixel's switch between snow and bare fades over this many days

# The storms version: each storm drops the snowline at once to its snow level, and
# melt lifts it between storms to meet the next clear view. Storms and snow levels
# come from the year's own SNOTEL records at the mountain's stations.
AWDB_URL = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
METERS_PER_FOOT = 0.3048
STORM_PRECIP_IN = 0.3  # a day whose stations average this much precipitation is a storm
SNOW_BELOW_C = 1.0  # precipitation falls as snow where the air is colder than this
LAPSE_C_PER_M = 0.0065  # the air cools this much per meter of climb
MELT_RATE_MAX_M = 300.0  # the most the snowline can climb per day per degree above freezing
MELT_SOLVE_STEPS = 40  # halvings when solving each gap's melt rate
WEATHER_CACHE_FILE = "snotel-{start}-to-{end}.json"


class Element(StrEnum):
    """The AWDB daily elements read, by their codes."""

    PRECIPITATION = "PRCP"  # inches that day
    AVERAGE_TEMPERATURE = "TAVG"  # degrees Fahrenheit


class AwdbField(StrEnum):
    TRIPLET = "stationTriplet"
    DATA = "data"
    STATION_ELEMENT = "stationElement"
    ELEMENT_CODE = "elementCode"
    VALUES = "values"
    DATE = "date"
    VALUE = "value"


# The video.
FRAMES_PER_SECOND = 24
STRIP_HEIGHT_PX = 170
STRIP_MARGIN_PX = 70
BAR_MAX_PX = 56
VIDEO_WIDTH_PX = 1080
VIDEO_QUALITY_CRF = 20
FONT_FILE = Path("/System/Library/Fonts/Supplemental/Arial.ttf")
STRIP_COLOR = (16, 20, 26)
AXIS_COLOR = (70, 78, 90)
BAR_COLOR = (150, 200, 255)
CURSOR_COLOR = (255, 170, 60)
TEXT_COLOR = "white"
NOTE_COLOR = "0xA8B0BC"
NOTE_BLEND = "Days between passes are filled in: snow comes and goes with the fitted snowline."
NOTE_HOLD = "Each spot shows its last clear view until the next one."
NOTE_STORMS = "Between passes, each storm drops the snowline to its snow level; melt lifts it to the next clear view."
CREDIT = "Contains modified Copernicus Sentinel data {years}"
CREDIT_STORMS = "Contains modified Copernicus Sentinel data {years}. Storms: USDA NRCS SNOTEL"
STORM_COLOR = (200, 215, 235)
STORM_TICK_MAX_PX = 8  # a storm's tick under the axis, for STORM_TICK_FULL_IN of precipitation
STORM_TICK_FULL_IN = 3.0
CACHE_FILE = "{day}.npz"
CLOUD_HREF = "s3://sentinel-s2-l2a/tiles/{folder}/qi/CLD_20m.jp2"


class Method(StrEnum):
    BLEND = "blend"
    HOLD = "hold"
    STORMS = "storms"


class Side(IntEnum):
    NORTH = 0
    EAST = 1
    SOUTH = 2
    WEST = 3


class CacheField(StrEnum):
    RED_GREEN_BLUE = "red_green_blue"  # the bands as read (uint16), 0 where not clear
    CLEAR = "clear"
    SNOW = "snow"


type Mask = NDArray[np.bool_]
type Colors = NDArray[np.uint8]
type Meters = NDArray[np.float32]
type Days = NDArray[np.float64]

# --- Finding and reading the passes -----------------------------------------


def month_search_url(first: dt.date, last: dt.date) -> str:
    """The Earth Search query for every pass over the grid from first to last, inclusive."""
    half_lat = GRID_HALF_M / METERS_PER_DEGREE * 1.1
    half_lon = half_lat / math.cos(math.radians(MOUNTAIN_CENTER.lat))
    bbox = (
        MOUNTAIN_CENTER.lon - half_lon,
        MOUNTAIN_CENTER.lat - half_lat,
        MOUNTAIN_CENTER.lon + half_lon,
        MOUNTAIN_CENTER.lat + half_lat,
    )
    query = {
        "collections": SENTINEL_COLLECTION,
        "bbox": ",".join(f"{value:.4f}" for value in bbox),
        "datetime": f"{first.isoformat()}T00:00:00Z/{last.isoformat()}T23:59:59Z",
        "limit": str(SEARCH_LIMIT),
    }
    return f"{STAC_SEARCH_URL}?{urllib.parse.urlencode(query)}"


def months(start: dt.date, end: dt.date) -> Iterator[tuple[dt.date, dt.date]]:
    first = start
    while first <= end:
        following = (first.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
        yield first, min(end, following - dt.timedelta(days=1))
        first = following


def cloud_href(pass_id: str) -> str:
    """Where the cloud probability layer would be, for a pass whose catalog entry leaves it out.

    The catalog names it only for recent passes; older ones (checked on 2024-10-31) have it
    at this address in the same public bucket, and some (2025-06-04) have none at all.
    """
    _, tile, taken, sequence, _ = pass_id.split("_")
    zone, band, square = tile[:2], tile[2], tile[3:]
    day = dt.datetime.strptime(taken, "%Y%m%d").date()
    folder = f"{zone}/{band}/{square}/{day.year}/{day.month}/{day.day}/{sequence}"
    return CLOUD_HREF.format(folder=folder)


def with_cloud_hrefs(body: bytes) -> bytes:
    """The search result, with CLOUD_HREF filled in where an entry has no cloud layer."""
    found = json.loads(body)
    for item in found[StacField.FEATURES]:
        assets = item[StacField.ASSETS]
        if Asset.CLOUD not in assets:
            assets[Asset.CLOUD] = {StacField.HREF: cloud_href(item[StacField.ID])}
    return json.dumps(found).encode()


def find_passes(start: dt.date, end: dt.date) -> dict[dt.date, list[Pass]]:
    by_day: dict[dt.date, list[Pass]] = {}
    for first, last in months(start, end):
        found = parse_passes(with_cloud_hrefs(fetch_bytes(month_search_url(first, last))))
        log.info("%s: %d passes", first.strftime("%Y-%m"), len(found))
        for each in found:
            by_day.setdefault(each.day, []).append(each)
    return dict(sorted(by_day.items()))


@dataclass(frozen=True)
class DayView:
    """What one day's passes saw clear: colors, which pixels, and which of them are snow."""

    day: dt.date
    rgb: Colors
    clear: Mask
    snow: Mask


@dataclass(frozen=True)
class DayBands:
    """One day's clear pixels as read: red, green and blue values, and which are snow."""

    red_green_blue: NDArray[np.uint16]
    clear: Mask
    snow: Mask


def display_colors(red_green_blue: NDArray[np.uint16]) -> Colors:
    """Band values to screen colors: reflectance (no offset, see DISPLAY_WHITE) on a gamma curve."""
    reflectance = red_green_blue.astype(np.float32) * REFLECTANCE_SCALE
    shown = np.clip(reflectance / DISPLAY_WHITE, 0.0, 1.0) ** (1.0 / DISPLAY_GAMMA)
    return np.rint(shown * 255).astype(np.uint8)


def read_day(passes: list[Pass], frame: GridFrame) -> DayBands:
    """Every clear pixel of the day's passes, by the page's cloud rules (open_and_clear,
    and "snow" whose snow index is too low is cloud), with reflectance read without the offset.
    """
    composite = empty_composite(frame.size)
    red_green_blue = np.zeros((frame.size, frame.size, 3), dtype=np.uint16)
    snow = np.zeros((frame.size, frame.size), dtype=np.bool_)
    for number, found in enumerate(passes):
        scene = read_layer(found.hrefs[Asset.SCENE], frame, Sampling.NEAREST)
        try:
            cloud = read_layer(found.hrefs[Asset.CLOUD], frame, Sampling.BILINEAR)
        except RasterError:
            log.info("%s: no cloud probability layer; the scene classification alone", found.id)
            cloud = np.zeros_like(scene)
        wanted = open_and_clear(composite, SceneLayers(scene=scene, cloud=cloud))
        if wanted.mean() < MIN_DAY_CLEAR_SHARE:
            continue
        red, green, blue, swir = (
            read_layer(found.hrefs[asset], frame, Sampling.BILINEAR)
            for asset in (Asset.RED, Asset.GREEN, Asset.BLUE, Asset.SWIR16)
        )
        snow_index = (green - swir) / np.maximum(green + swir, 1)
        cloud_called_snow = np.equal(scene, SceneClass.SNOW) & (snow_index < SNOW_INDEX_MIN)
        has_data = (red > 0) & (green > 0) & (blue > 0)
        fill = wanted & has_data & ~cloud_called_snow
        red_green_blue[fill] = np.stack([red, green, blue], axis=-1)[fill].astype(np.uint16)
        is_snow = (snow_index >= SNOW_INDEX_MIN) & ~np.equal(scene, SceneClass.WATER)
        snow[fill] = is_snow[fill]
        composite.pass_index[fill] = number
    clear = composite.pass_index >= 0
    return DayBands(red_green_blue=red_green_blue, clear=clear, snow=snow & clear)


def cached_day(day: dt.date, passes: list[Pass], frame: GridFrame, cache: Path) -> DayView:
    path = cache / CACHE_FILE.format(day=day.isoformat())
    if path.exists():
        with np.load(path) as kept:
            bands = DayBands(
                red_green_blue=kept[CacheField.RED_GREEN_BLUE],
                clear=kept[CacheField.CLEAR],
                snow=kept[CacheField.SNOW],
            )
    else:
        bands = read_day(passes, frame)
        partial = path.with_suffix(".partial.npz")
        np.savez_compressed(
            partial,
            **{
                CacheField.RED_GREEN_BLUE: bands.red_green_blue,
                CacheField.CLEAR: bands.clear,
                CacheField.SNOW: bands.snow,
            },
        )
        partial.replace(path)
    return DayView(
        day=day, rgb=display_colors(bands.red_green_blue), clear=bands.clear, snow=bands.snow
    )


def read_year(
    by_day: dict[dt.date, list[Pass]], frame: GridFrame, cache: Path
) -> list[DayView]:
    cache.mkdir(parents=True, exist_ok=True)
    views: list[DayView] = []
    started = time.monotonic()
    reported = started
    with ThreadPoolExecutor(max_workers=READ_WORKERS) as pool:
        jobs = [pool.submit(cached_day, day, passes, frame, cache) for day, passes in by_day.items()]
        for done, job in enumerate(as_completed(jobs), start=1):
            view = job.result()
            if view.clear.mean() >= MIN_DAY_CLEAR_SHARE:
                views.append(view)
            now = time.monotonic()
            if now - reported >= PROGRESS_EVERY_S or done == len(jobs):
                reported = now
                left = (now - started) / done * (len(jobs) - done)
                log.info("Read %d of %d days, about %.0f s left", done, len(jobs), left)
    views.sort(key=lambda view: view.day)
    log.info("%d of %d days saw some ground clear", len(views), len(by_day))
    return views


# --- Cleaning what the cloud masks let through ------------------------------


def box_count(mask: Mask, radius: int) -> NDArray[np.int32]:
    """How many True pixels lie in the square `radius` pixels each way around each pixel."""
    size = 2 * radius + 1
    padded = np.pad(mask.astype(np.int32), radius)
    summed = np.pad(padded.cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0)))
    return summed[size:, size:] - summed[:-size, size:] - summed[size:, :-size] + summed[:-size, :-size]


def grow(mask: Mask, radius: int) -> Mask:
    """Every pixel within `radius` pixels (a square) of a True pixel."""
    return box_count(mask, radius) > 0


def cloud_fields(clear: Mask) -> Mask:
    """The not clear pixels that belong to a stretch of cloud, not a lone speck.

    Bright pumice is sometimes called cloud on a clear day; growing a buffer around
    every such speck would cut square holes in the clear ground.
    """
    hidden = ~clear
    box_size = (2 * CLOUD_FIELD_RADIUS_PX + 1) ** 2
    return hidden & (box_count(hidden, CLOUD_FIELD_RADIUS_PX) >= CLOUD_FIELD_SHARE * box_size)


def buffer_clouds(view: DayView) -> DayView:
    """The view without the ground next to cloud: cloud edges are thin and slip past the masks."""
    clear = view.clear & ~grow(cloud_fields(view.clear), CLOUD_BUFFER_PX)
    return DayView(day=view.day, rgb=view.rgb, clear=clear, snow=view.snow & clear)


def brightness(view: DayView) -> NDArray[np.int16]:
    return view.rgb.mean(axis=-1).astype(np.int16)


def flickers(seen: NDArray[np.int16], before: NDArray[np.int16], after: NDArray[np.int16]) -> Mask:
    """Pixels much brighter (thin cloud) or much darker (cloud shadow) than both their views
    either side, where those two agree. A pixel with no view on a side (-1) is never one.
    """
    known = (before >= 0) & (after >= 0)
    up, down = seen - before, seen - after
    reference = (before + after) / 2
    big = np.maximum(FLICKER_MIN_STEP, FLICKER_SHARE * reference)
    same_way = np.sign(up) == np.sign(down)
    agree = np.abs(before - after) < FLICKER_AGREE * np.minimum(np.abs(up), np.abs(down))
    return known & same_way & agree & (np.abs(up) > big) & (np.abs(down) > big)


def drop_flickers(views: list[DayView]) -> list[DayView]:
    """Each view without the pixels that flicker against that pixel's clear views either side.

    A snowfall that lasts only one pass is dropped too; one that stays is kept.
    """
    size = views[0].clear.shape[0]
    after_of: list[NDArray[np.int16]] = []
    latest = np.full((size, size), -1, dtype=np.int16)
    for view in reversed(views):
        after_of.append(latest.copy())
        latest = np.where(view.clear, brightness(view), latest)
    after_of.reverse()
    cleaned: list[DayView] = []
    latest = np.full((size, size), -1, dtype=np.int16)
    dropped = 0
    for view, after in zip(views, after_of, strict=True):
        seen = brightness(view)
        flicker = view.clear & flickers(seen, latest, after)
        dropped += int(flicker.sum())
        clear = view.clear & ~flicker
        cleaned.append(DayView(day=view.day, rgb=view.rgb, clear=clear, snow=view.snow & clear))
        latest = np.where(clear, seen, latest)
    total = sum(int(view.clear.sum()) for view in views)
    log.info("Dropped %.1f%% of the clear pixels as one-pass flickers", 100 * dropped / max(total, 1))
    return cleaned


def haze_step(seen: NDArray[np.int16], before: NDArray[np.int16], ground: Mask) -> float | None:
    """How much brighter the day made `ground` than its last clear view: the median step.

    None when too little of that ground had a view before.
    """
    compared = ground & (before >= 0)
    if compared.sum() < HAZE_MIN_PIXELS:
        return None
    return float(np.median(seen[compared] - before[compared]))


def drop_hazy_days(views: list[DayView], elevation: Meters) -> list[DayView]:
    """The views without days a veil of haze or smoke brightened as a whole.

    Snow-free ground that is much brighter than when last seen, on a day with no snow
    on the low ground (in winter, snow caught in trees brightens it for real).
    """
    size = views[0].clear.shape[0]
    low = elevation < HAZE_LOW_M
    before = np.full((size, size), -1, dtype=np.int16)
    before_snow = np.zeros((size, size), dtype=np.bool_)
    kept: list[DayView] = []
    for view in views:
        seen = brightness(view)
        low_seen = view.clear & low
        low_snow = view.snow[low_seen].mean() if low_seen.any() else 0.0
        step = haze_step(seen, before, view.clear & ~view.snow & ~before_snow)
        if step is not None and step >= HAZE_STEP and low_snow < HAZE_LOW_SNOW_SHARE:
            log.info("%s: dropped as hazy (snow-free ground %+.0f brighter)", view.day, step)
            continue
        kept.append(view)
        before = np.where(view.clear, seen, before)
        before_snow = np.where(view.clear, view.snow, before_snow)
    return kept


def clean(views: list[DayView], elevation: Meters) -> list[DayView]:
    buffered = drop_hazy_days([buffer_clouds(view) for view in views], elevation)
    kept = [view for view in drop_flickers(buffered) if view.clear.mean() >= MIN_DAY_CLEAR_SHARE]
    log.info("%d days still see some ground after cleaning", len(kept))
    return kept


# --- The snowline -----------------------------------------------------------


def sides(elevation: Meters, cell_m: float) -> NDArray[np.int8]:
    """Which way each pixel faces (Side), from the downhill direction; flat ground is NORTH."""
    toward_south, toward_east = np.gradient(elevation.astype(np.float64), cell_m)
    downhill_east, downhill_north = -toward_east, toward_south  # row 0 is north
    bearing = np.degrees(np.arctan2(downhill_east, downhill_north)) % 360.0
    side = (((bearing + 45.0) // 90.0) % 4).astype(np.int8)
    side[np.hypot(toward_east, toward_south) < FLAT_SLOPE] = Side.NORTH
    return side


def height_bins(elevation: Meters) -> NDArray[np.int16]:
    count = round((SNOWLINE_HIGH_M - SNOWLINE_LOW_M) / SNOWLINE_STEP_M)
    bins = np.floor((elevation - SNOWLINE_LOW_M) / SNOWLINE_STEP_M)
    return np.clip(bins, 0, count - 1).astype(np.int16)


def bin_heights() -> NDArray[np.float64]:
    count = round((SNOWLINE_HIGH_M - SNOWLINE_LOW_M) / SNOWLINE_STEP_M)
    return SNOWLINE_LOW_M + (np.arange(count) + 0.5) * SNOWLINE_STEP_M


def fit_snowline(height_bin: NDArray[np.int16], seen: Mask, snow: Mask) -> float:
    """The height that best splits snow above from bare ground below, over the pixels seen.

    The split misplaces the fewest pixels: snow below it plus bare ground above it.
    """
    count = len(bin_heights())
    snow_per_bin = np.bincount(height_bin[seen & snow], minlength=count)
    bare_per_bin = np.bincount(height_bin[seen & ~snow], minlength=count)
    snow_below = np.concatenate([[0], np.cumsum(snow_per_bin)])
    bare_above = np.concatenate([np.cumsum(bare_per_bin[::-1])[::-1], [0]])
    split = int(np.argmin(snow_below + bare_above))
    return SNOWLINE_LOW_M + split * SNOWLINE_STEP_M


@dataclass(frozen=True)
class Fits:
    """One side's snowline on the days that saw enough of it: days from the start, meters."""

    days: list[int]
    meters: list[float]


def fitted_snowlines(
    views: list[DayView], start: dt.date, side: NDArray[np.int8], height_bin: NDArray[np.int16]
) -> list[Fits]:
    """Each side's (in Side order) snowline on each day that saw MIN_SIDE_CLEAR_SHARE of it."""
    fits: list[Fits] = []
    for each in Side:
        on_side = np.equal(side, each)
        fitted = Fits(days=[], meters=[])
        for view in views:
            seen = view.clear & on_side
            if seen.sum() < MIN_SIDE_CLEAR_SHARE * on_side.sum():
                continue
            fitted.days.append((view.day - start).days)
            fitted.meters.append(fit_snowline(height_bin, seen, view.snow))
        if not fitted.days:
            raise ValueError(f"No day saw {MIN_SIDE_CLEAR_SHARE:.0%} of the {each.name} side clear")
        log.info(
            "%s side: snowline fitted on %d days, %s",
            each.name.lower(),
            len(fitted.days),
            ", ".join(
                f"{(start + dt.timedelta(days=d)).isoformat()} {m:.0f} m"
                for d, m in zip(fitted.days, fitted.meters, strict=True)
            ),
        )
        fits.append(fitted)
    return fits


def straight_snowlines(fits: list[Fits], day_count: int) -> NDArray[np.float64]:
    """Each side's snowline on each day: straight lines between the fitted days."""
    return np.stack([np.interp(np.arange(day_count), fit.days, fit.meters) for fit in fits])


# --- Storms -----------------------------------------------------------------


@dataclass(frozen=True)
class Weather:
    """Each day of the year at the mountain, from its SNOTEL stations."""

    precip_in: NDArray[np.float64]  # the stations' mean
    sea_level_c: NDArray[np.float64]  # their mean temperature, brought down to sea level

    def storm(self) -> Mask:
        return self.precip_in >= STORM_PRECIP_IN

    def snow_level_m(self) -> NDArray[np.float64]:
        """Where the air was SNOW_BELOW_C: snow fell above this."""
        return (self.sea_level_c - SNOW_BELOW_C) / LAPSE_C_PER_M

    def warmth_c(self, day: int, height_m: float) -> float:
        """Degrees above freezing at this height on this day (0 when below)."""
        return max(0.0, float(self.sea_level_c[day]) - LAPSE_C_PER_M * height_m)


def weather_url(stations: tuple[Station, ...], start: dt.date, end: dt.date) -> str:
    query = {
        "stationTriplets": ",".join(station.triplet for station in stations),
        "elements": ",".join(Element),
        "duration": "DAILY",
        "beginDate": start.isoformat(),
        "endDate": end.isoformat(),
    }
    return f"{AWDB_URL}?{urllib.parse.urlencode(query)}"


def parse_weather(
    body: bytes, stations: tuple[Station, ...], start: dt.date, day_count: int
) -> Weather:
    """AWDB's daily values to the mountain's weather; days with no value are filled from their neighbors."""
    height_m = {station.triplet: station.elev_ft * METERS_PER_FOOT for station in stations}
    precip = np.full((len(stations), day_count), np.nan)
    sea_level = np.full((len(stations), day_count), np.nan)
    row = {station.triplet: number for number, station in enumerate(stations)}
    for found in json.loads(body):
        triplet = found[AwdbField.TRIPLET]
        if triplet not in row:
            raise ValueError(f"AWDB weather: station {triplet} was not asked for")
        for element in found.get(AwdbField.DATA, []):
            code = element[AwdbField.STATION_ELEMENT][AwdbField.ELEMENT_CODE]
            for value in element[AwdbField.VALUES]:
                day = (dt.date.fromisoformat(value[AwdbField.DATE][:10]) - start).days
                reading = value.get(AwdbField.VALUE)
                if reading is None or not 0 <= day < day_count:
                    continue
                if code == Element.PRECIPITATION:
                    precip[row[triplet], day] = reading
                elif code == Element.AVERAGE_TEMPERATURE:
                    celsius = (reading - 32.0) * 5.0 / 9.0
                    sea_level[row[triplet], day] = celsius + LAPSE_C_PER_M * height_m[triplet]
    return Weather(precip_in=filled_mean(precip, "precipitation"), sea_level_c=filled_mean(sea_level, "temperature"))


def filled_mean(per_station: NDArray[np.float64], what: str) -> NDArray[np.float64]:
    counted = np.isfinite(per_station).sum(axis=0)
    mean = np.where(counted > 0, np.nansum(per_station, axis=0) / np.maximum(counted, 1), np.nan)
    known = np.isfinite(mean)
    if not known.any():
        raise ValueError(f"AWDB weather: no station reported {what} on any day")
    days = np.arange(len(mean))
    return np.interp(days, days[known], mean[known])


def read_weather(start: dt.date, end: dt.date, cache: Path) -> Weather:
    stations = read_mountain(config_path(DEFAULT_MOUNTAIN)).stations
    path = cache / WEATHER_CACHE_FILE.format(start=start.isoformat(), end=end.isoformat())
    if not path.exists():
        _ = path.write_bytes(fetch_bytes(weather_url(stations, start, end)))
    weather = parse_weather(path.read_bytes(), stations, start, (end - start).days + 1)
    log.info("%d storm days from %d SNOTEL stations", int(weather.storm().sum()), len(stations))
    return weather


def storm_path(
    first_m: float, days: range, weather: Weather, storm: Mask, levels: NDArray[np.float64], melt_rate: float
) -> NDArray[np.float64]:
    """The snowline over `days`, starting at first_m the day before: each storm drops it
    to its level at once, and each other day melt lifts it by melt_rate meters per
    degree above freezing at the snowline.
    """
    line = np.empty(len(days))
    height = first_m
    for number, day in enumerate(days):
        if storm[day]:
            height = min(height, float(levels[day]))
        else:
            height += melt_rate * weather.warmth_c(day, height)
        height = min(max(height, SNOWLINE_LOW_M), SNOWLINE_HIGH_M)
        line[number] = height
    return line


def storm_gap(first_m: float, last_m: float, days: range, weather: Weather) -> NDArray[np.float64]:
    """The snowline from one fitted day to the next (`days` ends on the next fitted day).

    If no storm in the gap snowed as low as the next fit, the gap's wettest day is
    taken to have (the records' snow level for it was too high, or it fell short of
    STORM_PRECIP_IN). The melt rate is then solved so the line lands on last_m; if no
    rate gets there, the rest is spread over the gap.
    """
    storm = weather.storm().copy()
    levels = weather.snow_level_m().copy()
    if storm_path(first_m, days, weather, storm, levels, 0.0)[-1] > last_m + 1.0:
        wettest = max(days, key=lambda day: float(weather.precip_in[day]))
        storm[wettest] = True
        levels[wettest] = last_m  # with no melt, every storm in the gap stayed above last_m
    low, high = 0.0, MELT_RATE_MAX_M
    for _ in range(MELT_SOLVE_STEPS):
        middle = (low + high) / 2
        if storm_path(first_m, days, weather, storm, levels, middle)[-1] < last_m:
            low = middle
        else:
            high = middle
    line = storm_path(first_m, days, weather, storm, levels, (low + high) / 2)
    missing = last_m - line[-1]
    return line + missing * (np.arange(1, len(days) + 1) / len(days))


def storm_snowlines(fits: list[Fits], weather: Weather, day_count: int) -> NDArray[np.float64]:
    """Each side's snowline on each day: the fits on their days, storms and melt between.

    Before the first fit it holds at the first; after the last it holds at the last.
    """
    lines = np.empty((len(fits), day_count), dtype=np.float64)
    for number, fit in enumerate(fits):
        line = np.full(day_count, fit.meters[0])
        for (first_day, first_m), (last_day, last_m) in zip(
            zip(fit.days, fit.meters, strict=True), zip(fit.days[1:], fit.meters[1:], strict=True), strict=False
        ):
            line[first_day] = first_m
            line[first_day + 1 : last_day + 1] = storm_gap(first_m, last_m, range(first_day + 1, last_day + 1), weather)
        line[fit.days[-1] :] = fit.meters[-1]
        lines[number] = line
    return lines


@dataclass(frozen=True)
class SwitchDays:
    """For each side, height bin and day: the first day from then on the snowline says bare, or snow.

    day_count where it never does.
    """

    melt: NDArray[np.int32]  # snowline above the bin: the ground is bare
    snow: NDArray[np.int32]  # snowline at or below the bin: the ground is snow


def switch_days(lines: NDArray[np.float64]) -> SwitchDays:
    heights = bin_heights()
    side_count, day_count = lines.shape
    melt = np.full((side_count, len(heights), day_count + 1), day_count, dtype=np.int32)
    snow = melt.copy()
    for day in range(day_count - 1, -1, -1):
        bare_now = lines[:, day][:, None] > heights[None, :]
        melt[:, :, day] = np.where(bare_now, day, melt[:, :, day + 1])
        snow[:, :, day] = np.where(~bare_now, day, snow[:, :, day + 1])
    return SwitchDays(melt=melt, snow=snow)


# --- Drawing the frames -----------------------------------------------------


@dataclass
class Look:
    """Each pixel's clear view on one side of the frame's day: when, what color, whether snow."""

    day: Days  # NaN where there is none
    rgb: Colors
    snow: Mask

    @classmethod
    def empty(cls, size: int) -> "Look":
        return cls(
            day=np.full((size, size), np.nan),
            rgb=np.zeros((size, size, 3), dtype=np.uint8),
            snow=np.zeros((size, size), dtype=np.bool_),
        )

    def take(self, view: DayView, day: float, where: Mask) -> None:
        self.day[where] = day
        self.rgb[where] = view.rgb[where]
        self.snow[where] = view.snow[where]


def switch_day(
    before: Look, after: Look, side: NDArray[np.int8], height_bin: NDArray[np.int16], switches: SwitchDays
) -> Days:
    """The day each pixel switches between snow and bare, where its two views disagree.

    The first day the snowline on its side crossed its height, kept inside the gap
    between its views; the middle of the gap if the snowline never crossed it there.
    """
    known = ~np.isnan(before.day)
    first = np.where(known, before.day, 0).astype(np.int32)
    melts = switches.melt[side, height_bin, first]
    snows = switches.snow[side, height_bin, first]
    crossed = np.where(before.snow, melts, snows).astype(np.float64)
    gap_end = after.day
    middle = (before.day + gap_end) / 2
    crossed = np.where(crossed > gap_end, middle, crossed)
    inside = gap_end - before.day >= 2
    return np.where(inside, np.clip(crossed, before.day + 1, gap_end - 1), middle)


def frame_colors(
    now: float,
    before: Look,
    after: Look,
    method: Method,
    switch: Days,
) -> Colors:
    """The frame for day `now` (days from the start), from each pixel's views either side."""
    has_before = ~np.isnan(before.day)
    has_after = ~np.isnan(after.day)
    weight = np.zeros(before.day.shape, dtype=np.float64)
    weight[~has_before & has_after] = 1.0
    if method in (Method.BLEND, Method.STORMS):
        both = has_before & has_after
        gap = np.where(both, after.day - before.day, 1.0)
        fade = np.clip((now - before.day) / np.maximum(gap, 1e-9), 0.0, 1.0)
        fade = np.where(gap > 0, fade, 0.0)
        if method == Method.STORMS:  # a snowfall lands overnight
            switching = (now >= switch).astype(np.float64)
        else:
            switching = np.clip((now - (switch - SWITCH_DAYS / 2)) / SWITCH_DAYS, 0.0, 1.0)
        changes = np.not_equal(before.snow, after.snow)
        weight = np.where(both, np.where(changes, switching, fade), weight)
    mixed = before.rgb * (1.0 - weight[..., None]) + after.rgb * weight[..., None]
    colors = np.rint(mixed).astype(np.uint8)
    colors[~has_before & ~has_after] = NO_DATA_GRAY
    return colors


@dataclass
class Remembered:
    """A color per pixel, where one has been seen."""

    rgb: Colors
    has: Mask

    @classmethod
    def empty(cls, size: int) -> "Remembered":
        return cls(rgb=np.zeros((size, size, 3), dtype=np.uint8), has=np.zeros((size, size), dtype=np.bool_))

    def take(self, view: DayView, where: Mask) -> None:
        self.rgb[where] = view.rgb[where]
        self.has |= where

    def or_else(self, fallback: "Remembered") -> "Remembered":
        return Remembered(rgb=np.where(self.has[..., None], self.rgb, fallback.rgb), has=self.has | fallback.has)


def first_looks(views: list[DayView]) -> tuple[Remembered, Remembered]:
    """Each pixel's first snowy and first bare color of the year."""
    size = views[0].clear.shape[0]
    snowy, bare = Remembered.empty(size), Remembered.empty(size)
    for view in views:
        snowy.take(view, view.clear & view.snow & ~snowy.has)
        bare.take(view, view.clear & ~view.snow & ~bare.has)
    return snowy, bare


def snow_on(lines: NDArray[np.float64], side: NDArray[np.int8], height_bin: NDArray[np.int16], day: NDArray[np.int32]) -> Mask:
    """Whether each pixel's side had its snowline at or below the pixel on the given day."""
    return lines[side, np.clip(day, 0, lines.shape[1] - 1)] <= bin_heights()[height_bin]


def with_storm_events(
    colors: Colors,
    now: float,
    before: Look,
    after: Look,
    lines: NDArray[np.float64],
    side: NDArray[np.int8],
    height_bin: NDArray[np.int16],
    snowy: Remembered,
    bare: Remembered,
) -> Colors:
    """Snow that came and went between two views that agree, as the storm snowline says.

    Where a pixel's views either side agree with each other and with the snowline on
    their days, but the snowline on this day says otherwise (a storm snowed below it
    and melted off, or a melt bared it before the next storm), it shows its own snowy
    or bare color from the nearest view that had one. Ground never seen snowy (forest)
    stays as it is.
    """
    both = ~np.isnan(before.day) & ~np.isnan(after.day)
    before_day = np.where(both, before.day, 0).astype(np.int32)
    after_day = np.where(both, after.day, 0).astype(np.int32)
    today = np.full(before_day.shape, math.floor(now), dtype=np.int32)
    line_before = snow_on(lines, side, height_bin, before_day)
    line_after = snow_on(lines, side, height_bin, after_day)
    line_now = snow_on(lines, side, height_bin, today)
    calm = both & np.equal(before.snow, after.snow) & np.equal(line_before, before.snow)
    calm &= np.equal(line_after, after.snow)
    event = calm & np.not_equal(line_now, before.snow)
    shown = colors.copy()
    snowed = event & line_now & snowy.has
    bared = event & ~line_now & bare.has
    shown[snowed] = snowy.rgb[snowed]
    shown[bared] = bare.rgb[bared]
    return shown


def timeline_strip(
    width: int, day_count: int, now: float, seen: dict[int, float], storms: dict[int, float]
) -> Colors:
    """The band under the picture: an axis, a bar per day with a pass, and where the frame is."""
    strip = np.empty((STRIP_HEIGHT_PX, width, 3), dtype=np.uint8)
    strip[:] = STRIP_COLOR
    left, right = STRIP_MARGIN_PX, width - STRIP_MARGIN_PX
    axis_y = STRIP_HEIGHT_PX - 50

    def x_of(day: float) -> int:
        return round(left + (right - left) * day / max(day_count - 1, 1))

    strip[axis_y : axis_y + 2, left:right] = AXIS_COLOR
    for day, share in seen.items():
        x = x_of(day)
        top = axis_y - max(2, round(BAR_MAX_PX * share))
        strip[top:axis_y, x : x + 3] = BAR_COLOR
    for day, precip in storms.items():
        x = x_of(day)
        depth = max(2, round(STORM_TICK_MAX_PX * min(precip / STORM_TICK_FULL_IN, 1.0)))
        strip[axis_y + 2 : axis_y + 2 + depth, x : x + 2] = STORM_COLOR
    x = x_of(now)
    strip[axis_y - BAR_MAX_PX - 8 : axis_y + 12, x : x + 3] = CURSOR_COLOR
    return strip


# --- ffmpeg -----------------------------------------------------------------


def drawtext(name: str, text: str, x: str, y: str, size: int, color: str) -> str:
    escaped = text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace(",", "\\,")
    named = f"drawtext@{name}" if name else "drawtext"
    return f"{named}=fontfile={FONT_FILE}:text='{escaped}':x={x}:y={y}:fontsize={size}:fontcolor={color}"


def label_filters(
    start: dt.date, day_count: int, width: int, height: int, method: Method, years: str
) -> str:
    strip_top = height - STRIP_HEIGHT_PX
    axis_y = height - 50
    left, right = STRIP_MARGIN_PX, width - STRIP_MARGIN_PX
    parts = [drawtext("date", "", "70", str(strip_top + 18), 44, TEXT_COLOR)]
    first = start.replace(day=1)
    while first < start + dt.timedelta(days=day_count):
        if first >= start:
            day = (first - start).days
            x = round(left + (right - left) * day / max(day_count - 1, 1))
            parts.append(drawtext("", first.strftime("%b"), str(x + 4), str(axis_y + 10), 22, NOTE_COLOR))
        first = (first + dt.timedelta(days=32)).replace(day=1)
    note = {Method.BLEND: NOTE_BLEND, Method.HOLD: NOTE_HOLD, Method.STORMS: NOTE_STORMS}[method]
    credit = CREDIT_STORMS if method == Method.STORMS else CREDIT
    parts.append(drawtext("", note, "w-tw-70", str(strip_top + 18), 22, NOTE_COLOR))
    parts.append(drawtext("", credit.format(years=years), "w-tw-70", str(strip_top + 48), 22, NOTE_COLOR))
    return ",".join(parts)


def date_commands(start: dt.date, frame_days: list[float], path: Path) -> None:
    lines = []
    for number, day in enumerate(frame_days):
        shown = (start + dt.timedelta(days=math.floor(day))).strftime("%b %-d, %Y")
        # Half a frame early, so rounding never sets a label after its own frame is drawn.
        at = max(0.0, (number - 0.5) / FRAMES_PER_SECOND)
        lines.append(f"{at:.4f} [enter] drawtext@date reinit text='{shown}';")
    _ = path.write_text("\n".join(lines) + "\n")


def open_encoder(out: Path, width: int, height: int, filters: str, commands: Path) -> subprocess.Popen[bytes]:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise FileNotFoundError("ffmpeg is not on the PATH")
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
        "-framerate", str(FRAMES_PER_SECOND), "-i", "-",
        "-vf", f"sendcmd=f={commands},{filters},scale={VIDEO_WIDTH_PX}:-2:flags=area",
        "-c:v", "libx264", "-crf", str(VIDEO_QUALITY_CRF), "-preset", "slow",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out),
    ]  # fmt: skip
    return subprocess.Popen(command, stdin=subprocess.PIPE)


# --- The run ----------------------------------------------------------------


def render(
    views: list[DayView],
    start: dt.date,
    day_count: int,
    elevation: Meters,
    frame: GridFrame,
    method: Method,
    frames_per_day: int,
    out: Path,
    weather: Weather | None,
) -> None:
    size = frame.size
    side = sides(elevation, frame.cell_m)
    height_bin = height_bins(elevation)
    fits = fitted_snowlines(views, start, side, height_bin)
    storms: dict[int, float] = {}
    if method == Method.STORMS:
        if weather is None:
            raise ValueError("The storms version needs the year's weather")
        lines = storm_snowlines(fits, weather, day_count)
        storms = {int(day): float(weather.precip_in[day]) for day in np.flatnonzero(weather.storm())}
    else:
        lines = straight_snowlines(fits, day_count)
    switches = switch_days(lines)
    first_snowy, first_bare = first_looks(views)
    last_snowy, last_bare = Remembered.empty(size), Remembered.empty(size)
    view_days = [(view.day - start).days for view in views]
    seen = {day: float(view.clear.mean()) for day, view in zip(view_days, views, strict=True)}
    years = ", ".join(sorted({str(view.day.year) for view in views}))

    width, height = size, size + STRIP_HEIGHT_PX
    frame_days = [day + step / frames_per_day for day in range(day_count) for step in range(frames_per_day)]
    out.parent.mkdir(parents=True, exist_ok=True)
    commands = out.with_suffix(".dates.txt")
    date_commands(start, frame_days, commands)
    encoder = open_encoder(out, width, height, label_filters(start, day_count, width, height, method, years), commands)
    if encoder.stdin is None:
        raise RuntimeError("ffmpeg opened with no input pipe")

    before, after = Look.empty(size), Look.empty(size)
    next_view = 0  # views before this index are already in `before`
    started = time.monotonic()
    reported = started
    for number, now in enumerate(frame_days):
        while next_view < len(views) and view_days[next_view] <= now:
            view = views[next_view]
            before.take(view, view_days[next_view], view.clear)
            last_snowy.take(view, view.clear & view.snow)
            last_bare.take(view, view.clear & ~view.snow)
            next_view += 1
        stale = np.isnan(after.day) | (after.day < now)
        for index in range(next_view, len(views)):
            if not stale.any():
                break
            fresh = stale & views[index].clear
            after.take(views[index], view_days[index], fresh)
            stale &= ~fresh
        after.day[stale] = np.nan
        switch = switch_day(before, after, side, height_bin, switches)
        picture = frame_colors(now, before, after, method, switch)
        if method == Method.STORMS:
            picture = with_storm_events(
                picture, now, before, after, lines, side, height_bin,
                last_snowy.or_else(first_snowy), last_bare.or_else(first_bare),
            )  # fmt: skip
        strip = timeline_strip(width, day_count, now, seen, storms)
        encoder.stdin.write(np.concatenate([picture, strip]).tobytes())
        clock = time.monotonic()
        if clock - reported >= PROGRESS_EVERY_S or number == len(frame_days) - 1:
            reported = clock
            left = (clock - started) / (number + 1) * (len(frame_days) - number - 1)
            log.info("Frame %d of %d, about %.0f s left", number + 1, len(frame_days), left)
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError(f"ffmpeg failed writing {out}")
    log.info("Wrote %s", out)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("rasterio").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(prog="msh-year", description=__doc__)
    _ = parser.add_argument("--start", type=dt.date.fromisoformat, required=True)
    _ = parser.add_argument("--end", type=dt.date.fromisoformat, required=True)
    _ = parser.add_argument("--cache", type=Path, required=True, help="folder for each day's clear pixels")
    _ = parser.add_argument("--out", type=Path, required=True, help="folder for the video")
    _ = parser.add_argument("--method", type=Method, choices=list(Method), default=Method.BLEND)
    _ = parser.add_argument("--frames-per-day", type=int, default=1)
    args = parser.parse_args()
    start: dt.date = args.start
    end: dt.date = args.end
    frame = grid_frame(to_grid)
    elevation = load_elevation(frame, ELEVATION_DIR)
    views = clean(read_year(find_passes(start, end), frame, args.cache), elevation)
    weather = read_weather(start, end, args.cache) if args.method == Method.STORMS else None
    name = f"msh-{start.isoformat()}-to-{end.isoformat()}-{args.method}.mp4"
    render(
        views,
        start,
        (end - start).days + 1,
        elevation,
        frame,
        args.method,
        args.frames_per_day,
        Path(args.out) / name,
        weather,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
