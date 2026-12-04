"""Refresh data.json for the Sno-Park Snow Estimator.

Pulls SNOTEL snow depths for the current season from the NRCS AWDB web service
(falling back to NOAA NOHRSC's relay for the latest reading), the NWS gridpoint
forecast for each sno-park and each SNOTEL station, applies the calibrated
models, projects depth through the forecast, and writes data.json.

With --forecast forecast.json (from forecast.py, run first), each projection also
gets a low/high range using the lowest and highest model snow for each day.

Usage: msh-update [--out data.json] [--notes notes.json] [--forecast forecast.json]
notes.json (optional) is merged in as data["notes"]; it holds short
human-read summaries of non-schematized reports (Mount St. Helens Institute,
WA State Parks grooming logs).
"""
# MOVED UNCHANGED from reference/artifact-2026-12-02/tools/update.py.txt.
# The sno-park estimate math is the artifact's; it changes only through a plan
# (CLAUDE.md). The only edits, allowed by plan 01 and docs/Data-sources.md:
#   1. The User-Agent is the site's (settings.USER_AGENT).
#   2. The usage line above and the shebang, since it now runs as msh-update.
# It is excluded from Ruff, basedpyright and coverage (pyproject.toml) until a
# later step refactors it under golden-output tests.
import argparse, json, datetime as dt, urllib.request, concurrent.futures as cf
from zoneinfo import ZoneInfo

from pipeline.settings import USER_AGENT

PT = ZoneInfo("America/Los_Angeles")
UA = {"User-Agent": USER_AGENT}

# NOHRSC station id -> (key, name, elevation ft, NRCS station triplet)   (fallback source)
STATIONS = {
    "MRBW1": ("jl", "June Lake", 3440, "553:WA:SNTL"),
    "PPCW1": ("pc", "Pepper Creek", 2140, "1104:WA:SNTL"),
    "SWCW1": ("sw", "Swift Creek", 4440, "1012:WA:SNTL"),
    "SPMW1": ("sm", "Spencer Meadow", 3400, "776:WA:SNTL"),
    "SPLW1": ("sl", "Surprise Lakes", 4290, "804:WA:SNTL"),
}
KEYS = {v[0]: k for k, v in STATIONS.items()}

# All SNOTEL stations shown on the page (NRCS AWDB): key -> name, elevation, triplet, lat, lon
SNOTEL = {
    "jl": ("June Lake",      3440, "553:WA:SNTL",  46.14778, -122.15413),
    "pc": ("Pepper Creek",   2140, "1104:WA:SNTL", 46.10242, -121.95555),
    "sw": ("Swift Creek",    4440, "1012:WA:SNTL", 46.16380, -122.18402),
    "sm": ("Spencer Meadow", 3400, "776:WA:SNTL",  46.17950, -121.92661),
    "sl": ("Surprise Lakes", 4280, "804:WA:SNTL",  46.09497, -121.76345),
    "sc": ("Sheep Canyon",   3990, "748:WA:SNTL",  46.19325, -122.25393),
}
AWDB = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"

PARKS = {
    "marble": {"name": "Marble Mountain Sno-Park", "elev": 2700,
               "lat": 46.1298, "lon": -122.1712, "grid": "PQR/135,129"},
    "lonebutte": {"name": "Lone Butte Sno-Park", "elev": 3160,
                  "lat": 46.0443, "lon": -121.8590, "grid": "PQR/143,122"},
}

# ---------------------------------------------------------------- models
# Fit by least squares to Forest Service sno-park depths published in The
# Columbian's weekly Gifford Pinchot snow reports (2013-2017), paired with the
# SNOTEL depth on the same day. Leave-one-out mean abs error in comments.

def est_marble(s):
    jl, pc = s.get("jl"), s.get("pc")
    if jl is not None and pc is not None:          # n=20, LOO MAE 7.4 in
        return max(0.0, 0.144 * jl + 1.546 * pc), "June Lake + Pepper Creek", 8
    if jl is not None:                              # n=21, LOO MAE 12.8 in
        return max(0.0, 0.56 * jl - 6.1), "June Lake only", 13
    return None, None, None

def est_lonebutte(s):
    sm, sl, pc = s.get("sm"), s.get("sl"), s.get("pc")
    parts = []
    if sm is not None:                              # n=12, LOO MAE 7.1 in
        parts.append(0.782 * sm)
    if sl is not None and pc is not None:           # n=12, LOO MAE 7.0 in
        parts.append(0.353 * sl + 0.832 * pc)
    elif sl is not None:                            # n=12, LOO MAE 8.3 in
        parts.append(0.439 * sl)
    if not parts:
        return None, None, None
    method = "Spencer Meadow + Surprise Lakes + Pepper Creek" if len(parts) == 2 else (
        "Spencer Meadow only" if sm is not None else "Surprise Lakes")
    return max(0.0, sum(parts) / len(parts)), method, 7 if len(parts) == 2 else 9

MODELS = {"marble": est_marble, "lonebutte": est_lonebutte}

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

def nohrsc_file(day, hh):
    url = (f"https://www.nohrsc.noaa.gov/nsa/discussions_text/Northwest/snowdepth/"
           f"{day:%Y%m}/snowdepth_{day:%Y%m%d}{hh}_e.txt")
    try:
        txt = get(url)
    except Exception:
        return {}
    out = {}
    for line in txt.splitlines():
        p = line.split("|")
        if len(p) > 8 and p[0] in STATIONS:
            try:
                out[STATIONS[p[0]][0]] = (float(p[7]), p[6])
            except ValueError:
                pass
    return out

def daily_reading(day):
    """Midnight-ish SNOTEL depth for a day: the 06Z file normally carries it."""
    got = {}
    for hh in ("06", "12", "00", "18"):
        for k, v in nohrsc_file(day, hh).items():
            got.setdefault(k, v)
        if len(got) == len(STATIONS):
            break
    return day.isoformat(), {k: v[0] for k, v in got.items()}

def season_start(today):
    return dt.date(today.year if today.month >= 10 else today.year - 1, 10, 1)


def awdb(duration, begin, end):
    """{key: [(date-or-datetime string, value), ...]} snow depth from NRCS AWDB."""
    url = (f"{AWDB}?stationTriplets={','.join(v[2] for v in SNOTEL.values())}&elements=SNWD"
           f"&duration={duration}&beginDate={begin}&endDate={end}").replace(" ", "%20")
    trip = {v[2]: k for k, v in SNOTEL.items()}
    out = {}
    for stn in json.loads(get(url, timeout=90)):
        vals = stn["data"][0]["values"] if stn.get("data") else []
        out[trip[stn["stationTriplet"]]] = [(v["date"], float(v["value"])) for v in vals
                                            if v.get("value") is not None and 0 <= v["value"] < 400]
    return out


def nws_grid_for(lat, lon):
    p = json.loads(get(f"https://api.weather.gov/points/{lat},{lon}"))["properties"]
    return f"{p['gridId']}/{p['gridX']},{p['gridY']}"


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

def daily_forecast(grid):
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
    today = dt.datetime.now(PT).date().isoformat()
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
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data.json")
    ap.add_argument("--notes")
    ap.add_argument("--days", type=int, default=60, help="history length for the NOHRSC fallback")
    ap.add_argument("--forecast", help="forecast.json from forecast.py, for projection ranges")
    a = ap.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    today = now.astimezone(PT).date()
    start = season_start(today)
    fc = {}
    if a.forecast:
        try:
            fc = json.load(open(a.forecast))
        except Exception as e:
            print("forecast.json not read:", e)

    # season history (daily, midnight readings) and the latest hourly reading, from NRCS AWDB
    hist, latest = {}, {}
    try:
        daily = awdb("DAILY", start, today)
        for k, rows in daily.items():
            for d, v in rows:
                hist.setdefault(d, {})[k] = v
        hourly = awdb("HOURLY", f"{today - dt.timedelta(days=2)} 00:00", f"{today} 23:00")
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
            hist = dict(ex.map(daily_reading, days))
    if len(latest) < len(SNOTEL):
        for back in range(0, 3):
            day = (now - dt.timedelta(days=back)).date()
            for hh in ("18", "12", "06", "00"):
                for k, (v, t) in nohrsc_file(day, hh).items():
                    if k not in latest:
                        latest[k] = (v, t)
    # today's point = the latest hourly reading (daily values appear after midnight)
    for k, (v, _) in latest.items():
        hist.setdefault(today.isoformat(), {}).setdefault(k, v)
    hist = dict(sorted(hist.items()))

    stations = {}
    for k, (name, elev, trip, lat, lon) in SNOTEL.items():
        series = [[d, v[k]] for d, v in hist.items() if k in v]
        lt = latest.get(k)
        cur_depth = lt[0] if lt else (series[-1][1] if series else None)
        st = {"name": name, "elev": elev, "triplet": trip, "lat": lat, "lon": lon,
              "latest": {"depth": lt[0], "time_utc": lt[1] + ":00Z"} if lt else None,
              "series": series}
        try:
            grid = nws_grid_for(lat, lon)
            g = json.loads(get(f"https://api.weather.gov/gridpoints/{grid}"))["properties"]
            fdays = daily_forecast(g)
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
    for pk, p in PARKS.items():
        fn = MODELS[pk]
        est, method, err = fn(cur)
        series = []
        for d, vals in hist.items():
            e, _, _ = fn(vals)
            if e is not None:
                series.append([d, round(e, 1)])
        try:
            grid, text = nws(p)
            fdays = daily_forecast(grid)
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
        }

    data = {"generated_utc": now.replace(microsecond=0).isoformat(),
            "stations": stations, "parks": parks}
    if a.notes:
        try:
            data["notes"] = json.load(open(a.notes))
        except Exception as e:
            data["notes_error"] = str(e)
    json.dump(data, open(a.out, "w"), separators=(",", ":"))
    for pk, p in parks.items():
        print(pk, p["now"], p["verdict"], p["method"], "forecast days:", len(p["forecast"]["days"]))

if __name__ == "__main__":
    main()
