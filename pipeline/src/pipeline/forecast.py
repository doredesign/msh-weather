"""Multi-model forecast for Mount St. Helens and the two sno-parks.

Pulls raw output from five sources, works each one out at the summit and at
each sno-park, and writes forecast.json with the middle value (median) and
the full range across models for every period, so disagreement shows up as a
wide range instead of being averaged away.

Sources (all free, no keys):
  GFS 0.25 deg  NOAA, via the NOMADS grib filter (point subset)
  ECMWF IFS     ECMWF open data 0.25 deg (byte-range download of the needed fields)
  ECMWF AIFS    ECMWF's machine-learning model, same open data portal
  HRRR 3 km     NOAA, via the NOMADS grib filter (first 48 h only)
  NWS           National Weather Service gridpoint forecast (forecaster-edited blend)
Plus the NWS Portland Area Forecast Discussion (Cascades paragraphs, verbatim)
and SNOTEL precipitation/depth, appended to forecast_log.json for later
calibration of model snow against what actually fell.

Usage: msh-forecast [--mountain ID] [--out forecast.json] [--log forecast_log.json] [--notes forecasters.json]
                    [--rows rows.json] [--nrcs-down nrcs-down.txt]
Needs the pipeline's `forecast` dependency group (numpy, pygrib).
"""
# MOVED UNCHANGED from reference/artifact-2026-12-02/tools/forecast.py.txt.
# The forecast math is the artifact's; it changes only through a plan
# (CLAUDE.md). The only edits, all allowed by plan 01 and docs/Data-sources.md:
#   1. The User-Agent is the site's (settings.USER_AGENT).
#   2. Every NOMADS grib filter request waits its turn, 10 s after the previous
#      one finished (request_spacing.py), as NOMADS asks.
#   3. GRIB downloads go to the system temp folder, not a fixed path.
#   4. The usage line above and the shebang, since it now runs as msh-forecast.
#   5. Every file is closed after reading or writing (pathlib), so the tests'
#      strict warnings pass; the bytes written are the same.
#   6. A period's wind direction is the most common one across the models, a
#      tie going to the first model in model order. It was taken from a set,
#      so a tie went whichever way Python's per-process string hashing put
#      first, and the same data could show S in one run and SSE in the next.
#   7. Plan 08: the mountain's points, stations, levels, NOMADS boxes, NWS
#      office and access page come from its config (mountains/<id>.json), with
#      every point's NWS grid cell chosen once there (ADR-0021), the SNOTEL log
#      request ending on the UTC date (it was the machine's local date, UTC on
#      GitHub's runners, so a refresh asks for the same days as before), and
#      the clock is passed in, so tests/test_golden.py can pin
#      forecast.json and the log byte for byte. No formula changed.
#   8. Plan 11, stage D: the Bivouac page is read by bivouac.py (the same
#      patterns, now checked in full, and every field a value or a named
#      null), and forecast.json always has its access field, empty when the
#      page could not be fetched, since the page requires the field.
#   9. Plan 13, stage A: with --rows, each source's own steps at every station
#      and sno-park (the rows the day's numbers are summed from) are written to
#      a file of their own for the source log. No formula changed, and without
#      the flag nothing is written: forecast.json and the log are the same bytes.
#  10. ADR-0036: the SNOTEL readings for the log are asked for as every other
#      step asks NRCS, three tries 20 s apart, and not at all once an earlier
#      try in the refresh found it down (--nrcs-down).
# It is excluded from Ruff, basedpyright and coverage (pyproject.toml) until a
# later step refactors it under the strict checks.
import argparse, json, math, os, re, tempfile, time, statistics as st, datetime as dt
import concurrent.futures as cf, urllib.request
from collections.abc import Callable
from http.client import HTTPException
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pygrib

from pipeline.bivouac import access_json, read_bivouac
from pipeline.mountain import Box, Mountain, Summit
from pipeline.mountain_read import config_path, read_mountain
from pipeline.nrcs_outage import ask_unless_down
from pipeline.request_spacing import RequestSpacing
from pipeline.settings import DEFAULT_MOUNTAIN, FETCH_TIMEOUT_S, GRIB_FILTER_SPACING_S, GRIB_FILTER_URL_PREFIX, USER_AGENT
from pipeline.source_log_settings import RowsField, Source
from pipeline.station_readings import Fetch, with_retries
from pipeline.web import SourceError

PT = ZoneInfo("America/Los_Angeles")
UTC = dt.timezone.utc
UA = {"User-Agent": USER_AGENT}
GRIB_FILTER_TURNS = RequestSpacing(GRIB_FILTER_URL_PREFIX, GRIB_FILTER_SPACING_S, time.monotonic, time.sleep)
GRIB_DIR = tempfile.gettempdir()



def model_points(mountain: Mountain) -> dict[str, dict[str, object]]:
    """Every place the models are read at: the config's points, then its SNOTEL stations."""
    points = {p.key: {"lat": p.lat, "lon": p.lon, "nws": p.nws_grid} for p in mountain.points}
    for st_ in mountain.stations:
        points[st_.key] = {"lat": st_.lat, "lon": st_.lon, "nws": st_.nws_grid}
    return points


FT = 0.3048
# Elevation bands shown in the mountain forecast, from the config. The first is
# the summit. A base level with a season is the one in use in that season.
def mountain_levels(mountain):
    levels = []
    for L in mountain.levels:
        level = {"id": L.id, "name": L.name, "place": L.place, "point": L.point, "elev_ft": L.elev_ft}
        if L.season is not None:
            level["season"] = str(L.season)
        levels.append(level)
    return levels


SURFACE_WIND_BELOW_FT = 4500   # below this, use 10 m winds (what you feel at a trailhead), not free-air winds
LAPSE = 0.0065          # K per m, used only to nudge a temperature a short way up or down
GFS_HOURS = range(0, 145, 3)
HRRR_HOURS = range(0, 49, 3)   # 3-hourly is all the charts use, and NOMADS is slow
ECMWF_HOURS = range(0, 145, 3)
AIFS_HOURS = range(0, 145, 6)


# ------------------------------------------------------------------ helpers
def get(url, rng=None, timeout=60, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            if rng:
                req.add_header("Range", f"bytes={rng[0]}-{rng[0] + rng[1] - 1}")
            with GRIB_FILTER_TURNS.turn(url):
                return urllib.request.urlopen(req, timeout=timeout).read()
        except Exception as e:
            err = e
            time.sleep(2 + 3 * i)
    raise err


def exists(url):
    try:
        get(url, rng=(0, 1), timeout=20, tries=1)
        return True
    except Exception:
        return False


def prefetch(jobs, workers=4):
    """Download (url, path) pairs a few at a time; the NOMADS filters are slow per file, not per hit."""
    def one(job):
        url, path = job
        Path(path).write_bytes(get(url, timeout=120))
    with cf.ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, jobs))


_GRID_CACHE = {}


def _grid(msg):
    """1-D lats/lons (ascending) and values for a regular lat/lon message, decoded once."""
    key = (msg["Ni"], msg["Nj"], msg["latitudeOfFirstGridPointInDegrees"], msg["longitudeOfFirstGridPointInDegrees"])
    if key not in _GRID_CACHE:
        la, lo = msg.latlons()
        lo = np.where(lo > 180, lo - 360, lo)
        _GRID_CACHE[key] = (la[:, 0], lo[0])
    lats, lons = _GRID_CACHE[key]
    vals = msg.values
    if lats[0] > lats[-1]:
        lats, vals = lats[::-1], vals[::-1]
    return lats, lons, vals


def bilinear_many(msg, points):
    """Bilinear values at several (lat, lon) points from one decode of the message."""
    lats, lons, vals = _grid(msg)
    out = []
    for lat, lon in points:
        i = int(np.clip(np.searchsorted(lats, lat) - 1, 0, len(lats) - 2))
        j = int(np.clip(np.searchsorted(lons, lon) - 1, 0, len(lons) - 2))
        y = (lat - lats[i]) / (lats[i + 1] - lats[i]); x = (lon - lons[j]) / (lons[j + 1] - lons[j])
        out.append(float(vals[i, j] * (1 - x) * (1 - y) + vals[i, j + 1] * x * (1 - y)
                         + vals[i + 1, j] * (1 - x) * y + vals[i + 1, j + 1] * x * y))
    return out


def bilinear(msg, lat, lon):
    return bilinear_many(msg, [(lat, lon)])[0]


def idw4(msg, lat, lon):
    """Inverse-distance value from the 4 nearest points (for the HRRR's curved grid)."""
    la, lo = msg.latlons()
    lo = np.where(lo > 180, lo - 360, lo)
    d = (la - lat) ** 2 + ((lo - lon) * math.cos(math.radians(lat))) ** 2
    idx = np.argsort(d.ravel())[:4]
    w = 1 / np.sqrt(d.ravel()[idx] + 1e-12)
    return float((msg.values.ravel()[idx] * w).sum() / w.sum())


def profile_at(prof, z):
    """Interpolate T (C), u, v (m/s) at height z (m) from [(height, T, u, v), ...]."""
    prof = sorted(p for p in prof if None not in p)
    if not prof:
        return None
    zs = [p[0] for p in prof]
    if z <= zs[0]:      # below the lowest level: extend with a standard lapse rate
        _, t, u, v = prof[0]
        return t + (zs[0] - z) * LAPSE, u, v
    if z >= zs[-1]:
        _, t, u, v = prof[-1]
        return t - (z - zs[-1]) * LAPSE, u, v
    return tuple(float(np.interp(z, zs, [p[k] for p in prof])) for k in (1, 2, 3))


def freezing_level(prof, t_sfc=None, z_sfc=None):
    pts = sorted(p[:2] for p in prof if None not in p)
    if t_sfc is not None:
        pts = sorted(pts + [(z_sfc, t_sfc)])
    for (z1, t1), (z2, t2) in zip(pts, pts[1:]):
        if t1 >= 0 > t2:
            return z1 + (z2 - z1) * t1 / (t1 - t2)
    if pts and pts[0][1] < 0:
        return pts[0][0]   # already below freezing at the lowest level
    return None


def kuchera_ratio(prof, z, t_point):
    """Snow-to-liquid ratio (Kuchera method): colder columns give fluffier snow."""
    temps = [t_point] + [p[1] for p in prof if p[0] >= z and None not in p]
    tmax = max(temps) + 273.15
    r = 12 + (271.16 - tmax) if tmax <= 271.16 else 12 + 2 * (271.16 - tmax)
    return min(25.0, max(4.0, r))


def snow_fraction(t):
    """Share of precipitation falling as snow, from air temperature at the spot (C)."""
    return 1.0 if t <= 0.5 else 0.0 if t >= 2.5 else (2.5 - t) / 2.0


# ------------------------------------------------------------------ GFS
def latest_gfs(now: dt.datetime) -> dt.datetime:
    for back in range(0, 30, 6):
        t = now - dt.timedelta(hours=back)
        cyc = (t.hour // 6) * 6
        d = t.strftime("%Y%m%d")
        url = f"https://nomads.ncep.noaa.gov/pub/data/nccf/com/gfs/prod/gfs.{d}/{cyc:02d}/atmos/gfs.t{cyc:02d}z.pgrb2.0p25.f144.idx"
        if exists(url):
            return dt.datetime.strptime(d, "%Y%m%d").replace(hour=cyc, tzinfo=UTC)
    raise RuntimeError("no complete GFS run found")


def fetch_gfs(init: dt.datetime, POINTS: dict[str, dict[str, object]], box: Box) -> dict[str, list[object]]:
    lev = "".join(f"&lev_{p}_mb=on" for p in (500, 600, 650, 700, 750, 800, 850, 900, 925, 950))
    var = "&var_HGT=on&var_TMP=on&var_UGRD=on&var_VGRD=on&var_APCP=on"
    # GFS longitudes run 0 to 360 degrees east
    sub = f"&subregion=&toplat={box.north}&bottomlat={box.south}&leftlon={box.west + 360}&rightlon={box.east + 360}"
    d, c = init.strftime("%Y%m%d"), init.hour
    out = {k: [] for k in POINTS}
    base = {k: 0.0 for k in POINTS}   # precip total at the start of the current 6 h block
    prefetch([(f"https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl?dir=%2Fgfs.{d}%2F{c:02d}%2Fatmos"
               f"&file=gfs.t{c:02d}z.pgrb2.0p25.f{fh:03d}{lev}&lev_surface=on&lev_10_m_above_ground=on{var}{sub}",
               os.path.join(GRIB_DIR, f"gfs_{fh:03d}.grb")) for fh in GFS_HOURS])
    for fh in GFS_HOURS:
        block = ((fh - 1) // 6) * 6 if fh else 0
        msgs = list(pygrib.open(os.path.join(GRIB_DIR, f"gfs_{fh:03d}.grb")))
        keys = list(POINTS); pts = [(POINTS[k]["lat"], POINTS[k]["lon"]) for k in keys]
        at = [dict(zip(keys, bilinear_many(m, pts))) for m in msgs]   # decode each field once
        for k, p in POINTS.items():
            levels = {}
            tp = None
            w10 = {}
            for m, mv in zip(msgs, at):
                if m.typeOfLevel == "isobaricInhPa":
                    levels.setdefault(m.level, {})[m.shortName] = mv[k]
                elif m.typeOfLevel == "heightAboveGround" and m.shortName in ("10u", "10v"):
                    w10[m.shortName] = mv[k]
                elif m.shortName == "tp" and "-" in str(m.stepRange):
                    a, b = map(int, str(m.stepRange).split("-"))
                    if a == block and b == fh:
                        tp = mv[k]
            prof = [(L["gh"], L["t"] - 273.15, L["u"], L["v"]) for L in levels.values() if {"gh", "t", "u", "v"} <= set(L)]
            # GFS precip comes in buckets that restart every 6 h (0-3, 0-6, 6-9, 6-12, ...)
            precip_acc = base[k] + (tp or 0.0)
            if fh and fh % 6 == 0:
                base[k] = precip_acc
            out[k].append({"valid": init + dt.timedelta(hours=fh), "prof": prof, "acc": precip_acc,
                           "w10": (w10["10u"], w10["10v"]) if len(w10) == 2 else None})
    return out


# ------------------------------------------------------------------ ECMWF (IFS + AIFS)
ECMWF = "https://data.ecmwf.int/forecasts"


def latest_ecmwf(model_path: str, last_step: int, now: dt.datetime) -> dt.datetime:
    for back in range(0, 36, 6):
        t = now - dt.timedelta(hours=back)
        cyc = (t.hour // 6) * 6
        d = t.strftime("%Y%m%d")
        url = f"{ECMWF}/{d}/{cyc:02d}z/{model_path}/{d}{cyc:02d}0000-{last_step}h-oper-fc.index"
        if exists(url):
            return dt.datetime.strptime(d, "%Y%m%d").replace(hour=cyc, tzinfo=UTC)
    raise RuntimeError(f"no complete {model_path} run found")


def fetch_ecmwf_step(model_path, init, step, POINTS):
    d, c = init.strftime("%Y%m%d"), init.hour
    stem = f"{ECMWF}/{d}/{c:02d}z/{model_path}/{d}{c:02d}0000-{step}h-oper-fc"
    idx = [json.loads(l) for l in get(stem + ".index").decode().splitlines() if l.strip()]
    want = [x for x in idx if (x.get("levtype") == "pl" and x["param"] in ("gh", "t", "u", "v")
                               and x.get("levelist") in ("925", "850", "700", "600", "500"))
            or (x.get("levtype") == "sfc" and x["param"] in ("tp", "10u", "10v"))]
    vals = {k: {} for k in POINTS}
    keys = list(POINTS)
    for x in want:
        m = pygrib.fromstring(get(stem + ".grib2", (x["_offset"], x["_length"])))
        for k, v in zip(keys, bilinear_many(m, [(POINTS[k]["lat"], POINTS[k]["lon"]) for k in keys])):
            if x["param"] == "tp":
                # IFS gives metres of water, AIFS gives kg/m2 (= mm)
                vals[k]["tp"] = v * 1000 if m.units in ("m",) else v
            elif x["param"] in ("10u", "10v"):
                vals[k][x["param"]] = v
            else:
                vals[k].setdefault(x["levelist"], {})[x["param"]] = v
    return step, vals


def fetch_ecmwf(model_path: str, init: dt.datetime, hours: tuple[int, ...] | range, POINTS: dict[str, dict[str, object]]) -> dict[str, list[object]]:
    out = {k: [] for k in POINTS}
    with cf.ThreadPoolExecutor(8) as ex:
        res = dict(ex.map(lambda s: fetch_ecmwf_step(model_path, init, s, POINTS), hours))
    for s in hours:
        for k in POINTS:
            v = res[s][k]
            prof = [(L["gh"], L["t"] - 273.15, L["u"], L["v"]) for lev, L in v.items()
                    if isinstance(L, dict) and {"gh", "t", "u", "v"} <= set(L)]
            out[k].append({"valid": init + dt.timedelta(hours=s), "prof": prof, "acc": v.get("tp", 0.0),
                           "w10": (v["10u"], v["10v"]) if "10u" in v and "10v" in v else None})
    return out


# ------------------------------------------------------------------ HRRR
def latest_hrrr(now: dt.datetime) -> dt.datetime:
    for back in range(0, 30, 6):
        t = now - dt.timedelta(hours=back)
        cyc = (t.hour // 6) * 6
        d = t.strftime("%Y%m%d")
        url = f"https://nomads.ncep.noaa.gov/pub/data/nccf/com/hrrr/prod/hrrr.{d}/conus/hrrr.t{cyc:02d}z.wrfsfcf48.grib2.idx"
        if exists(url):
            return dt.datetime.strptime(d, "%Y%m%d").replace(hour=cyc, tzinfo=UTC)
    raise RuntimeError("no complete HRRR run found")


def hrrr_rotate(u, v, lon):
    """HRRR winds are relative to its Lambert grid; turn them to true north/east."""
    a = math.sin(math.radians(38.5)) * math.radians(lon + 97.5)
    return math.cos(a) * u + math.sin(a) * v, -math.sin(a) * u + math.cos(a) * v


def fetch_hrrr(init: dt.datetime, POINTS: dict[str, dict[str, object]], box: Box) -> dict[str, list[object]]:
    d, c = init.strftime("%Y%m%d"), init.hour
    q = ("lev_700_mb=on&lev_850_mb=on&lev_surface=on&lev_2_m_above_ground=on&lev_10_m_above_ground=on"
         "&var_HGT=on&var_TMP=on&var_UGRD=on&var_VGRD=on&var_APCP=on"
         f"&subregion=&toplat={box.north}&bottomlat={box.south}&leftlon={box.west}&rightlon={box.east}")
    out = {k: [] for k in POINTS}
    prefetch([(f"https://nomads.ncep.noaa.gov/cgi-bin/filter_hrrr_2d.pl?dir=%2Fhrrr.{d}%2Fconus&file=hrrr.t{c:02d}z.wrfsfcf{fh:02d}.grib2&{q}",
               os.path.join(GRIB_DIR, f"hrrr_{fh:02d}.grb")) for fh in HRRR_HOURS])
    for fh in HRRR_HOURS:
        msgs = list(pygrib.open(os.path.join(GRIB_DIR, f"hrrr_{fh:02d}.grb")))
        for k, p in POINTS.items():
            levels, t2, orog, tp, w10 = {}, None, None, 0.0, {}
            for m in msgs:
                if m.typeOfLevel == "isobaricInhPa":
                    levels.setdefault(m.level, {})[m.shortName] = idw4(m, p["lat"], p["lon"])
                elif m.typeOfLevel == "heightAboveGround" and m.shortName in ("10u", "10v"):
                    w10[m.shortName] = idw4(m, p["lat"], p["lon"])
                elif m.shortName in ("2t", "t") and m.typeOfLevel == "heightAboveGround":
                    t2 = idw4(m, p["lat"], p["lon"]) - 273.15
                elif m.shortName == "orog":
                    orog = idw4(m, p["lat"], p["lon"])
                elif m.shortName == "tp" and str(m.stepRange).startswith("0-"):
                    tp = idw4(m, p["lat"], p["lon"])
            prof = []
            for L in levels.values():
                if {"gh", "t", "u", "v"} <= set(L):
                    ue, ve = hrrr_rotate(L["u"], L["v"], p["lon"])
                    prof.append((L["gh"], L["t"] - 273.15, ue, ve))
            if t2 is not None and orog is not None:
                # 2 m temperature on HRRR's 3 km terrain: the best low-elevation signal it has
                lowest = min(prof)[0] if prof else 9e9
                if orog < lowest:
                    w = min(prof) if prof else (orog, t2, 0, 0)
                    prof.append((orog + 2, t2, w[2], w[3]))
            out[k].append({"valid": init + dt.timedelta(hours=fh), "prof": prof, "acc": tp,
                           "w10": hrrr_rotate(w10["10u"], w10["10v"], p["lon"]) if len(w10) == 2 else None})
    return out


# ------------------------------------------------------------------ NWS gridpoint
def parse_valid(v):
    start, dur = v.split("/")
    t = dt.datetime.fromisoformat(start)
    d = dur[1:]
    dpart, tpart = (d.split("T") + [""])[:2] if "T" in d else (d, "")
    hours = 24 * int(dpart[:-1]) if dpart.endswith("D") else 0
    for num, unit in re.findall(r"(\d+)([HM])", tpart):
        if unit == "H":
            hours += int(num)
    return t, max(1, hours)


def fetch_nws(POINTS: dict[str, dict[str, object]]) -> tuple[dict[str, object], dict[str, object]]:
    out, meta = {}, {}
    for k, p in POINTS.items():
        grid = p["nws"]   # chosen once and kept in the config (ADR-0021), never looked up here
        g = json.loads(get(f"https://api.weather.gov/gridpoints/{grid}"))["properties"]
        elev = g["elevation"]["value"]
        hourly = {}
        def spread(name, key, mode):
            for it in g.get(name, {}).get("values", []):
                if it["value"] is None:
                    continue
                t, h = parse_valid(it["validTime"])
                for i in range(h):
                    hh = (t + dt.timedelta(hours=i)).astimezone(UTC).replace(minute=0, second=0, microsecond=0)
                    hourly.setdefault(hh, {})[key] = it["value"] / h if mode == "sum" else it["value"]
        spread("temperature", "t", "state")
        spread("quantitativePrecipitation", "qpf", "sum")
        spread("snowfallAmount", "snow", "sum")
        spread("snowLevel", "sl", "state")
        spread("windSpeed", "ws", "state")          # km/h, 20 ft above ground
        spread("windDirection", "wd", "state")
        series, acc, sacc = [], 0.0, 0.0
        for hh in sorted(hourly):
            h = hourly[hh]
            acc += h.get("qpf", 0.0); sacc += h.get("snow", 0.0)
            if "t" not in h:
                continue
            w10 = None
            if h.get("ws") is not None and h.get("wd") is not None:
                ms = h["ws"] / 3.6; rad = math.radians(h["wd"])
                w10 = (-ms * math.sin(rad), -ms * math.cos(rad))
            series.append({"valid": hh, "t_grid": h["t"], "acc": acc, "snow_acc": sacc,
                           "sl": h.get("sl"), "w10": w10})
        out[k] = series
        meta[k] = {"grid": grid, "elev_ft": round(elev / FT), "updated": g.get("updateTime")}
    return out, meta


# ------------------------------------------------------------------ point series
def model_point_series(raw, elev_m, kind):
    """Turn a model's raw steps at one place into rows of weather at one elevation."""
    rows, prev = [], None
    surface = elev_m / FT < SURFACE_WIND_BELOW_FT
    for s in raw:
        if kind == "nws":
            t = s["t_grid"] - (elev_m - s["grid_elev_m"]) * LAPSE
            w = s.get("w10") if surface else None      # NWS winds are near-ground: only right at the base
            row = {"valid": s["valid"], "t": t, "u": w[0] if w else None, "v": w[1] if w else None,
                   "frz": s["sl"] + 300 if s.get("sl") is not None else None,  # snow level sits ~1000 ft below freezing level
                   "ratio": kuchera_ratio([], elev_m, t), "acc": s["acc"], "nws_snow_acc": s["snow_acc"]}
        else:
            pa = profile_at(s["prof"], elev_m)
            if pa is None:
                continue
            t, u, v = pa
            if surface and s.get("w10"):
                u, v = s["w10"]
            row = {"valid": s["valid"], "t": t, "u": u, "v": v, "frz": freezing_level(s["prof"]),
                   "ratio": kuchera_ratio(s["prof"], elev_m, t), "acc": s["acc"]}
        if prev is not None:
            p_inc = max(0.0, row["acc"] - prev["acc"])
            row["p_inc"] = p_inc
            tm = (row["t"] + prev["t"]) / 2
            row["s_inc"] = p_inc * snow_fraction(tm) * row["ratio"]          # mm of snow
            if kind == "nws" and "nws_snow_acc" in row:
                row["nws_s_inc"] = max(0.0, row["nws_snow_acc"] - prev["nws_snow_acc"])
        else:
            row["p_inc"] = row["s_inc"] = 0.0
        rows.append(row); prev = row
    return rows


def summarize(rows, start, end, use_nws_snow=False, now=None):
    """One model's numbers for one period [start, end); a period already under way counts from now."""
    if now is not None and start < now:
        start = now.replace(minute=0, second=0, microsecond=0)
    span = end - start
    if not rows or rows[0]["valid"] > start + span * 0.25 or rows[-1]["valid"] < end - span * 0.25:
        return None                       # model covers too little of the period
    inside = [r for r in rows if start <= r["valid"] < end]
    accum = [r for r in rows if start < r["valid"] <= end]
    if not inside:
        return None
    temps = [r["t"] for r in inside]
    winds = [(r["u"], r["v"]) for r in inside if r["u"] is not None]
    frz = [r["frz"] for r in inside if r["frz"] is not None]
    precip = sum(r["p_inc"] for r in accum)
    snow = sum(r.get("nws_s_inc", 0.0) for r in accum) if use_nws_snow else sum(r["s_inc"] for r in accum)
    snow_water = sum(r["p_inc"] * snow_fraction((r["t"])) for r in accum)
    out = {"tmax_f": round(max(temps) * 9 / 5 + 32), "tmin_f": round(min(temps) * 9 / 5 + 32),
           "snow_share": round(snow_water / precip, 2) if precip > 0 else 0.0,
           "precip_in": round(precip / 25.4, 2), "snow_in": round(snow / 25.4, 1),
           "frz_ft": round(st.mean(frz) / FT, -2) if frz else None}
    if winds:
        spd = st.mean(math.hypot(u, v) for u, v in winds) * 2.23694
        um, vm = st.mean(u for u, _ in winds), st.mean(v for _, v in winds)
        out["wind_mph"] = round(spd)
        out["wind_dir"] = compass(math.degrees(math.atan2(-um, -vm)))
        out["gust_mph"] = round(max(math.hypot(u, v) for u, v in winds) * 2.23694)
    return out


def compass(deg):
    pts = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    return pts[int((deg % 360) / 22.5 + 0.5) % 16]


def combine(per_model, key):
    vals = [m[key] for m in per_model.values() if m and m.get(key) is not None]
    if not vals:
        return None
    return {"mid": round(st.median(vals), 1), "lo": min(vals), "hi": max(vals), "n": len(vals)}


def agreement(c):
    """How much the models agree, from the spread of the key numbers."""
    if not c.get("tmax") or c["tmax"]["n"] < 2:
        return "single"
    score = 0
    if c.get("tmax") and c["tmax"]["hi"] - c["tmax"]["lo"] >= 8: score += 1
    if c.get("wind") and c["wind"]["hi"] - c["wind"]["lo"] >= 15: score += 1
    s = c.get("snow")
    if s and s["hi"] - s["lo"] >= max(2.0, 0.6 * s["hi"]): score += 1
    p = c.get("precip")
    if p and p["hi"] - p["lo"] >= max(0.25, 0.6 * p["hi"]): score += 1
    return "high" if score == 0 else "medium" if score == 1 else "low"


def sun_times(day, lat, lon):
    """Sunrise and sunset (UTC) for a local date; standard -0.833 deg altitude (NOAA / suncalc method)."""
    rad, j1970, j2000, j0 = math.pi / 180, 2440588, 2451545, 0.0009
    noon = dt.datetime.combine(day, dt.time(12), PT).astimezone(UTC)
    d = noon.timestamp() / 86400 - 0.5 + j1970 - j2000
    lw, phi = -lon * rad, lat * rad
    n = round(d - j0 - lw / (2 * math.pi)); ds = j0 + lw / (2 * math.pi) + n
    M = rad * (357.5291 + 0.98560028 * ds)
    C = rad * (1.9148 * math.sin(M) + 0.02 * math.sin(2 * M) + 0.0003 * math.sin(3 * M))
    L = M + C + rad * 102.9372 + math.pi
    dec = math.asin(math.sin(rad * 23.4397) * math.sin(L))
    transit = lambda a: j2000 + a + 0.0053 * math.sin(M) - 0.0069 * math.sin(2 * L)
    w = math.acos((math.sin(-0.833 * rad) - math.sin(phi) * math.sin(dec)) / (math.cos(phi) * math.cos(dec)))
    jnoon, jset = transit(ds), transit(j0 + (w + lw) / (2 * math.pi) + n)
    jrise = jnoon - (jset - jnoon)
    to_dt = lambda j: dt.datetime.fromtimestamp((j + 0.5 - j1970) * 86400, UTC)
    return to_dt(jrise), to_dt(jset)


def periods_summit(now_pt, summit: Summit, n_days=6):
    """Day = sunrise to sunset, Night = sunset to the next sunrise (unequal lengths, as in reality)."""
    out = []
    day0 = now_pt.date()
    now = now_pt.astimezone(UTC)
    for i in range(n_days + 1):
        d = day0 + dt.timedelta(days=i)
        rise, sset = sun_times(d, summit.lat, summit.lon)
        next_rise, _ = sun_times(d + dt.timedelta(days=1), summit.lat, summit.lon)
        for name, s, e in (("Day", rise, sset), ("Night", sset, next_rise)):
            if e <= now:
                continue
            out.append((d, name, s, e))
    return out


def precip_type(models):
    """snow / mix / rain / none for a period, from the middle model's share of precip falling as snow."""
    shares, wets = [], []
    for v in models.values():
        if v["precip_in"] >= 0.01:
            wets.append(v["precip_in"])
            # snow_in / precip_in is ratio * snow share; divide out each model's ratio estimate
            shares.append(min(1.0, v.get("snow_share", 0.0)))
    if not wets or st.median([v["precip_in"] for v in models.values()]) < 0.01:
        return "none"
    m = st.median(shares)
    return "snow" if m >= 0.75 else "rain" if m <= 0.25 else "mix"


def build_timeseries(series, now, labels):
    """3-hourly values per model plus the middle and range across models."""
    start = now.replace(minute=0, second=0, microsecond=0)
    start -= dt.timedelta(hours=start.hour % 3)
    by_model = {m: {r["valid"]: r for r in rows} for m, rows in series.items()}
    times, t = [], start
    while True:
        have = [m for m in by_model if t in by_model[m]]
        if len(have) < 2 and t > start + dt.timedelta(hours=24):
            break
        times.append(t)
        t += dt.timedelta(hours=3)
        if t > start + dt.timedelta(days=7):
            break
    out = {"times": [x.isoformat() for x in times], "models": {}, "t": {"mid": [], "lo": [], "hi": []},
           "wind": {"mid": [], "lo": [], "hi": []}, "frz": {"mid": [], "lo": [], "hi": []}, "dir": []}
    def fill_gaps(vals):
        """Linear fill for a single missing 3 h step between two values (AIFS is 6-hourly)."""
        out = list(vals)
        for i in range(1, len(out) - 1):
            if out[i] is None and out[i - 1] is not None and out[i + 1] is not None:
                out[i] = round((out[i - 1] + out[i + 1]) / 2, 1)
        return out
    for m, rows in by_model.items():
        tm = fill_gaps([round(rows[x]["t"] * 9 / 5 + 32, 1) if x in rows else None for x in times])
        wd = fill_gaps([round(math.hypot(rows[x]["u"], rows[x]["v"]) * 2.23694) if x in rows and rows[x]["u"] is not None else None for x in times])
        wd = [round(v) if v is not None else None for v in wd]
        fz = fill_gaps([round(rows[x]["frz"] / FT, -1) if x in rows and rows[x]["frz"] is not None else None for x in times])
        if any(v is not None for v in tm):
            out["models"][m] = {"t": tm, "wind": wd, "frz": fz}
    for i, x in enumerate(times):
        ts = [v["t"][i] for v in out["models"].values() if v["t"][i] is not None]
        ws = [v["wind"][i] for v in out["models"].values() if v["wind"][i] is not None]
        fs = [v["frz"][i] for v in out["models"].values() if v["frz"][i] is not None]
        for key, vals in (("t", ts), ("wind", ws), ("frz", fs)):
            out[key]["mid"].append(round(st.median(vals), 1) if vals else None)
            out[key]["lo"].append(min(vals) if vals else None)
            out[key]["hi"].append(max(vals) if vals else None)
        uv = [(by_model[m][x]["u"], by_model[m][x]["v"]) for m in by_model
              if x in by_model[m] and by_model[m][x]["u"] is not None]
        if uv:
            um, vm = st.median(u for u, _ in uv), st.median(v for _, v in uv)
            out["dir"].append(round(math.degrees(math.atan2(-um, -vm)) % 360))
        else:
            out["dir"].append(None)
    return out


def periods_daily(now_pt, n_days=7):
    out = []
    for i in range(n_days):
        d = now_pt.date() + dt.timedelta(days=i)
        s = dt.datetime.combine(d, dt.time(0), PT); e = s + dt.timedelta(days=1)
        out.append((d, "day", s.astimezone(UTC), e.astimezone(UTC)))
    return out


# ------------------------------------------------------------------ forecaster text + SNOTEL log
def fetch_afd(office):
    lst = json.loads(get(f"https://api.weather.gov/products/types/AFD/locations/{office}"))["@graph"]
    prod = json.loads(get(f"https://api.weather.gov/products/{lst[0]['id']}"))
    text = prod["productText"]
    disc = text.split(".DISCUSSION...", 1)[-1].split("&&", 1)[0]
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", disc) if p.strip()]
    keep = [p for p in paras if re.search(r"Cascade|snow level|mountain|pass level|freezing level", p, re.I)]
    syn = text.split(".SYNOPSIS...", 1)[-1].split("&&", 1)[0]
    return {"issued": prod["issuanceTime"], "synopsis": " ".join(syn.split()),
            "cascades": keep[:3],
            "url": f"https://forecast.weather.gov/product.php?site={office}&issuedby={office}&product=AFD"}


def fetch_access(url, clock):
    """Is the base open (Climbers Bivouac)? Fetch the Forest Service page; bivouac.py reads it."""
    page = get(url, timeout=30).decode("utf-8", "ignore")
    now = clock()
    return access_json(read_bivouac(page, now.astimezone(PT).date()), url, now)


def ask_nrcs(url: str) -> bytes:
    """One try of get(), its failure as the SourceError with_retries waits on."""
    try:
        return get(url, timeout=FETCH_TIMEOUT_S, tries=1)
    except (OSError, HTTPException) as e:
        raise SourceError(f"Fetching {url}: {e}") from e


def nrcs_fetch(marker: Path | None, fetch: Fetch = ask_nrcs) -> Fetch:
    return ask_unless_down(with_retries(fetch, time.sleep), marker)


def fetch_snotel(fetch, stations, today, days=3):
    SNOTEL = {st_.triplet: st_.name for st_ in stations}
    end = today; begin = end - dt.timedelta(days=days)
    url = ("https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data?stationTriplets=" + ",".join(SNOTEL)
           + f"&elements=PREC,SNWD,WTEQ,TMAX,TMIN&duration=DAILY&beginDate={begin}&endDate={end}")
    out = {}
    for stn in json.loads(fetch(url)):
        name = SNOTEL.get(stn["stationTriplet"], stn["stationTriplet"])
        for el in stn.get("data", []):
            code = el["stationElement"]["elementCode"]
            for v in el.get("values", []):
                out.setdefault(v["date"], {}).setdefault(name, {})[code] = v.get("value")
    return out


def update_log(path, fc, obs, park_keys):
    try:
        log = json.loads(Path(path).read_text())
    except Exception:
        log = {"about": "Daily model forecasts next to SNOTEL observations, for calibrating model snow.",
               "forecasts": {}, "obs": {}}
    issued = fc["generated_utc"][:10]
    log["forecasts"][issued] = {pk: [{"date": d["date"], "models": {m: {"precip_in": v["precip_in"], "snow_in": v["snow_in"]}
                                                                    for m, v in d["models"].items() if v}}
                                     for d in fc["parks"][pk]["days"][:3]] for pk in park_keys}
    log["forecasts"][issued]["summit"] = [{"date": p["date"], "period": p["period"],
                                           "models": {m: {"precip_in": v["precip_in"], "snow_in": v["snow_in"]}
                                                      for m, v in p["models"].items() if v}}
                                          for p in fc["mountain"]["levels"][0]["periods"][:6]]
    for d, v in obs.items():
        log["obs"][d] = v
    Path(path).write_text(json.dumps(log, separators=(",", ":")))


# ------------------------------------------------------------------ rows for the source log
def source_rows(mountain: Mountain, raw: object, generated_utc: str) -> dict[str, object]:
    """Each source's own steps at every station and sno-park, as the forecast counted them (plan 13).

    The shape is in source_log_settings.py. Precipitation and snow are the
    amounts since the row before; the NWS's snow is its own snowfall, as the
    days at these places use it.
    """
    spots = {s_.key: (s_.key, s_.elev_ft) for s_ in mountain.stations}
    spots.update({pk.key: (pk.point, pk.elev_ft) for pk in mountain.parks})
    places = {}
    for key, (point, elev_ft) in spots.items():
        sources = {}
        for m in raw:
            rows = model_point_series(raw[m][point], elev_ft * FT, m) if point in raw[m] else []
            if not rows:
                continue
            start = rows[0]["valid"]
            snow = [r.get("nws_s_inc", 0.0) if m == Source.NWS else r["s_inc"] for r in rows]
            sources[m] = {
                RowsField.START_UTC: start.isoformat(),
                RowsField.HOURS: [round((r["valid"] - start).total_seconds() / 3600) for r in rows],
                RowsField.T_C: [round(r["t"], 2) for r in rows],
                RowsField.PRECIP_MM: [round(r["p_inc"], 2) for r in rows],
                RowsField.SNOW_MM: [round(v, 1) for v in snow],
                RowsField.FRZ_M: [None if r["frz"] is None else round(r["frz"]) for r in rows],
                RowsField.RATIO: [round(r["ratio"], 1) for r in rows],
            }
        places[key] = {RowsField.ELEV_FT: elev_ft, RowsField.SOURCES: sources}
    return {RowsField.GENERATED_UTC: generated_utc, RowsField.PLACES: places}


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="forecast.json")
    ap.add_argument("--log", default="forecast_log.json")
    ap.add_argument("--notes", help="forecasters.json: short human-read summaries (NWAC etc.)")
    ap.add_argument("--cache", help="save downloaded model data here (pickle) for reuse with --from-cache")
    ap.add_argument("--from-cache", action="store_true", help="skip downloading; reuse --cache")
    ap.add_argument("--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/")
    ap.add_argument("--rows", help="rows.json: each source's own steps at every station and sno-park (plan 13)")
    ap.add_argument("--nrcs-down", type=Path, help="where a step of this refresh marks NRCS down (nrcs_outage.py)")
    a = ap.parse_args()
    mountain = read_mountain(config_path(a.mountain))
    points = model_points(mountain)
    clock = lambda: dt.datetime.now(UTC)
    if a.from_cache:
        import pickle
        runs, raw, nws_meta, errors = pickle.loads(Path(a.cache).read_bytes())
        return finish(a, mountain, runs, raw, nws_meta, errors, clock)

    runs, raw, errors = {}, {}, {}
    jobs = {
        "gfs":  lambda: (latest_gfs(clock()), None),
        "ifs":  lambda: (latest_ecmwf("ifs/0p25/oper", 144, clock()), None),
        "aifs": lambda: (latest_ecmwf("aifs-single/0p25/oper", 144, clock()), None),
        "hrrr": lambda: (latest_hrrr(clock()), None),
    }
    for name, job in jobs.items():
        try:
            runs[name] = job()[0]
        except Exception as e:
            errors[name] = str(e)
    fetchers = {
        "gfs":  lambda: fetch_gfs(runs["gfs"], points, mountain.nomads.gfs_box),
        "ifs":  lambda: fetch_ecmwf("ifs/0p25/oper", runs["ifs"], ECMWF_HOURS, points),
        "aifs": lambda: fetch_ecmwf("aifs-single/0p25/oper", runs["aifs"], AIFS_HOURS, points),
        "hrrr": lambda: fetch_hrrr(runs["hrrr"], points, mountain.nomads.hrrr_box),
    }
    import pickle, threading
    lock = threading.Lock()
    partial = {}
    if a.cache:
        try:
            partial = pickle.loads(Path(a.cache + ".partial").read_bytes())   # models finished by an earlier, interrupted run
        except Exception:
            partial = {}
    def run_one(n):
        key = (n, runs[n].isoformat())
        if key in partial:
            return partial[key]
        res = fetchers[n]()
        if a.cache:
            with lock:
                partial[key] = res
                Path(a.cache + ".partial").write_bytes(pickle.dumps(partial))
        return res
    with cf.ThreadPoolExecutor(4) as ex:
        futs = {n: ex.submit(run_one, n) for n in fetchers if n in runs}
        for n, f in futs.items():
            try:
                raw[n] = f.result()
            except Exception as e:
                errors[n] = str(e)
    try:
        nws_raw, nws_meta = fetch_nws(points)
        for k, rows in nws_raw.items():
            for r in rows:
                r["grid_elev_m"] = nws_meta[k]["elev_ft"] * FT
        raw["nws"] = nws_raw
    except Exception as e:
        errors["nws"] = str(e); nws_meta = {}
    if a.cache:
        import pickle
        Path(a.cache).write_bytes(pickle.dumps((runs, raw, nws_meta, errors)))
    finish(a, mountain, runs, raw, nws_meta, errors, clock)


def finish(a: object, mountain: Mountain, runs: object, raw: object, nws_meta: object, errors: object,
           clock: Callable[[], dt.datetime]) -> None:
    """a: the paths (out, log, notes); clock: the time now, aware, read where the old code read it."""
    now = clock().astimezone(UTC)
    now_pt = now.astimezone(PT)
    summit_point = mountain.levels[0].point
    labels = {"gfs": "GFS (US)", "ifs": "ECMWF (Europe)", "aifs": "ECMWF AI", "hrrr": "HRRR (US, 3 km)", "nws": "NWS forecast"}

    def build(point, elev_ft, plist, nws_snow):
        series = {m: model_point_series(raw[m][point], elev_ft * FT, m) for m in raw if point in raw[m]}
        out = []
        for d, name, s, e in plist:
            models = {m: summarize(rows, s, e, use_nws_snow=(m == "nws" and nws_snow), now=now) for m, rows in series.items()}
            models = {m: v for m, v in models.items() if v}
            c = {"tmax": combine(models, "tmax_f"), "tmin": combine(models, "tmin_f"),
                 "wind": combine(models, "wind_mph"), "gust": combine(models, "gust_mph"),
                 "precip": combine(models, "precip_in"), "snow": combine(models, "snow_in"),
                 "frz": combine(models, "frz_ft")}
            dirs = [v["wind_dir"] for v in models.values() if v.get("wind_dir")]
            # the most common direction; a tie goes to the first model in model order
            c["wind_dir"] = max(dirs, key=dirs.count) if dirs else None
            out.append({"date": d.isoformat(), "period": name,
                        "start": s.replace(microsecond=0).isoformat(), "end": e.replace(microsecond=0).isoformat(), **c,
                        "agree": agreement(c), "models": models})
        return out

    def mountain_level(L):
        point = L["point"]
        series = {m: model_point_series(raw[m][point], L["elev_ft"] * FT, m) for m in raw if point in raw[m]}
        periods = build(point, L["elev_ft"], periods_summit(now_pt, mountain.summit), False)
        for p in periods:
            p["type"] = precip_type(p["models"])
        ts = build_timeseries(series, now, labels)
        last = ts["times"][-1] if ts["times"] else None
        periods = [p for p in periods if last and p["models"] and len(p["models"]) >= 2]
        return {**{k: v for k, v in L.items() if k != "point"}, "series": ts, "periods": periods}

    fc = {"generated_utc": now.replace(microsecond=0).isoformat(),
          "runs": {m: t.isoformat() for m, t in runs.items()} | ({"nws": nws_meta.get(summit_point, {}).get("updated")} if nws_meta else {}),
          "labels": labels, "errors": errors, "nws": nws_meta,
          "mountain": {"levels": [mountain_level(L) for L in mountain_levels(mountain)]},
          "stations": {s_.key: {"elev_ft": s_.elev_ft, "days": build(s_.key, s_.elev_ft, periods_daily(now_pt), True)}
                       for s_ in mountain.stations if any(s_.key in raw[m] for m in raw)},
          "parks": {pk.key: {"elev_ft": pk.elev_ft,
                             "days": build(pk.point, pk.elev_ft, periods_daily(now_pt), True)}
                    for pk in mountain.parks}}
    # access is always written, since the page requires it. access.<key> is
    # absent when the mountain has no access page, or when its page could not
    # be fetched this run (the error is in errors.<key>_access).
    fc["access"] = {}
    if mountain.access is not None:
        try:
            fc["access"][mountain.access.key] = fetch_access(mountain.access.url, clock)
        except Exception as e:
            errors[f"{mountain.access.key}_access"] = str(e)
    try:
        fc["afd"] = fetch_afd(mountain.nws_office)
    except Exception as e:
        errors["afd"] = str(e)
    if a.notes:
        try:
            fc["forecasters"] = json.loads(Path(a.notes).read_text())
        except Exception as e:
            errors["notes"] = str(e)
    Path(a.out).write_text(json.dumps(fc, separators=(",", ":")))
    if getattr(a, "rows", None):
        Path(a.rows).write_text(json.dumps(source_rows(mountain, raw, fc["generated_utc"]), separators=(",", ":")))
    try:
        update_log(a.log, fc, fetch_snotel(nrcs_fetch(getattr(a, "nrcs_down", None)), mountain.stations, clock().astimezone(UTC).date()),
                   [pk.key for pk in mountain.parks])
    except Exception as e:
        print("log not updated:", e)
    print("runs:", {m: t.strftime("%d %HZ") for m, t in runs.items()}, "errors:", errors)


if __name__ == "__main__":
    main()
