"""Makes the shared files the SNOTEL station mockups draw from.

Run from the repo root with the pipeline's Python (numpy and rasterio):

    cd pipeline && uv run --offline python ../mockups/snotel-stations/build.py

Writes into mockups/snotel-stations/_shared/:
  data.js            this season's daily readings and the last two weeks' hourly
                     readings at the mountain's six SNOTEL stations (NRCS AWDB),
                     where each station sits, the sno-park estimates from the live
                     page, and the west to east skyline
  relief-light.webp  shaded relief of the mountain and the country east of it
  relief-dark.webp   the same for the dark page
  theme.js           the site's theme tokens (src/styles/global.css), handed to
                     the Tailwind browser build so the mockups can't drift from it

Give a folder as the one argument to keep the raw answers there and reuse them
on the next run (no requests when all four are present).

Sources, both already in docs/Data-sources.md: USDA NRCS SNOTEL (AWDB REST API)
and USGS 3DEP elevation. Three requests in all, spaced 20 s apart. Mockup
only: nothing here is read by the site or the refresh.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import transform

HERE = Path(__file__).resolve().parent
SHARED = HERE / "_shared"
REPO = HERE.parent.parent
MOUNTAIN = json.loads((REPO / "mountains" / "mt-st-helens.json").read_text())

USER_AGENT = "msh-weather (+https://msh-weather.nodecreek.com)"
AWDB = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
ESTIMATE_URL = "https://msh-weather.nodecreek.com/data/parts/estimate.json"
DEM_URL = (
    "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    "?bbox={},{},{},{}&bboxSR=32610&imageSR=32610&size={},{}&format=tiff&pixelType=F32&f=image"
)
REQUEST_GAP_S = 20
FETCH_TRIES = 4
HOURLY_DAYS = 14
DAILY_ELEMENTS = ("SNWD", "WTEQ", "PREC", "TMAX", "TMIN")
HOURLY_ELEMENTS = ("SNWD", "WTEQ", "PREC", "TOBS")
FEET_PER_METER = 3.28084
MILES_PER_KM = 0.621371

# A station the page does not use yet: Spirit Lake, on the north side (NRCS
# station list, read 2026-12-20). Mockup only until it joins the mountain's config.
EXTRA_STATIONS = [
    {"key": "sp", "name": "Spirit Lake", "triplet": "777:WA:SNTL", "lat": 46.26113, "lon": -122.1772, "elev_ft": 3520},
]
STATIONS = MOUNTAIN["stations"] + EXTRA_STATIONS

# The map's frame in UTM zone 10N meters: the mountain at the left, Surprise
# Lakes at the right, Spirit Lake near the top, Lone Butte Sno-Park near the
# bottom. 52 by 30.8 km.
MAP_WEST, MAP_EAST = 550_500.0, 602_500.0
MAP_SOUTH, MAP_NORTH = 5_096_500.0, 5_127_300.0
CELL_M = 40.0
MAP_W = int((MAP_EAST - MAP_WEST) / CELL_M)
MAP_H = int((MAP_NORTH - MAP_SOUTH) / CELL_M)

COMPASS = ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")


def log(message: str) -> None:
    print(f"{dt.datetime.now().isoformat(timespec='seconds')} {message}", flush=True)


CACHE = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def get(url: str, cache_name: str) -> bytes:
    """One fetch, kept in the cache folder when one was given."""
    kept = CACHE / cache_name if CACHE else None
    if kept and kept.exists():
        log(f"  reusing {kept}")
        return kept.read_bytes()
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, FETCH_TRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                body = response.read()
            break
        except urllib.error.HTTPError as error:
            # Both services answer 502 or 403 now and then; wait and ask again.
            if attempt == FETCH_TRIES:
                raise
            log(f"  {error.code} from {urllib.parse.urlsplit(url).netloc}, try {attempt} of {FETCH_TRIES}")
            time.sleep(REQUEST_GAP_S)
    if kept:
        kept.write_bytes(body)
    time.sleep(REQUEST_GAP_S)
    return body


def awdb(duration: str, elements: tuple[str, ...], begin: str, end: str) -> dict:
    """{triplet: {element: {date string: value}}} from NRCS AWDB."""
    query = urllib.parse.urlencode(
        {
            "stationTriplets": ",".join(s["triplet"] for s in STATIONS),
            "elements": ",".join(elements),
            "duration": duration,
            "beginDate": begin,
            "endDate": end,
        },
        quote_via=urllib.parse.quote,
        safe=":,",
    )
    out: dict = {}
    for station in json.loads(get(f"{AWDB}?{query}", f"awdb-{duration.lower()}-{len(STATIONS)}.json")):
        by_element = out.setdefault(station["stationTriplet"], {})
        for block in station.get("data", []):
            code = block["stationElement"]["elementCode"]
            by_element[code] = {
                v["date"]: v["value"] for v in block["values"] if v.get("value") is not None
            }
    return out


def utm(lat: float, lon: float) -> tuple[float, float]:
    east, north = transform("EPSG:4326", "EPSG:32610", [lon], [lat])
    return east[0], north[0]


def place(lat: float, lon: float, summit_en: tuple[float, float]) -> dict:
    """Where a point sits in the map's frame and from the summit."""
    east, north = utm(lat, lon)
    d_east, d_north = east - summit_en[0], north - summit_en[1]
    km = math.hypot(d_east, d_north) / 1000
    bearing = math.degrees(math.atan2(d_east, d_north)) % 360
    compass = COMPASS[int((bearing + 22.5) // 45) % 8]
    return {
        "fx": round((east - MAP_WEST) / (MAP_EAST - MAP_WEST), 4),
        "fy": round((MAP_NORTH - north) / (MAP_NORTH - MAP_SOUTH), 4),
        "miles": round(km * MILES_PER_KM, 1),
        "compass": compass,
    }


def shade(elevation_m: np.ndarray) -> np.ndarray:
    """Hillshade lit from the northwest, 0 to 1."""
    dy, dx = np.gradient(elevation_m * 1.6, CELL_M)
    slope = np.pi / 2 - np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    azimuth, altitude = np.radians(315), np.radians(45)
    lit = np.sin(altitude) * np.sin(slope) + np.cos(altitude) * np.cos(slope) * np.cos(
        azimuth - aspect
    )
    return np.clip(lit, 0, 1)


def tint(elevation_m: np.ndarray, lit: np.ndarray, low: tuple, high: tuple, depth: float):
    """Color by height between two colors, darkened by the shade."""
    feet = elevation_m * FEET_PER_METER
    t = np.clip((feet - 1000) / (7000 - 1000), 0, 1)[..., None]
    base = np.array(low)[None, None, :] * (1 - t) + np.array(high)[None, None, :] * t
    light = np.minimum((1 - depth) + depth * (lit[..., None] / 0.707), 1.06)
    return np.clip(base * light, 0, 255).astype(np.uint8)


def write_webp(path: Path, rgb: np.ndarray) -> None:
    with rasterio.open(
        path, "w", driver="WEBP", width=rgb.shape[1], height=rgb.shape[0], count=3, dtype="uint8",
        QUALITY=82,
    ) as out:
        out.write(np.moveaxis(rgb, 2, 0))
    aux = path.with_name(path.name + ".aux.xml")
    if aux.exists():
        aux.unlink()


def series(by_date: dict, keys: list[str]) -> list:
    return [by_date.get(k) for k in keys]


def main() -> None:
    SHARED.mkdir(exist_ok=True)
    today = dt.date.today()
    season_start = dt.date(today.year if today.month >= 10 else today.year - 1, 10, 1)

    log("1 of 4: daily readings from NRCS AWDB")
    daily = awdb("DAILY", DAILY_ELEMENTS, season_start.isoformat(), today.isoformat())

    log("2 of 4: hourly readings from NRCS AWDB")
    hourly_start = today - dt.timedelta(days=HOURLY_DAYS)
    hourly = awdb("HOURLY", HOURLY_ELEMENTS, f"{hourly_start} 00:00", f"{today} 23:00")

    log("3 of 4: the live page's sno-park estimates")
    estimate = json.loads(get(ESTIMATE_URL, "estimate.json"))

    log(f"4 of 4: {MAP_W} by {MAP_H} elevation grid from USGS 3DEP")
    tiff = SHARED / "elevation.tif"
    tiff.write_bytes(
        get(DEM_URL.format(MAP_WEST, MAP_SOUTH, MAP_EAST, MAP_NORTH, MAP_W, MAP_H), f"elevation-{MAP_H}.tif")
    )
    with rasterio.open(tiff) as source:
        elevation_m = source.read(1).astype(np.float64)
    tiff.unlink()
    lit = shade(elevation_m)
    write_webp(SHARED / "relief-light.webp", tint(elevation_m, lit, (190, 209, 221), (255, 255, 255), 0.6))
    write_webp(SHARED / "relief-dark.webp", tint(elevation_m, lit, (20, 32, 45), (74, 94, 114), 0.75))

    # The ground seen from the south with no perspective, every 200 m across:
    # the highest ground in each column of the map (the skyline) and the lowest
    # (the valley floors), so every station sits between the two.
    step = 5
    tops = elevation_m.max(axis=0) * FEET_PER_METER
    floors = elevation_m.min(axis=0) * FEET_PER_METER
    skyline = [
        [round(i / MAP_W, 4), round(float(tops[i : i + step].max()))] for i in range(0, MAP_W, step)
    ]
    valley = [
        [round(i / MAP_W, 4), round(float(floors[i : i + step].min()))] for i in range(0, MAP_W, step)
    ]

    summit = MOUNTAIN["summit"]
    summit_en = utm(summit["lat"], summit["lon"])
    days = [(season_start + dt.timedelta(days=i)).isoformat() for i in range((today - season_start).days + 1)]
    hours = [
        (dt.datetime.combine(hourly_start, dt.time()) + dt.timedelta(hours=i)).strftime("%Y-%m-%d %H:%M")
        for i in range((HOURLY_DAYS + 1) * 24)
    ]

    stations = []
    for s in STATIONS:
        d, h = daily[s["triplet"]], hourly[s["triplet"]]
        stations.append(
            {
                "key": s["key"],
                "name": s["name"],
                "elev_ft": s["elev_ft"],
                "site": s["triplet"].split(":")[0],
                **place(s["lat"], s["lon"], summit_en),
                "daily": {
                    "depth": series(d.get("SNWD", {}), days),
                    "water": series(d.get("WTEQ", {}), days),
                    "precip_total": series(d.get("PREC", {}), days),
                    "high": series(d.get("TMAX", {}), days),
                    "low": series(d.get("TMIN", {}), days),
                },
                "hourly": {
                    "depth": series(h.get("SNWD", {}), hours),
                    "water": series(h.get("WTEQ", {}), hours),
                    "precip_total": series(h.get("PREC", {}), hours),
                    "temp": series(h.get("TOBS", {}), hours),
                },
            }
        )

    points = {p["key"]: p for p in MOUNTAIN["points"]}
    parks = []
    for p in MOUNTAIN["parks"]:
        live = estimate["parks"][p["key"]]
        point = points[p["point"]]
        parks.append(
            {
                "key": p["key"],
                "name": p["name"],
                "elev_ft": p["elev_ft"],
                "estimate_in": live["now"],
                "give_or_take_in": live["err"],
                **place(point["lat"], point["lon"], summit_en),
            }
        )

    data = {
        "fetched_local": dt.datetime.now().isoformat(timespec="minutes"),
        "days": days,
        "hours": hours,
        "map": {"width_km": (MAP_EAST - MAP_WEST) / 1000, "height_km": (MAP_NORTH - MAP_SOUTH) / 1000},
        "summit": {
            "name": MOUNTAIN["name"],
            "elev_ft": summit["elev_ft"],
            **place(summit["lat"], summit["lon"], summit_en),
        },
        "skyline": skyline,
        "valley": valley,
        "parks": parks,
        "stations": stations,
    }
    out = SHARED / "data.js"
    out.write_text(
        "// Written by mockups/snotel-stations/build.py. Real readings, fetched "
        + data["fetched_local"]
        + ".\nwindow.SNOTEL_DATA = "
        + json.dumps(data, separators=(",", ":"))
        + ";\n"
    )
    theme = (REPO / "src" / "styles" / "global.css").read_text()
    (SHARED / "theme.js").write_text(
        "// Written by mockups/snotel-stations/build.py from src/styles/global.css.\n"
        "document.head.insertAdjacentHTML(\n  'beforeend',\n  '<style type=\"text/tailwindcss\">' + "
        + json.dumps(theme)
        + " + '</style>',\n);\n"
    )
    log(f"wrote {out.relative_to(REPO)} ({out.stat().st_size // 1024} KB) and two relief images")


if __name__ == "__main__":
    main()
