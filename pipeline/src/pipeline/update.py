"""Refresh data.json for the Sno-Park Snow Estimator.

Pulls SNOTEL snow depths for the current season from the NRCS AWDB web service
(falling back to NOAA NOHRSC's relay for the latest reading), the NWS gridpoint
forecast for each sno-park and each SNOTEL station, applies the calibrated
models, projects depth through the forecast, and writes data.json.

With --forecast forecast.json (from forecast.py, run first), each projection also
gets a low/high range using the lowest and highest model snow for each day.

Usage: msh-update [--mountain ID] [--out data.json] [--notes notes.json] [--forecast forecast.json]
                  [--reports reported_depths.json]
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
# It is excluded from Ruff, basedpyright and coverage (pyproject.toml) until a
# later step refactors it under the strict checks.
import argparse, json, datetime as dt, urllib.request, concurrent.futures as cf
from collections.abc import Callable
from pathlib import Path
from zoneinfo import ZoneInfo

from pipeline.mountain_read import config_path, read_mountain
from pipeline.park_depth import carry_forward, read_reports, season_reports
from pipeline.park_estimate import estimate_depth
from pipeline.report_settings import BasisField, BasisStationField, ParkDataField, Way
from pipeline.settings import DEFAULT_MOUNTAIN, USER_AGENT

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

def nohrsc_file(day, hh, nohrsc_keys):
    """nohrsc_keys: NOHRSC station id -> the station's key."""
    url = (f"https://www.nohrsc.noaa.gov/nsa/discussions_text/Northwest/snowdepth/"
           f"{day:%Y%m}/snowdepth_{day:%Y%m%d}{hh}_e.txt")
    try:
        txt = get(url)
    except Exception:
        return {}
    out = {}
    for line in txt.splitlines():
        p = line.split("|")
        if len(p) > 8 and p[0] in nohrsc_keys:
            try:
                out[nohrsc_keys[p[0]]] = (float(p[7]), p[6])
            except ValueError:
                pass
    return out

def daily_reading(day, nohrsc_keys):
    """Midnight-ish SNOTEL depth for a day: the 06Z file normally carries it."""
    got = {}
    for hh in ("06", "12", "00", "18"):
        for k, v in nohrsc_file(day, hh, nohrsc_keys).items():
            got.setdefault(k, v)
        if len(got) == len(nohrsc_keys):
            break
    return day.isoformat(), {k: v[0] for k, v in got.items()}

def season_start(today):
    return dt.date(today.year if today.month >= 10 else today.year - 1, 10, 1)


def awdb(duration, begin, end, stations):
    """{key: [(date-or-datetime string, value), ...]} snow depth from NRCS AWDB."""
    url = (f"{AWDB}?stationTriplets={','.join(s_.triplet for s_ in stations)}&elements=SNWD"
           f"&duration={duration}&beginDate={begin}&endDate={end}").replace(" ", "%20")
    trip = {s_.triplet: s_.key for s_ in stations}
    out = {}
    for stn in json.loads(get(url, timeout=90)):
        vals = stn["data"][0]["values"] if stn.get("data") else []
        out[trip[stn["stationTriplet"]]] = [(v["date"], float(v["value"])) for v in vals
                                            if v.get("value") is not None and 0 <= v["value"] < 400]
    return out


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
def main(clock: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.timezone.utc)) -> None:
    """clock: the time now, aware, read where the old code read it (tests freeze it)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data.json")
    ap.add_argument("--notes")
    ap.add_argument("--days", type=int, default=60, help="history length for the NOHRSC fallback")
    ap.add_argument("--forecast", help="forecast.json from forecast.py, for projection ranges")
    ap.add_argument("--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/")
    ap.add_argument("--reports", help="the state's reported_depths.json (plan 09)")
    a = ap.parse_args()
    mountain = read_mountain(config_path(a.mountain))
    nohrsc_keys = {s_.nohrsc_id: s_.key for s_ in mountain.stations if s_.nohrsc_id is not None}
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
    hist, latest = {}, {}
    try:
        daily = awdb("DAILY", start, today, mountain.stations)
        for k, rows in daily.items():
            for d, v in rows:
                hist.setdefault(d, {})[k] = v
        hourly = awdb("HOURLY", f"{today - dt.timedelta(days=2)} 00:00", f"{today} 23:00", mountain.stations)
        for k, rows in hourly.items():
            if rows:
                t_local = dt.datetime.strptime(rows[-1][0], "%Y-%m-%d %H:%M")
                # AWDB hourly times are local standard time (UTC-8)
                latest[k] = (rows[-1][1], (t_local + dt.timedelta(hours=8)).strftime("%Y-%m-%d %H"))
    except Exception as e:
        print("AWDB failed, falling back to NOHRSC:", e)
    if not hist:
        days = [today - dt.timedelta(days=i) for i in range(a.days, -1, -1)]
        with cf.ThreadPoolExecutor(8) as ex:
            hist = dict(ex.map(lambda day: daily_reading(day, nohrsc_keys), days))
    if len(latest) < len(mountain.stations):
        for back in range(0, 3):
            day = (now - dt.timedelta(days=back)).date()
            for hh in ("18", "12", "06", "00"):
                for k, (v, t) in nohrsc_file(day, hh, nohrsc_keys).items():
                    if k not in latest:
                        latest[k] = (v, t)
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
        est, method, err = (found.depth_in, found.method, found.typical_error_in) if found else (None, None, None)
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
            for k in (found.stations if found else ()) if stations[k]["latest"]
        ]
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
    main()
