"""The mountain as it looks lately, from free Sentinel-2 images (plan 02).

    msh-satellite --out OUT_DIR    writes OUT_DIR/satellite.webp and OUT_DIR/satellite.json

1. Finds every Sentinel-2 L2A pass over the mountain in the last DAYS_BACK days.
2. Builds one image where every pixel is its most recent clear pass
   (satellite_composite.py).
3. Lays it over USGS 3DEP elevation and renders it from the header skyline's
   viewpoint (satellite_render.py).
4. Writes the image and, for the page's age line, the share of the ground in
   view that each day's pass supplied.

Exits 1, writing nothing, when a source fails or when less than
MIN_SEEN_CLEAR_SHARE of the ground in view had a clear pass; the live image
then stays. Credit for the image: "Contains modified Copernicus Sentinel data".
"""

import argparse
import datetime as dt
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
from numpy.typing import NDArray

from pipeline.json_shape import JsonObject, ShapeError
from pipeline.satellite_composite import (
    NO_PASS,
    ColorBands,
    Composite,
    SceneLayers,
    add_pass,
    empty_composite,
    open_and_clear,
    shown_colors,
)
from pipeline.satellite_files import (
    RasterError,
    Sampling,
    read_elevation,
    read_layer,
    to_grid,
    write_webp,
)
from pipeline.satellite_render import (
    GridFrame,
    Project,
    Terrain,
    ViewMap,
    paint,
    render_view,
    seen_values,
)
from pipeline.satellite_search import Pass, parse_passes, search_url
from pipeline.satellite_settings import (
    DAYS_BACK,
    DEM_URL,
    GRID_CELL_M,
    GRID_HALF_M,
    MIN_SEEN_CLEAR_SHARE,
    MSH_SCENE,
    SATELLITE_FILE,
    SATELLITE_IMAGE_FILE,
    SHARE_DECIMALS,
    Asset,
    SatelliteField,
)
from pipeline.web import SourceError, fetch_bytes

log = logging.getLogger("satellite")
RASTERIO_LOGGER = "rasterio"


@dataclass(frozen=True)
class Sources:
    """The edges (network and files), passed in so the tests can fake them."""

    fetch: Callable[[str], bytes]
    read_layer: Callable[[str, GridFrame, Sampling], NDArray[np.int32]]
    read_elevation: Callable[[bytes, GridFrame], NDArray[np.float32]]
    to_grid: Project


@dataclass(frozen=True)
class SatelliteView:
    image: NDArray[np.uint8]
    summary: JsonObject
    clear_share: float


class TooCloudyError(Exception):
    """Too little of the ground in view had a clear pass to publish."""


def grid_frame(project: Project) -> GridFrame:
    summit = MSH_SCENE.summit
    x, y = project(np.array([summit.lon]), np.array([summit.lat]))
    return GridFrame(
        west=float(x.take(0)) - GRID_HALF_M,
        north=float(y.take(0)) + GRID_HALF_M,
        cell_m=GRID_CELL_M,
        size=round(2 * GRID_HALF_M / GRID_CELL_M),
    )


def build_composite(passes: list[Pass], frame: GridFrame, sources: Sources) -> Composite:
    composite = empty_composite(frame.size)
    for number, found in enumerate(passes):

        def layer(asset: Asset, sampling: Sampling, found: Pass = found) -> NDArray[np.int32]:
            return sources.read_layer(found.hrefs[asset], frame, sampling)

        layers = SceneLayers(
            scene=layer(Asset.SCENE, Sampling.NEAREST), cloud=layer(Asset.CLOUD, Sampling.BILINEAR)
        )
        if not open_and_clear(composite, layers).any():
            log.info("%s: nothing new and clear", found.id)
            continue
        bands = ColorBands(
            red=layer(Asset.RED, Sampling.BILINEAR),
            green=layer(Asset.GREEN, Sampling.BILINEAR),
            blue=layer(Asset.BLUE, Sampling.BILINEAR),
            swir=layer(Asset.SWIR16, Sampling.BILINEAR),
        )
        filled = add_pass(composite, number, layers, bands)
        log.info("%s: filled %.1f%% of the grid", found.id, 100 * float(filled.mean()))
    return composite


def pass_shares(seen_pass: NDArray[np.int32], passes: list[Pass]) -> list[JsonObject]:
    """Each day's share of the ground in view, newest first, leaving out days that gave none."""
    counts = np.bincount(seen_pass[np.not_equal(seen_pass, NO_PASS)], minlength=len(passes))
    by_day: dict[dt.date, int] = {}
    for found, count in zip(passes, counts.tolist(), strict=True):
        by_day[found.day] = by_day.get(found.day, 0) + int(count)
    return [
        {
            SatelliteField.DATE: day.isoformat(),
            SatelliteField.SHARE: round(count / seen_pass.size, SHARE_DECIMALS),
        }
        for day, count in sorted(by_day.items(), reverse=True)
        if count
    ]


def render_terrain(frame: GridFrame, sources: Sources) -> ViewMap:
    west, south, east, north = frame.bounds()
    dem_url = DEM_URL.format(west=west, south=south, east=east, north=north, size=frame.size)
    log.info("Fetching USGS 3DEP elevation")
    elevation = sources.read_elevation(sources.fetch(dem_url), frame)
    log.info("Rendering from the skyline viewpoint")
    terrain = Terrain(elevation=elevation, frame=frame, to_grid=sources.to_grid)
    return render_view(MSH_SCENE, terrain)


def make_view(sources: Sources, now: dt.datetime) -> SatelliteView:
    frame = grid_frame(sources.to_grid)
    passes = parse_passes(sources.fetch(search_url(MSH_SCENE.summit, now.date())))
    log.info("%d passes in the last %d days", len(passes), DAYS_BACK)
    composite = build_composite(passes, frame, sources)
    view = render_terrain(frame, sources)
    seen_pass = seen_values(view, composite.pass_index)
    never_clear = np.count_nonzero(np.equal(seen_pass, NO_PASS)) / seen_pass.size
    height, width = cast("tuple[int, int]", view.hit.shape)
    summary: JsonObject = {
        SatelliteField.MADE_UTC: now.astimezone(dt.UTC).isoformat(timespec="minutes"),
        SatelliteField.IMAGE: SATELLITE_IMAGE_FILE,
        SatelliteField.WIDTH: width,
        SatelliteField.HEIGHT: height,
        SatelliteField.DAYS_BACK: DAYS_BACK,
        SatelliteField.PASSES: pass_shares(seen_pass, passes),
        SatelliteField.NEVER_CLEAR_SHARE: round(never_clear, SHARE_DECIMALS),
    }
    image = paint(view, shown_colors(composite))
    return SatelliteView(image=image, summary=summary, clear_share=1.0 - never_clear)


def publish(view: SatelliteView, out: Path) -> None:
    if view.clear_share < MIN_SEEN_CLEAR_SHARE:
        clear = f"Only {view.clear_share:.0%} of the ground in view had a clear pass"
        needed = f"under {MIN_SEEN_CLEAR_SHARE:.0%}; keeping the live image"
        raise TooCloudyError(f"{clear} in {DAYS_BACK} days, {needed}")
    out.mkdir(parents=True, exist_ok=True)
    write_webp(out / SATELLITE_IMAGE_FILE, view.image)
    _ = (out / SATELLITE_FILE).write_text(json.dumps(view.summary, indent=1) + "\n")


def run(out: Path, sources: Sources, now: dt.datetime) -> int:
    try:
        view = make_view(sources, now)
        publish(view, out)
    except (SourceError, ShapeError, RasterError, TooCloudyError) as error:
        log.error("Satellite view not written: %s", error)  # noqa: TRY400 (the message is the whole story)
        return 1
    log.info("Wrote %s and %s to %s", SATELLITE_IMAGE_FILE, SATELLITE_FILE, out)
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # rasterio logs a line per read at INFO (which AWS session it uses).
    logging.getLogger(RASTERIO_LOGGER).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(prog="msh-satellite", description=__doc__)
    _ = parser.add_argument("--out", type=Path, required=True, help="folder to write into")
    args = parser.parse_args(argv)
    out = Path(str(args.out))  # pyright: ignore[reportAny]
    sources = Sources(
        fetch=fetch_bytes, read_layer=read_layer, read_elevation=read_elevation, to_grid=to_grid
    )
    return run(out, sources, dt.datetime.now(dt.UTC))
