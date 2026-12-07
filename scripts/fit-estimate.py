#!/usr/bin/env python3
"""Fits a base's snow depth estimate from past depth readings at the base (plan 08, stage C).

A base with no SNOTEL station of its own, but with past depth readings we may
use (a newspaper's weekly snow report, a ranger's log), gets a fitted
estimate, the way Marble Mountain's and Lone Butte's were fitted from The
Columbian's readings (docs/Data-sources.md):

1. The readings come from a CSV file with the header `date,depth_in`, one
   reading per line, the date written YYYY-MM-DD and the depth in inches.
2. Each reading is paired with each station's depth as it stood at
   READING_TIME that morning: the last hourly reading from midnight to
   READING_TIME on the reading's date, from NRCS AWDB, with the site's
   User-Agent (pipeline/src/pipeline/settings.py). AWDB's hourly times are
   the station's local standard time. A value outside 0 to READING_MAX_IN is
   dropped as a sensor glitch, as the pipeline drops it. This is the pairing
   the old page's formulas were fitted with: its recorded estimates (the
   "calibration" lists in reference/artifact-2026-12-02/climo.json) come out
   from these readings, and AWDB's daily values, which are the depth at the
   end of the day, do not give them.
3. Each formula is fitted by least squares to the readings for which all of
   its stations have a depth: depth = sum of coefficient x station depth,
   through zero, or plus an intercept when the formula asks for one.
4. Its error is the leave-one-out mean absolute error: each reading in turn
   is left out, the formula fitted to the rest, and the reading compared with
   what that fit gives for its day, never below zero, as the page shows it.

It prints the config's "snow" block (mountains/README.md) to stdout, ready to
paste as a base's "snow". What a formula cannot decide is written as a
{"draft": "..."} object, which the config reader refuses until a person
replaces it: each outcome's method (the words the page shows) and typical
error, whose draft gives the leave-one-out error of that combination's
estimate (the mean of its parts, as pipeline/src/pipeline/park_estimate.py
works it out), and the fit's description unless --fit gives it. What each
formula was fitted to is logged to stderr.

A formula is written as its station keys joined by +, with a trailing +1 for
an intercept (the constant term): `jl+pc` is through zero, `jl+1` is June Lake
plus an intercept. Each --part lists one part's formulas in the order they are
tried; the estimate is the mean of the parts that can be worked out.

Usage:
  python3 -I scripts/fit-estimate.py <readings.csv> --station key=triplet [...]
      --part formula [formula ...] [--part ...] [--fit "what the readings are"] [--record <file.json.gz>]

Example, Marble Mountain's formulas:
  python3 -I scripts/fit-estimate.py readings.csv --station jl=553:WA:SNTL --station pc=1104:WA:SNTL --part jl+pc jl+1

It asks AWDB once per reading, POLITE_GAP_S apart. --record saves every AWDB
answer of the run in one gzipped file, as the tests read them
(scripts/fixtures/fit-estimate/ holds the recorded ones).
"""

import argparse
import csv
import datetime as dt
import gzip
import io
import itertools
import json
import re
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlencode

import numpy as np

# Run as `python3 -I`, which leaves this folder off the path; its modules sit beside it.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline_on_path  # noqa: E402, F401  (before the pipeline imports below)
from ground_config import DRAFT_KEY  # noqa: E402
from pipeline.climo import READING_MAX_IN, SNOW_DEPTH, AwdbField  # noqa: E402
from pipeline.json_shape import as_list, as_object, as_str, parse_json  # noqa: E402
from pipeline.mountain import SnowKind  # noqa: E402
from pipeline.mountain_fields import Key  # noqa: E402
from pipeline.settings import AWDB_DATA_URL  # noqa: E402
from pipeline.web import SourceError, fetch_bytes  # noqa: E402
from polite_fetch import FETCH_RETRY_S, FETCH_TRIES, POLITE_GAP_S, log  # noqa: E402

type Fetch = Callable[[str], bytes]
type Depths = dict[str, dict[dt.date, float]]  # station key: depth in inches on each reading's date

# The readings file.
READINGS_DATE = "date"
READINGS_DEPTH = "depth_in"
READINGS_HEADER = (READINGS_DATE, READINGS_DEPTH)

# A formula: station keys joined by TERM_JOIN, then INTERCEPT_TERM for an intercept.
TERM_JOIN = "+"
INTERCEPT_TERM = "1"
STATION_KEY = re.compile(r"^[a-z][a-z0-9]*$")  # as mountain-setup.py names stations
STATION_JOIN = "="
TRIPLET_PARTS = 3  # id:state:network

# The station depth a reading is paired with: the last hourly reading from
# DAY_START to READING_TIME, local standard time, on the reading's date.
DAY_START = dt.time(0, 0)
READING_TIME = dt.time(4, 0)

# AWDB's hourly query and answer.
AWDB_TRIPLETS = "stationTriplets"
AWDB_ELEMENTS = "elements"
AWDB_DURATION = "duration"
AWDB_BEGIN = "beginDate"
AWDB_END = "endDate"
HOURLY = "HOURLY"
AWDB_TIME_FORMAT = "%Y-%m-%d %H:%M"

# The config rounds as the old page's update.py wrote its formulas.
COEFFICIENT_DECIMALS = 3
INTERCEPT_DECIMALS = 1
ERROR_DECIMALS = 1
# Each leave-one-out fit needs at least one reading more than its terms.
SPARE_READINGS = 2
PROGRESS_EVERY = 10  # requests between progress lines


class FitError(Exception):
    """The readings, stations or formulas cannot give a fit."""


@dataclass(frozen=True)
class Reading:
    day: dt.date
    depth_in: float


@dataclass(frozen=True)
class FormulaSpec:
    stations: tuple[str, ...]
    intercept: bool

    def __str__(self) -> str:
        return TERM_JOIN.join(self.stations + ((INTERCEPT_TERM,) if self.intercept else ()))


@dataclass(frozen=True)
class FittedFormula:
    spec: FormulaSpec
    coefficients: tuple[float, ...]  # one per station, in the spec's order
    intercept: float
    readings: tuple[Reading, ...]  # the readings it was fitted to
    loo_error_in: float


# --- Reading the inputs -------------------------------------------------------------------


def parse_readings(text: str, where: str) -> list[Reading]:
    """The readings in a CSV with READINGS_HEADER, oldest first; refuses a repeated date."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or tuple(cell.strip() for cell in rows[0]) != READINGS_HEADER:
        raise FitError(f"{where}: expected the header {','.join(READINGS_HEADER)}, got {rows[:1]}")
    readings: dict[dt.date, Reading] = {}
    for line, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != len(READINGS_HEADER):
            raise FitError(f"{where}:{line}: expected {len(READINGS_HEADER)} values, got {row}")
        try:
            day = dt.date.fromisoformat(row[0].strip())
            depth = float(row[1])
        except ValueError as error:
            raise FitError(f"{where}:{line}: {error}") from error
        if day in readings:
            raise FitError(f"{where}:{line}: {day} is read twice")
        if not 0 <= depth < READING_MAX_IN:
            raise FitError(f"{where}:{line}: depth {depth} is outside 0 to {READING_MAX_IN} in")
        readings[day] = Reading(day, depth)
    if not readings:
        raise FitError(f"{where}: no readings")
    return sorted(readings.values(), key=lambda r: r.day)


def parse_station(text: str) -> tuple[str, str]:
    """key=triplet, as `jl=553:WA:SNTL`."""
    key, sep, triplet = text.partition(STATION_JOIN)
    if not sep or not STATION_KEY.match(key) or len(triplet.split(":")) != TRIPLET_PARTS:
        raise FitError(f"--station {text!r}: expected key=triplet, as jl=553:WA:SNTL")
    return key, triplet


def parse_formula(text: str, stations: Mapping[str, str]) -> FormulaSpec:
    """Station keys joined by +, with a trailing +1 for an intercept."""
    terms = text.split(TERM_JOIN)
    intercept = terms[-1] == INTERCEPT_TERM
    keys = tuple(terms[:-1] if intercept else terms)
    unknown = [key for key in keys if key not in stations]
    if not keys or unknown or len(set(keys)) != len(keys):
        raise FitError(
            f"formula {text!r}: expected distinct station keys from {sorted(stations)} joined by "
            f"{TERM_JOIN}, with {TERM_JOIN}{INTERCEPT_TERM} last for an intercept"
        )
    return FormulaSpec(keys, intercept)


# --- Fetching the stations' depths ---------------------------------------------------------


def morning_url(triplets: Sequence[str], day: dt.date) -> str:
    """AWDB's hourly depths at these stations from DAY_START to READING_TIME on day."""
    query = {
        AWDB_TRIPLETS: ",".join(triplets),
        AWDB_ELEMENTS: SNOW_DEPTH,
        AWDB_DURATION: HOURLY,
        AWDB_BEGIN: dt.datetime.combine(day, DAY_START).strftime(AWDB_TIME_FORMAT),
        AWDB_END: dt.datetime.combine(day, READING_TIME).strftime(AWDB_TIME_FORMAT),
    }
    return f"{AWDB_DATA_URL}?{urlencode(query, safe=':,', quote_via=quote)}"


def parse_morning(body: bytes, stations: Mapping[str, str], day: dt.date) -> dict[str, float]:
    """Each station's last depth from DAY_START to READING_TIME on day; a station with none is left out."""
    where = f"AWDB {day}"
    key_of = {triplet: key for key, triplet in stations.items()}
    start = dt.datetime.combine(day, DAY_START)
    end = dt.datetime.combine(day, READING_TIME)
    depths: dict[str, float] = {}
    for index, item in enumerate(as_list(parse_json(body, where), where)):
        entry = as_object(item, f"{where}[{index}]")
        triplet = as_str(entry.get(AwdbField.STATION_TRIPLET), f"{where}[{index}] triplet")
        if triplet not in key_of:
            raise FitError(f"{where}: answered for {triplet}, which was not asked for")
        data = as_list(entry.get(AwdbField.DATA, []), f"{where} {triplet} data")
        if not data:
            continue
        values = as_list(as_object(data[0], f"{where} {triplet}").get(AwdbField.VALUES), f"{where} {triplet}")
        found: list[tuple[dt.datetime, float]] = []
        for value in values:
            point = as_object(value, f"{where} {triplet} value")
            depth = point.get(AwdbField.VALUE)
            if depth is None:
                continue
            if isinstance(depth, bool) or not isinstance(depth, int | float):
                raise FitError(f"{where} {triplet}: expected a depth, got {depth!r}")
            at = dt.datetime.strptime(as_str(point.get(AwdbField.DATE), f"{where} {triplet} date"), AWDB_TIME_FORMAT)
            if start <= at <= end and 0 <= depth < READING_MAX_IN:
                found.append((at, float(depth)))
        if found:
            depths[key_of[triplet]] = max(found)[1]
    return depths


def fetch_depths(fetch: Fetch, stations: Mapping[str, str], readings: Sequence[Reading]) -> Depths:
    """Each station's morning depth on each reading's date, one AWDB request per reading."""
    log(f"NRCS AWDB: {len(stations)} stations' hourly depths on {len(readings)} mornings")
    depths: Depths = {key: {} for key in stations}
    started = time.monotonic()
    for done, reading in enumerate(readings, start=1):
        for key, depth in parse_morning(fetch(morning_url(list(stations.values()), reading.day)), stations, reading.day).items():
            depths[key][reading.day] = depth
        if done % PROGRESS_EVERY == 0 and done < len(readings):
            left_s = (time.monotonic() - started) / done * (len(readings) - done)
            log(f"NRCS AWDB: {done} of {len(readings)} mornings, about {left_s:.0f} s to go")
    log("NRCS AWDB answered: " + ", ".join(f"{key} on {len(by_day)} mornings" for key, by_day in depths.items()))
    return depths


def polite(fetch: Fetch, gap_s: float = POLITE_GAP_S, retry_s: float = FETCH_RETRY_S) -> Fetch:
    """fetch, waiting at least gap_s between two requests, and trying a failed one FETCH_TRIES times."""
    last_at = [-gap_s]

    def spaced(url: str) -> bytes:
        wait = gap_s - (time.monotonic() - last_at[0])
        if wait > 0:
            time.sleep(wait)
        try:
            return fetch(url)
        finally:
            last_at[0] = time.monotonic()

    def fetch_politely(url: str) -> bytes:
        for _ in range(FETCH_TRIES - 1):
            try:
                return spaced(url)
            except SourceError as error:
                log(f"{error}; trying again in {retry_s:.0f} s")
                time.sleep(retry_s)
        return spaced(url)

    return fetch_politely


def recording(fetch: Fetch, answers: dict[str, str]) -> Fetch:
    """fetch, keeping each answer's text in answers under its URL."""

    def fetch_and_keep(url: str) -> bytes:
        body = fetch(url)
        answers[url] = body.decode()
        return body

    return fetch_and_keep


def write_recording(path: Path, answers: Mapping[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dict(sorted(answers.items())), indent=1) + "\n"
    path.write_bytes(gzip.compress(text.encode(), mtime=0))


def recorded(path: Path) -> Fetch:
    """A fetch answered from a file write_recording made; an unrecorded URL fails loudly."""
    answers = json.loads(gzip.decompress(path.read_bytes()))

    def from_recording(url: str) -> bytes:
        if url not in answers:
            raise FitError(f"{path.name}: no recorded answer for {url}")
        return answers[url].encode()

    return from_recording


# --- Fitting ----------------------------------------------------------------------------------


def design(spec: FormulaSpec, readings: Sequence[Reading], depths: Depths) -> np.ndarray:
    rows = [[depths[key][r.day] for key in spec.stations] for r in readings]
    if spec.intercept:
        rows = [row + [1.0] for row in rows]
    return np.array(rows, dtype=float).reshape(len(readings), len(spec.stations) + int(spec.intercept))


def solve(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    solution, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    if rank < x.shape[1]:
        raise FitError(f"the stations' depths do not tell the terms apart over these {len(y)} readings")
    return solution


def loo_predictions(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """What each reading's day gives when the formula is fitted without it, never below zero."""
    keep = np.ones(len(y), dtype=bool)
    predicted = np.empty(len(y))
    for i in range(len(y)):
        keep[i] = False
        predicted[i] = max(0.0, float(x[i] @ solve(x[keep], y[keep])))
        keep[i] = True
    return predicted


def fitted_to(spec: FormulaSpec, readings: Sequence[Reading], depths: Depths) -> list[Reading]:
    """The readings for which every station of the formula has a depth."""
    return [r for r in readings if all(r.day in depths[key] for key in spec.stations)]


def fit_formula(spec: FormulaSpec, readings: Sequence[Reading], depths: Depths) -> FittedFormula:
    used = fitted_to(spec, readings, depths)
    terms = len(spec.stations) + int(spec.intercept)
    if len(used) < terms + SPARE_READINGS:
        raise FitError(
            f"formula {spec}: {len(used)} readings have every station's depth; "
            f"a leave-one-out fit of {terms} terms needs at least {terms + SPARE_READINGS}"
        )
    x = design(spec, used, depths)
    y = np.array([r.depth_in for r in used])
    solution = solve(x, y)
    error = float(np.mean(np.abs(loo_predictions(x, y) - y)))
    intercept = float(solution[-1]) if spec.intercept else 0.0
    coefficients = tuple(float(c) for c in solution[: len(spec.stations)])
    return FittedFormula(spec, coefficients, intercept, tuple(used), error)


def combinations(parts: Sequence[Sequence[FittedFormula]]) -> list[tuple[int | None, ...]]:
    """Each way the parts can come out, in the config's order, leaving out the one where none could."""
    choices: list[list[int | None]] = [[*range(len(formulas)), None] for formulas in parts]
    return [done for done in itertools.product(*choices) if any(c is not None for c in done)]


def combination_loo(
    parts: Sequence[Sequence[FittedFormula]], used: tuple[int | None, ...], depths: Depths
) -> tuple[float, int]:
    """The leave-one-out mean absolute error of the estimate when these formulas are used, and over how many readings.

    Counted over the readings every formula of the combination was fitted to;
    each formula is refitted without the reading, and the estimate is the mean
    of the parts, never below zero, as park_estimate.py works it out.
    """
    chosen = [parts[p][i] for p, i in enumerate(used) if i is not None]
    shared = sorted(set.intersection(*({r.day for r in f.readings} for f in chosen)))
    if not shared:
        raise FitError(f"formulas {[str(f.spec) for f in chosen]} share no reading to measure their estimate on")
    errors: list[float] = []
    for day in shared:
        values: list[float] = []
        for formula in chosen:
            rest = [r for r in formula.readings if r.day != day]
            held = [r for r in formula.readings if r.day == day]
            solution = solve(design(formula.spec, rest, depths), np.array([r.depth_in for r in rest]))
            values.append(float(design(formula.spec, held, depths)[0] @ solution))
        reported = next(r for r in chosen[0].readings if r.day == day).depth_in
        errors.append(abs(max(0.0, sum(values) / len(values)) - reported))
    return sum(errors) / len(errors), len(errors)


# --- The config's snow block ------------------------------------------------------------------


def formula_json(formula: FittedFormula) -> dict:
    intercept = round(formula.intercept, INTERCEPT_DECIMALS) if formula.spec.intercept else 0
    return {
        Key.TERMS: [
            {Key.STATION: key, Key.COEFFICIENT: round(c, COEFFICIENT_DECIMALS)}
            for key, c in zip(formula.spec.stations, formula.coefficients, strict=True)
        ],
        Key.INTERCEPT: intercept,
        Key.READINGS: len(formula.readings),
        Key.LOO_ERROR_IN: round(formula.loo_error_in, ERROR_DECIMALS),
    }


def outcome_json(parts: Sequence[Sequence[FittedFormula]], used: tuple[int | None, ...], depths: Depths) -> dict:
    chosen = [parts[p][i] for p, i in enumerate(used) if i is not None]
    error, count = combination_loo(parts, used, depths)
    own = ", ".join(f"{f.spec} {round(f.loo_error_in, ERROR_DECIMALS)}" for f in chosen)
    return {
        Key.FORMULAS: list(used),
        Key.METHOD: {
            DRAFT_KEY: f"the words the page shows for an estimate from {' and '.join(str(f.spec) for f in chosen)}"
        },
        Key.TYPICAL_ERROR_IN: {
            DRAFT_KEY: (
                f"a whole number of inches; this combination's leave-one-out error is "
                f"{round(error, ERROR_DECIMALS)} in over {count} readings (the formulas' own: {own})"
            )
        },
    }


def snow_block(parts: Sequence[Sequence[FittedFormula]], depths: Depths, fit_text: str | None) -> dict:
    fit = fit_text if fit_text is not None else {DRAFT_KEY: "what the readings are, who printed them, and when"}
    return {
        Key.KIND: SnowKind.ESTIMATE.value,
        Key.FIT: fit,
        Key.PARTS: [[formula_json(f) for f in formulas] for formulas in parts],
        Key.OUTCOMES: [outcome_json(parts, used, depths) for used in combinations(parts)],
    }


def run_fit(
    fetch: Fetch,
    readings: Sequence[Reading],
    stations: Mapping[str, str],
    part_specs: Sequence[Sequence[FormulaSpec]],
    fit_text: str | None,
) -> tuple[dict, list[list[FittedFormula]]]:
    depths = fetch_depths(fetch, stations, readings)
    parts = [[fit_formula(spec, readings, depths) for spec in specs] for specs in part_specs]
    for formula in itertools.chain.from_iterable(parts):
        left_out = [str(r.day) for r in readings if r not in formula.readings]
        log(
            f"{formula.spec}: {len(formula.readings)} readings, leave-one-out error {formula.loo_error_in:.2f} in"
            + (f"; left out for a missing station depth: {', '.join(left_out)}" if left_out else "")
        )
    return snow_block(parts, depths, fit_text), parts


def main(argv: Sequence[str], fetch: Fetch | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("readings", type=Path, help="CSV with the header date,depth_in")
    parser.add_argument("--station", action="append", required=True, help="key=triplet, as jl=553:WA:SNTL")
    parser.add_argument(
        "--part", action="append", nargs="+", required=True, help="one part's formulas, in the order tried"
    )
    parser.add_argument("--fit", help="what the readings are, for the block's fit field")
    parser.add_argument("--record", type=Path, help="save every AWDB answer in this gzipped JSON file")
    args = parser.parse_args(argv)
    answers: dict[str, str] = {}
    try:
        stations = dict(parse_station(text) for text in args.station)
        if len(stations) != len(args.station):
            raise FitError(f"--station names a key twice: {args.station}")
        part_specs = [[parse_formula(text, stations) for text in part] for part in args.part]
        readings = parse_readings(args.readings.read_text(encoding="utf-8"), str(args.readings))
        source = fetch if fetch is not None else polite(fetch_bytes)
        block, _ = run_fit(recording(source, answers), readings, stations, part_specs, args.fit)
    except (FitError, SourceError) as error:
        print(f"fit-estimate: {error}", file=sys.stderr)
        return 1
    if args.record is not None:
        write_recording(args.record, answers)
        log(f"recorded {len(answers)} AWDB answers in {args.record}")
    print(json.dumps(block, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
