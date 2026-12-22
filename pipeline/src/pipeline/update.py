"""Refresh data.json for the Sno-Park Snow Estimator.

Pulls SNOTEL snow depths for the current season from the NRCS AWDB web service
(and from nowhere else), the NWS gridpoint forecast for each sno-park and each
SNOTEL station, applies the calibrated models, projects depth through the
forecast, and writes data.json.

When NRCS cannot be read after its retries, or sends too little for a sno-park's
formulas, it writes no data.json and exits 1: the refresh holds the estimate
part, and the page keeps the last good one, marked with its time (ADR-0033).

With --forecast forecast.json (from forecast.py, run first), each projection also
gets a low/high range using the lowest and highest model snow for each day.

Usage: msh-update [--mountain ID] [--out data.json] [--notes notes.json] [--forecast forecast.json]
                  [--reports reported_depths.json] [--nrcs-down nrcs-down.txt]
--reports (plan 09) is the state's log of reported sno-park depths: a recent one,
carried forward by the formula's change since, becomes the estimate when it is
usable (park_depth.carry_forward), and each sno-park gains `basis` (how its
number was worked out) and `reported_depths` (this season's, for the chart).
notes.json (optional) is merged in as data["notes"]; it holds short
human-read summaries of non-schematized reports (Mount St. Helens Institute,
WA State Parks grooming logs).
"""
# MOVED UNCHANGED from reference/artifact-2026-12-02/tools/update.py.txt.
# The sno-park estimate math is the artifact's; it changes only through a plan
# (CLAUDE.md). The only edits, allowed by plan 01 and docs/Data-sources.md:
#   1. The User-Agent is the site's (settings.USER_AGENT).
#   2. The usage line above and the shebang, since it now runs as msh-update.
#   3. Every file is closed after reading or writing (pathlib); the bytes
#      written are the same.
#   4. Plan 08: the stations, the sno-parks and their fitted formulas come from
#      the mountain's config (mountains/<id>.json), applied by
#      park_estimate.estimate_depth, every station's NWS grid cell is the
#      config's instead of looked up each run (ADR-0021), and the clock is passed in, so
#      tests/test_golden.py can pin data.json byte for byte. No number changed.
#   5. Plan 09 (ADR-0023): --reports. The number shown, its verdict and the
#      projection's start follow park_depth.carry_forward, which keeps the
#      formula estimate exactly as before when no reported depth is usable;
#      each sno-park gains `basis` and `reported_depths`, written last so every
#      other byte is unchanged (tests/test_golden.py).
#   6. ADR-0033: the readings come from NRCS alone, asked again when it fails.
#      The NOHRSC fallback is gone, and an outage makes no data.json. No number
#      changed when NRCS answers.
#   7. Plan 16 (ADR-0035): the hourly readings go through depth_check.py, so a
#      station's latest depth is its newest one the snow could have reached.
#   8. ADR-0036: --nrcs-down. NRCS is not asked once an earlier step of the
#      refresh found it down. No number changed when NRCS answers.
# It is excluded from Ruff, basedpyright and coverage (pyproject.toml) until a
# later step refactors it under the strict checks.
import argparse, json, logging, sys, time, datetime as dt, urllib.request
from collections.abc import Callable
from http.client import HTTPException
from pathlib import Path
from zoneinfo import ZoneInfo

from pipeline.depth_check import CHECK_ELEMENTS, check_depths, depth_readings
from pipeline.depth_check_settings import CHECK_DAYS, LATEST_DAYS
from pipeline.json_shape import ShapeError
from pipeline.mountain_read import config_path, read_mountain
from pipeline.nrcs_outage import ask_unless_down
from pipeline.park_depth import carry_forward, read_reports, season_reports
from pipeline.park_estimate import estimate_depth
from pipeline.report_settings import BasisField, BasisStationField, ParkDataField, Way
from pipeline.settings import DEFAULT_MOUNTAIN, FETCH_TIMEOUT_S, USER_AGENT
from pipeline.station_readings import Hours, fetch_station_readings, with_retries
from pipeline.station_settings import AWDB_STANDARD_TIME
from pipeline.web import SourceError

PT = ZoneInfo("America/Los_Angeles")
UA = {"User-Agent": USER_AGENT}

AWDB = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"

def verdict(d):
    if d is None: return "unknown"
    if d >= 24: return "good"
    if d >= 12: return "fair"
    if d >= 4: return "thin"
    return "bare"

# ---------------------------------------------------------------- fetching
def get(url, timeout=40):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")

class EstimateHeldError(Exception):
    """NRCS did not give the readings an estimate needs; no data.json is written."""

def fetch_nrcs(url):
    """get() as station_readings.with_retries wants it: bytes, or a SourceError."""
    try:
        return get(url, timeout=FETCH_TIMEOUT_S).encode()
    except (OSError, HTTPException) as e:
        raise SourceError(f"Fetching {url}: {e}") from e

def season_start(today):
    return dt.date(today.year if today.month >= 10 else today.year - 1, 10, 1)


def awdb(fetch, duration, begin, end, stations):
    """{key: [(date-or-datetime string, value), ...]} snow depth from NRCS AWDB."""
    url = (f"{AWDB}?stationTriplets={','.join(s_.triplet for s_ in stations)}&elements=SNWD"
           f"&duration={duration}&beginDate={begin}&endDate={end}").replace(" ", "%20")
    trip = {s_.triplet: s_.key for s_ in stations}
    out = {}
    for stn in json.loads(fetch(url)):
        vals = stn["data"][0]["values"] if stn.get("data") else []
        out[trip[stn["stationTriplet"]]] = [(v["date"], float(v["value"])) for v in vals
                                            if v.get("value") is not None and 0 <= v["value"] < 400]
    return out


def midnight(day):
    """The day's first hour as the stations keep it: Pacific Standard Time all year."""
    return dt.datetime.combine(day, dt.time(0), AWDB_STANDARD_TIME)

def latest_depths(fetch, stations, today):
    """Two of {key: (depth, "YYYY-MM-DD HH" in UTC)}: each station's newest depth that
    could be right, and the newest it sent where that one could not be."""
    window = Hours(midnight(today - dt.timedelta(days=CHECK_DAYS)), midnight(today) + dt.timedelta(hours=23))
    since = midnight(today - dt.timedelta(days=LATEST_DAYS))
    hourly = fetch_station_readings(fetch, stations, CHECK_ELEMENTS, window)
    stamped = lambda r: (float(r.depth_in), f"{r.time:%Y-%m-%d %H}")
    out, left_out = {}, {}
    for s_ in stations:
        checked = check_depths(depth_readings(hourly.times, hourly.values[s_.key]))
        for r in checked.refused:
            if r.reading.time >= since:
                print(f"Left out the depth at {s_.name}, {r.reading.depth_in:.0f} in at {r.reading.time:%Y-%m-%d %H}:00Z: "
                      f"{r.last_good.depth_in:.0f} in at {r.last_good.time:%Y-%m-%d %H}:00Z, and {r.water_gained_in:.1f} in of water gained")
        recent = [r for r in checked.kept if r.time >= since]
        if recent:
            out[s_.key] = stamped(recent[-1])
        newest_refused = max((r.reading for r in checked.refused if r.reading.time >= since), key=lambda r: r.time, default=None)
        if newest_refused and not (recent and recent[-1].time > newest_refused.time):
            left_out[s_.key] = stamped(newest_refused)
    return out, left_out


def project_range(start, fdays, model_days):
    """Projection band: same melt/settle rules, with each day's lowest and highest model snow."""
    by = {d["date"]: d for d in (model_days or []) if d.get("snow")}
    if not by:
        return []
    lo_days, hi_days = [], []
    for f in fdays:
        m = by.get(f["date"])
        lo = dict(f); hi = dict(f)
        if m:
            lo["snow_in"] = m["snow"]["lo"]; hi["snow_in"] = m["snow"]["hi"]
        lo_days.append(lo); hi_days.append(hi)
    lo_p, hi_p = project(start, lo_days), project(start, hi_days)
    return [[a[0], a[1], b[1]] for a, b in zip(lo_p, hi_p)]


def nws(park):
    base = f"https://api.weather.gov/gridpoints/{park['grid']}"
    grid = json.loads(get(base))["properties"]
    try:
        text = json.loads(get(base + "/forecast"))["properties"]["periods"]
    except Exception:
        text = []
    return grid, text

def parse_valid(v):
    start, dur = v.split("/")
    t = dt.datetime.fromisoformat(start)
    # ISO-8601 duration like PT6H, P1D, P1DT6H
    hours = 0
    d = dur[1:]
    if "T" in d:
        dpart, tpart = d.split("T")
    else:
        dpart, tpart = d, ""
    if dpart.endswith("D"): hours += 24 * int(dpart[:-1])
    num = ""
    for ch in tpart:
        if ch.isdigit(): num += ch
        else:
            if ch == "H": hours += int(num)
            num = ""
    return t, max(1, hours)

def daily_forecast(grid, clock):
    days = {}
    def bucket(t):
        return t.astimezone(PT).date().isoformat()
    def spread(series, fn):
        for item in grid.get(series, {}).get("values", []):
            t, h = parse_valid(item["validTime"])
            if item["value"] is None: continue
            fn(t, h, item["value"])
    def add(key, mode):
        def f(t, h, val):
            for i in range(h):
                ti = t + dt.timedelta(hours=i)
                d = days.setdefault(bucket(ti), {})
                if mode == "sum":
                    d[key] = d.get(key, 0) + val / h
                elif mode == "min":
                    d[key] = min(d.get(key, val), val)
                elif mode == "max":
                    d[key] = max(d.get(key, val), val)
                elif mode == "mean":
                    d.setdefault(key + "_l", []).append(val)
        return f
    spread("snowfallAmount", add("snow_mm", "sum"))
    spread("quantitativePrecipitation", add("qpf_mm", "sum"))
    spread("temperature", add("tmax_c", "max"))
    spread("temperature", add("tmin_c", "min"))
    spread("temperature", add("tmean_c", "mean"))
    spread("snowLevel", add("sl_min_m", "min"))
    spread("snowLevel", add("sl_max_m", "max"))
    spread("probabilityOfPrecipitation", add("pop", "max"))
    today = clock().astimezone(PT).date().isoformat()
    out = []
    for k in sorted(days):
        if k < today: continue
        d = days[k]
        if "tmean_c_l" not in d: continue
        tm = sum(d["tmean_c_l"]) / len(d["tmean_c_l"])
        out.append({
            "date": k,
            "snow_in": round(d.get("snow_mm", 0) / 25.4, 1),
            "precip_in": round(d.get("qpf_mm", 0) / 25.4, 2),
            "tmax_f": round(d["tmax_c"] * 9 / 5 + 32),
            "tmin_f": round(d["tmin_c"] * 9 / 5 + 32),
            "tmean_f": round(tm * 9 / 5 + 32, 1),
            "snowlevel_min_ft": round(d["sl_min_m"] * 3.28084, -2) if "sl_min_m" in d else None,
            "snowlevel_max_ft": round(d["sl_max_m"] * 3.28084, -2) if "sl_max_m" in d else None,
            "pop": d.get("pop"),
        })
    return out[:7]

def project(start, fdays):
    """Rough depth projection: new snow settles to ~60%; degree-day melt of
    0.25 in per deg F above 32 (daily mean); rain compacts/melts ~1 in per in."""
    d = start
    out = []
    for f in fdays:
        rain = max(0.0, f["precip_in"] - f["snow_in"] / 10.0)
        if f["snow_in"] >= 0.5 and f["tmean_f"] <= 34:
            rain = rain * 0.3
        d = max(0.0, d + 0.6 * f["snow_in"] - 0.25 * max(0.0, f["tmean_f"] - 32) - 1.0 * rain)
        out.append([f["date"], round(d, 1)])
    return out

# ---------------------------------------------------------------- main
def main(clock: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.timezone.utc)) -> int:
    """clock: the time now, aware, read where the old code read it (tests freeze it).

    Returns the exit code: 1, with no data.json, when NRCS's readings make no estimate."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data.json")
    ap.add_argument("--notes")
    ap.add_argument("--forecast", help="forecast.json from forecast.py, for projection ranges")
    ap.add_argument("--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/")
    ap.add_argument("--reports", help="the state's reported_depths.json (plan 09)")
    ap.add_argument("--nrcs-down", type=Path, help="where a step of this refresh marks NRCS down (nrcs_outage.py)")
    a = ap.parse_args()
    # An older copy is never left to be published as this run's.
    Path(a.out).unlink(missing_ok=True)
    try:
        write_data(a, clock)
    except (SourceError, ShapeError, EstimateHeldError) as e:
        print("Held the estimate:", e, file=sys.stderr)
        return 1
    return 0

def write_data(a: argparse.Namespace, clock: Callable[[], dt.datetime]) -> None:
    mountain = read_mountain(config_path(a.mountain))
    points = {p_.key: p_ for p_ in mountain.points}

    now = clock().astimezone(dt.timezone.utc)
    today = now.astimezone(PT).date()
    start = season_start(today)
    fc = {}
    if a.forecast:
        try:
            fc = json.loads(Path(a.forecast).read_text())
        except Exception as e:
            print("forecast.json not read:", e)
    # Plan 09: an unreadable reports log fails the run loudly; none given means no reports.
    reports_log = json.loads(Path(a.reports).read_text()) if a.reports else {"reports": []}

    # season history (daily, midnight readings) and the latest hourly reading, from NRCS AWDB
    hist = {}
    fetch = ask_unless_down(with_retries(fetch_nrcs, time.sleep), a.nrcs_down)
    daily = awdb(fetch, "DAILY", start, today, mountain.stations)
    for k, rows in daily.items():
        for d, v in rows:
            hist.setdefault(d, {})[k] = v
    latest, left_out = latest_depths(fetch, mountain.stations, today)
    # today's point = the latest hourly reading (daily values appear after midnight)
    for k, (v, _) in latest.items():
        hist.setdefault(today.isoformat(), {}).setdefault(k, v)
    hist = dict(sorted(hist.items()))

    stations = {}
    for s_ in mountain.stations:
        k, name, elev, trip, lat, lon = s_.key, s_.name, s_.elev_ft, s_.triplet, s_.lat, s_.lon
        series = [[d, v[k]] for d, v in hist.items() if k in v]
        lt = latest.get(k)
        cur_depth = lt[0] if lt else (series[-1][1] if series else None)
        st = {"name": name, "elev": elev, "triplet": trip, "lat": lat, "lon": lon,
              "latest": {"depth": lt[0], "time_utc": lt[1] + ":00Z"} if lt else None,
              "series": series}
        try:
            grid = s_.nws_grid   # chosen once and kept in the config (ADR-0021)
            g = json.loads(get(f"https://api.weather.gov/gridpoints/{grid}"))["properties"]
            fdays = daily_forecast(g, clock)
            st["forecast"] = {"grid": grid, "grid_elev_ft": round(g["elevation"]["value"] * 3.28084),
                              "updated": g.get("updateTime"), "days": fdays}
            st["projection"] = project(cur_depth, fdays) if cur_depth is not None and fdays else []
            st["projection_range"] = project_range(cur_depth, fdays, fc.get("stations", {}).get(k, {}).get("days")) if cur_depth is not None else []
        except Exception as e:
            st["forecast"] = None; st["projection"] = []; st["projection_range"] = []
            print("station forecast failed", k, e)
        stations[k] = st

    cur = {k: s["latest"]["depth"] for k, s in stations.items() if s["latest"]}

    parks = {}
    for park in mountain.parks:
        pk, point = park.key, points[park.point]
        p = {"name": park.name, "elev": park.elev_ft, "lat": point.lat, "lon": point.lon, "grid": point.nws_grid}
        found = estimate_depth(park.estimate, cur)
        if found is None:
            raise EstimateHeldError(f"NRCS sent no recent depth for the stations {park.name} is worked out from (it sent {sorted(cur)})")
        est, method, err = found.depth_in, found.method, found.typical_error_in
        series = []
        for d, vals in hist.items():
            e = estimate_depth(park.estimate, vals)
            if e is not None:
                series.append([d, round(e.depth_in, 1)])
        # Plan 09: a usable reported depth, carried forward, replaces the formula's number.
        park_reports = read_reports(reports_log, pk)
        chosen = carry_forward(dict(series), est, park_reports, today)
        basis = dict(chosen.basis)
        basis[BasisField.STATIONS] = [
            {BasisStationField.KEY: k, BasisStationField.NAME: stations[k]["name"],
             BasisStationField.DEPTH_IN: stations[k]["latest"]["depth"],
             BasisStationField.TIME_UTC: stations[k]["latest"]["time_utc"]}
            for k in found.stations if stations[k]["latest"]
        ]
        # Plan 16: a refused newest depth, of any station this sno-park's formulas name.
        named = {t.station for formulas in park.estimate.parts for f in formulas for t in f.terms}
        refused = [
            {BasisStationField.KEY: k, BasisStationField.NAME: stations[k]["name"],
             BasisStationField.DEPTH_IN: depth, BasisStationField.TIME_UTC: f"{hour}:00Z"}
            for k, (depth, hour) in left_out.items() if k in named
        ]
        if refused:
            basis[BasisField.LEFT_OUT] = refused
        if chosen.way != Way.FORMULA:
            est = chosen.depth_in
        try:
            grid, text = nws(p)
            fdays = daily_forecast(grid, clock)
            grid_elev = round(grid["elevation"]["value"] * 3.28084)
            periods = [{"name": t["name"], "short": t["shortForecast"],
                        "detail": t["detailedForecast"]} for t in text[:10]]
            fupdated = grid.get("updateTime")
        except Exception as e:
            fdays, periods, grid_elev, fupdated = [], [], None, None
        parks[pk] = {
            "name": p["name"], "elev": p["elev"], "lat": p["lat"], "lon": p["lon"],
            "now": None if est is None else round(est, 1),
            "err": err, "method": method, "verdict": verdict(est),
            "series": series,
            "forecast": {"grid": p["grid"], "grid_elev_ft": grid_elev,
                         "updated": fupdated, "days": fdays, "periods": periods},
            "projection": project(est, fdays) if est is not None and fdays else [],
            "projection_range": project_range(est, fdays, fc.get("parks", {}).get(pk, {}).get("days")) if est is not None and fdays else [],
            ParkDataField.BASIS: basis,
            ParkDataField.REPORTED_DEPTHS: season_reports(park_reports, start),
        }

    data = {"generated_utc": now.replace(microsecond=0).isoformat(),
            "stations": stations, "parks": parks}
    if a.notes:
        try:
            data["notes"] = json.loads(Path(a.notes).read_text())
        except Exception as e:
            data["notes_error"] = str(e)
    Path(a.out).write_text(json.dumps(data, separators=(",", ":")))
    for pk, p in parks.items():
        print(pk, p["now"], p["verdict"], p["method"], "forecast days:", len(p["forecast"]["days"]))

if __name__ == "__main__":
    sys.exit(main())
