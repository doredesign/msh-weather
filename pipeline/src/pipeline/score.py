"""The scorecard step: how far the page's rules were off (plan 10, stage A).

    msh-score --data DATA_JSON --estimate-log LOG --reports REPORTS
              --forecast-log FORECAST_LOG --out SCORECARD [--mountain ID]
        reads this run's data.json, the estimate log, the reported depths, the
        forecast log and the mountain's observations
        (mountains/<id>/observations.json), and writes state/scorecard.json

Nothing is fetched: the actuals are this refresh's own season series in
data.json, so the scorecard covers the current season's readings only. It
changes no number the page shows. On any read or shape error it logs the
file and the reason, writes nothing (the old scorecard stays) and exits 1;
the workflow runs it with continue-on-error, so the refresh never fails on
it.
"""

import argparse
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pipeline.json_shape import JsonObject, ShapeError, read_json
from pipeline.mountain import Mountain
from pipeline.mountain_read import MOUNTAINS_DIR, config_path, read_mountain
from pipeline.score_inputs import read_entries, read_readings
from pipeline.score_reports import (
    ScoredReport,
    read_issues,
    read_observations,
    read_scored_reports,
)
from pipeline.score_settings import OBSERVATIONS_FILE, CardField
from pipeline.scorecard import Inputs, build_scorecard
from pipeline.settings import DEFAULT_MOUNTAIN

log = logging.getLogger("score")

INDENT = 2


class ScoreError(Exception):
    """The scorecard could not be read or built; the old one is left as it was."""


@dataclass(frozen=True)
class InputPaths:
    data: Path
    estimate_log: Path
    reports: Path
    forecast_log: Path
    observations: Path


def observations_path(mountain_id: str, folder: Path = MOUNTAINS_DIR) -> Path:
    return folder / mountain_id / OBSERVATIONS_FILE


def _read(path: Path, what: str) -> object:
    try:
        return read_json(path)
    except (OSError, ShapeError) as error:
        raise ScoreError(f"Reading {what} {path}: {error}") from error


def _narrow[T](path: Path, step: Callable[[], T]) -> T:
    try:
        return step()
    except ShapeError as error:
        raise ScoreError(f"Reading {path}: {error}") from error


def read_inputs(paths: InputPaths, mountain: Mountain) -> Inputs:
    """Every input, read and narrowed; raises ScoreError naming the file and the reason."""
    data = _read(paths.data, "this run's data.json")
    estimate_log = _read(paths.estimate_log, "the estimate log")
    reports_log = _read(paths.reports, "the reported depths")
    forecast_log = _read(paths.forecast_log, "the forecast log")
    observed: list[ScoredReport] = []
    if paths.observations.is_file():
        observations = _read(paths.observations, "the observations")
        observed = _narrow(paths.observations, lambda: read_observations(observations, mountain))
    reports = _narrow(paths.reports, lambda: read_scored_reports(reports_log, mountain))
    return Inputs(
        _narrow(paths.data, lambda: read_readings(data, mountain)),
        _narrow(paths.estimate_log, lambda: read_entries(estimate_log, mountain)),
        tuple(_narrow(paths.forecast_log, lambda: read_issues(forecast_log, mountain))),
        (*reports, *observed),
    )


def write_scorecard(path: Path, scorecard: JsonObject) -> None:
    """Write the scorecard whole, then put it in place, so a failed write leaves the old one."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    text = json.dumps(scorecard, indent=INDENT, ensure_ascii=False) + "\n"
    _ = temporary.write_text(text, encoding="utf-8")
    _ = temporary.replace(path)


def score(paths: InputPaths, out: Path, mountain: Mountain) -> JsonObject:
    """Read, build and write the scorecard; raises ScoreError and writes nothing on failure."""
    inputs = read_inputs(paths, mountain)
    try:
        scorecard = build_scorecard(inputs, mountain)
    except ShapeError as error:
        raise ScoreError(f"Building the scorecard from {paths.data}: {error}") from error
    write_scorecard(out, scorecard)
    return scorecard


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="msh-score", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    for flag, help_text in (
        ("--data", "this run's data.json"),
        ("--estimate-log", "state/estimate_log.json, with this refresh logged"),
        ("--reports", "state/reported_depths.json"),
        ("--forecast-log", "state/forecast_log.json"),
        ("--out", "where to write the scorecard (state/scorecard.json)"),
    ):
        _ = parser.add_argument(flag, type=Path, required=True, help=help_text)
    _ = parser.add_argument(
        "--mountain", default=DEFAULT_MOUNTAIN, help="the mountain's id, its config in mountains/"
    )
    _ = parser.add_argument(
        "--mountains", type=Path, default=MOUNTAINS_DIR, help="the folder of mountain configs"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = _parser().parse_args(argv)
    mountain_id = str(args.mountain)  # pyright: ignore[reportAny]
    folder = Path(str(args.mountains))  # pyright: ignore[reportAny]
    paths = InputPaths(
        Path(str(args.data)),  # pyright: ignore[reportAny]
        Path(str(args.estimate_log)),  # pyright: ignore[reportAny]
        Path(str(args.reports)),  # pyright: ignore[reportAny]
        Path(str(args.forecast_log)),  # pyright: ignore[reportAny]
        observations_path(mountain_id, folder),
    )
    out = Path(str(args.out))  # pyright: ignore[reportAny]
    try:
        mountain = read_mountain(config_path(mountain_id, folder))
        scorecard = score(paths, out, mountain)
    except (OSError, ShapeError, ScoreError) as error:
        failure = str(error)
    else:
        log.info(
            "Wrote the scorecard of the refresh at %s to %s",
            scorecard[CardField.GENERATED_UTC],
            out,
        )
        return 0
    log.error("Scorecard not written, the old one stays: %s", failure)
    return 1
