"""The mountain as it looks lately, from free Sentinel-2 images (plan 02).

    msh-satellite --out OUT_DIR --elevation GROUND_DIR [--mountain ID]
        writes satellite.webp, the top-down photos and satellite.json; GROUND_DIR
        holds the mountain's kept elevation, downloaded from the R2 bucket. The
        ground covered and the viewpoint are the mountain's config's "ground"
        (default mt-st-helens).

1. Finds every Sentinel-2 L2A pass over the mountain in the last DAYS_BACK days.
2. Builds one image where every pixel is its most recent clear pass
   (satellite_composite.py).
3. Lays it over USGS 3DEP elevation, kept in the R2 bucket rather than
   fetched from USGS (satellite_terrain.py), and renders it from the header skyline's
   viewpoint (satellite_render.py).
4. Writes the image and, for the page's age line, the share of the ground in
   view that each day's pass supplied.
5. Writes the composite itself, seen from straight above and cut to the kept
   circle, for the 3D view (plan 03; satellite_map.py), in SATELLITE_MAP_IMAGES'
   widths, and lists them in satellite.json.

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
from pipeline.mountain import Ground, LatLon, Mountain
from pipeline.mountain_read import config_path, read_mountain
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
    read_layer,
    to_grid,
    write_webp,
)
from pipeline.satellite_map import map_images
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
    GRID_CELL_M,
    MIN_SEEN_CLEAR_SHARE,
    SATELLITE_FILE,
    SATELLITE_IMAGE_FILE,
    SATELLITE_MAP_IMAGES,
    SHARE_DECIMALS,
    VIEW_SKY_ROWS,
    VIEW_STEP_M,
    VIEW_WIDTH_PX,
    Asset,
    MapImage,
    SatelliteField,
    Scene,
)
from pipeline.satellite_terrain import ElevationError, load_elevation
from pipeline.settings import DEFAULT_MOUNTAIN
from pipeline.web import SourceError, fetch_bytes

log = logging.getLogger("satellite")
RASTERIO_LOGGER = "rasterio"


@dataclass(frozen=True)
class Sources:
    """The edges (network and files), passed in so the tests can fake them."""

    fetch: Callable[[str], bytes]
    read_layer: Callable[[str, GridFrame, Sampling], NDArray[np.int32]]
    load_elevation: Callable[[GridFrame], NDArray[np.float32]]  # the kept ground, never fetched
    to_grid: Project


@dataclass(frozen=True)
class SatelliteView:
    image: NDArray[np.uint8]
    maps: list[NDArray[np.uint8]]  # one per SATELLITE_MAP_IMAGES entry, in its order
    summary: JsonObject
    clear_share: float


class TooCloudyError(Exception):
    """Too little of the ground in view had a clear pass to publish."""


def grid_frame(project: Project, ground: Ground) -> GridFrame:
    """The square grid ground.grid_half_m each way from the mountain's center."""
    center = ground.center
    half = ground.grid_half_m
    x, y = project(np.array([center.lon]), np.array([center.lat]))
    return GridFrame(
        west=float(x.take(0)) - half,
        north=float(y.take(0)) + half,
        cell_m=GRID_CELL_M,
        size=round(2 * half / GRID_CELL_M),
    )


def scene_for(mountain: Mountain) -> Scene:
    """The still's view: from the mountain's header viewpoint, aimed at its summit."""
    ground = mountain.ground
    return Scene(
        summit=LatLon(mountain.summit.lat, mountain.summit.lon),
        center=ground.center,
        viewpoint=ground.view.viewpoint,
        eye_m=ground.view.eye_m,
        radius_m=ground.radius_m,
        half_width_deg=ground.view.half_width_deg,
        width_px=VIEW_WIDTH_PX,
        sky_rows=VIEW_SKY_ROWS,
        step_m=VIEW_STEP_M,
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


def render_terrain(frame: GridFrame, sources: Sources, scene: Scene) -> ViewMap:
    elevation = sources.load_elevation(frame)
    log.info("Rendering from the skyline viewpoint")
    terrain = Terrain(elevation=elevation, frame=frame, to_grid=sources.to_grid)
    return render_view(scene, terrain)


def map_entry(image: MapImage, rgba: NDArray[np.uint8]) -> JsonObject:
    height, width, _ = cast("tuple[int, int, int]", rgba.shape)
    return {
        SatelliteField.IMAGE: image.file,
        SatelliteField.WIDTH: width,
        SatelliteField.HEIGHT: height,
    }


def make_view(sources: Sources, now: dt.datetime, mountain: Mountain) -> SatelliteView:
    frame = grid_frame(sources.to_grid, mountain.ground)
    passes = parse_passes(sources.fetch(search_url(mountain.ground, now.date())))
    log.info("%d passes in the last %d days", len(passes), DAYS_BACK)
    composite = build_composite(passes, frame, sources)
    view = render_terrain(frame, sources, scene_for(mountain))
    seen_pass = seen_values(view, composite.pass_index)
    never_clear = np.count_nonzero(np.equal(seen_pass, NO_PASS)) / seen_pass.size
    height, width = cast("tuple[int, int]", view.hit.shape)
    colors = shown_colors(composite)
    maps = map_images(
        colors,
        mountain.ground.radius_m / frame.cell_m,
        tuple(image.cells_per_px for image in SATELLITE_MAP_IMAGES),
    )
    summary: JsonObject = {
        SatelliteField.MADE_UTC: now.astimezone(dt.UTC).isoformat(timespec="minutes"),
        SatelliteField.IMAGE: SATELLITE_IMAGE_FILE,
        SatelliteField.WIDTH: width,
        SatelliteField.HEIGHT: height,
        SatelliteField.DAYS_BACK: DAYS_BACK,
        SatelliteField.PASSES: pass_shares(seen_pass, passes),
        SatelliteField.NEVER_CLEAR_SHARE: round(never_clear, SHARE_DECIMALS),
        SatelliteField.MAPS: [
            map_entry(image, rgba) for image, rgba in zip(SATELLITE_MAP_IMAGES, maps, strict=True)
        ],
    }
    image = paint(view, colors)
    return SatelliteView(image=image, maps=maps, summary=summary, clear_share=1.0 - never_clear)


def publish(view: SatelliteView, out: Path) -> None:
    if view.clear_share < MIN_SEEN_CLEAR_SHARE:
        clear = f"Only {view.clear_share:.0%} of the ground in view had a clear pass"
        needed = f"under {MIN_SEEN_CLEAR_SHARE:.0%}; keeping the live image"
        raise TooCloudyError(f"{clear} in {DAYS_BACK} days, {needed}")
    out.mkdir(parents=True, exist_ok=True)
    write_webp(out / SATELLITE_IMAGE_FILE, view.image)
    for image, rgba in zip(SATELLITE_MAP_IMAGES, view.maps, strict=True):
        write_webp(out / image.file, rgba)
    _ = (out / SATELLITE_FILE).write_text(json.dumps(view.summary, indent=1) + "\n")


def run(out: Path, sources: Sources, now: dt.datetime, mountain: Mountain) -> int:
    try:
        view = make_view(sources, now, mountain)
        publish(view, out)
    except (SourceError, ShapeError, RasterError, ElevationError, TooCloudyError) as error:
        log.error("Satellite view not written: %s", error)  # noqa: TRY400 (the message is the whole story)
        return 1
    written = [
        SATELLITE_IMAGE_FILE,
        *(image.file for image in SATELLITE_MAP_IMAGES),
        SATELLITE_FILE,
    ]
    log.info("Wrote %s to %s", ", ".join(written), out)
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # rasterio logs a line per read at INFO (which AWS session it uses).
    logging.getLogger(RASTERIO_LOGGER).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(prog="msh-satellite", description=__doc__)
    _ = parser.add_argument("--out", type=Path, required=True, help="folder to write into")
    _ = parser.add_argument(
        "--elevation", type=Path, required=True, help="folder holding the kept elevation"
    )
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    args = parser.parse_args(argv)
    mountain = read_mountain(config_path(str(args.mountain)))  # pyright: ignore[reportAny]
    out = Path(str(args.out))  # pyright: ignore[reportAny]
    elevation_dir = Path(str(args.elevation))  # pyright: ignore[reportAny]
    sources = Sources(
        fetch=fetch_bytes,
        read_layer=read_layer,
        load_elevation=lambda frame: load_elevation(frame, elevation_dir),
        to_grid=to_grid,
    )
    return run(out, sources, dt.datetime.now(dt.UTC), mountain)
