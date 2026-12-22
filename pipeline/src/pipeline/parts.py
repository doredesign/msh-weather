"""Split this refresh's output into the published parts (plan 11, stage A).

    msh-parts OUT_DIR --state STATE_DIR
        reads OUT_DIR/data.json and OUT_DIR/forecast.json, and the notes this
        run used (STATE_DIR/notes.json and STATE_DIR/forecasters.json); writes
        OUT_DIR/parts/<part>.json for each part this refresh produced, and
        removes any it did not, so the folder holds only this run's parts

Each part moves whole fields, under their own names (parts_settings.py):

    part      holds                                         from            refreshed_utc
    estimate  stations, parks (the NWS gridpoint forecast,  data.json       its generated_utc
              projection, basis, reported depths),
              forecast_refreshed_utc
    forecast  runs, labels, nws, mountain, stations,        forecast.json   its generated_utc
              parks, afd (null when not fetched)
    bivouac   access                                        forecast.json   its generated_utc
    notes     reports (notes.json), forecasters             the state       the newer checked_utc
              (forecasters.json)
    dropped   both generated_utc (now refreshed_utc), data.json's notes and notes_error and
              forecast.json's forecasters (copies of the state files), forecast.json's errors

The rules for a part this refresh could not produce (its live copy stays):
  - No data.json: msh-update could not read NRCS and made no estimate
    (ADR-0033). No estimate part. The estimate's time is otherwise the
    refresh's own clock, which the others are measured against; without it
    they are measured against the time of this step.
  - forecast.json more than PART_STALE_AFTER older than the estimate came
    from the live site, after forecast.py failed twice: no forecast part and
    no Bivouac part.
  - forecast.json with no Bivouac status in `access` (missing, or empty
    since plan 11 stage D: the page could not be fetched): no Bivouac part.
  - Neither notes file checked within PART_STALE_AFTER of the estimate: the
    notes job failed or read nothing, and the downloaded notes were used. No
    notes part.
  - The estimate's projection ranges use forecast.json's model ranges
    whichever way it came, so the estimate records that forecast's time as
    forecast_refreshed_utc, and the page gives a number built from both the
    older of the two times (plan 11, decision 7).
The stations part (plan 14) is not split out here: msh-stations fetches and
writes it (stations_part.py), and this step neither writes nor removes it.
A source newer than the estimate cannot happen in a refresh, and a field in no
part and not named as dropped is never passed over: either fails the split
(exit 1), naming the file and the field.
"""

import argparse
import datetime as dt
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pipeline.json_shape import JsonObject, ShapeError, as_object, as_str, field, read_json
from pipeline.parts_settings import (
    BIVOUAC_FIELD,
    DATA_FIELD_PART,
    DATA_FIELDS_DROPPED,
    FORECAST_FIELD_PART,
    FORECAST_FIELDS_DROPPED,
    FORECAST_FIELDS_NULL_WHEN_MISSING,
    PART_FILE,
    PART_STALE_AFTER,
    SPLIT_PARTS,
    PartField,
    PartId,
    RefreshField,
)
from pipeline.settings import CHECKED_UTC, DATA_FILE, FORECAST_FILE, FORECASTERS_FILE, NOTES_FILE

log = logging.getLogger("parts")

COMPACT = (",", ":")
SECONDS_PER_HOUR = 3600


class PartsError(Exception):
    """The refresh's output could not be split; no part is written."""


@dataclass(frozen=True)
class FileLayout:
    """Where each top-level field of one output file goes."""

    name: str
    parts: dict[RefreshField, PartId]
    dropped: dict[RefreshField, str]
    optional: frozenset[RefreshField]


DATA_LAYOUT = FileLayout(DATA_FILE, DATA_FIELD_PART, DATA_FIELDS_DROPPED, frozenset())
FORECAST_LAYOUT = FileLayout(
    FORECAST_FILE,
    FORECAST_FIELD_PART,
    FORECAST_FIELDS_DROPPED,
    FORECAST_FIELDS_NULL_WHEN_MISSING | {BIVOUAC_FIELD},
)
FORECAST_FIELDS = tuple(
    name for name, part in FORECAST_FIELD_PART.items() if part is PartId.FORECAST
)


@dataclass(frozen=True)
class NoEstimate:
    """This run wrote no data.json; `at` is when the split ran."""

    at: dt.datetime


@dataclass(frozen=True)
class RefreshFiles:
    data: JsonObject | NoEstimate
    forecast: JsonObject
    # state/notes.json and state/forecasters.json, as this run's estimate used them.
    reports: JsonObject
    forecasters: JsonObject


@dataclass(frozen=True)
class Held:
    """A part this refresh could not produce, and why."""

    reason: str


type PartOutcome = JsonObject | Held
type Clock = Callable[[], dt.datetime]


@dataclass(frozen=True)
class Split:
    parts: dict[PartId, JsonObject]
    held: dict[PartId, str]
    # Things the run's log should say about parts that were written.
    notices: tuple[str, ...]


def parse_time(value: object, where: str) -> dt.datetime:
    text = as_str(value, where)
    try:
        time = dt.datetime.fromisoformat(text)
    except ValueError as error:
        raise PartsError(f"Splitting the refresh: {where} is not a time: {text!r}") from error
    if time.tzinfo is None:
        raise PartsError(f"Splitting the refresh: {where} has no time zone: {text!r}")
    return time


def stamp(time: dt.datetime) -> str:
    return time.astimezone(dt.UTC).replace(microsecond=0).isoformat()


def hours(span: dt.timedelta) -> str:
    return f"{span.total_seconds() / SECONDS_PER_HOUR:.1f} h"


def age_of(source_time: dt.datetime, estimate_time: dt.datetime, what: str) -> dt.timedelta:
    """How much older a source is than the estimate; never negative in a refresh."""
    if source_time > estimate_time:
        newer = f"{what} at {stamp(source_time)} is newer than the estimate"
        raise PartsError(f"Splitting the refresh: {newer} at {stamp(estimate_time)}")
    return estimate_time - source_time


def sort_fields(source: JsonObject, layout: FileLayout) -> dict[PartId, JsonObject]:
    """Each part's fields from one file, in the layout's order."""
    unknown = sorted(set(source) - set(layout.parts) - set(layout.dropped))
    if unknown:
        named = ", ".join(unknown)
        raise PartsError(f"Splitting {layout.name}: {named} in no part and not dropped")
    missing = [name for name in layout.parts if name not in source and name not in layout.optional]
    if missing:
        raise PartsError(f"Splitting {layout.name}: missing {', '.join(missing)}")
    moved: dict[PartId, JsonObject] = {}
    for name, part in layout.parts.items():
        if name in source:
            moved.setdefault(part, {})[name] = source[name]
    return moved


def forecast_outcomes(
    forecast: JsonObject, forecast_time: dt.datetime, estimate_time: dt.datetime
) -> dict[PartId, PartOutcome]:
    moved = sort_fields(forecast, FORECAST_LAYOUT)
    age = age_of(forecast_time, estimate_time, FORECAST_FILE)
    if age > PART_STALE_AFTER:
        live = f"{FORECAST_FILE} is from {stamp(forecast_time)}, {hours(age)} before the estimate"
        reason = Held(f"{live}: forecast.py failed twice and the live forecast was used")
        return {PartId.FORECAST: reason, PartId.BIVOUAC: reason}
    refreshed: JsonObject = {PartField.REFRESHED_UTC: stamp(forecast_time)}
    # sort_fields refused any other missing field, so a missing one here is
    # one of FORECAST_FIELDS_NULL_WHEN_MISSING, written as null.
    forecast_part = refreshed | {name: moved[PartId.FORECAST].get(name) for name in FORECAST_FIELDS}
    access = forecast.get(BIVOUAC_FIELD)
    if access is not None and as_object(access, f"{FORECAST_FILE} {BIVOUAC_FIELD}"):
        bivouac: PartOutcome = refreshed | moved[PartId.BIVOUAC]
    else:
        errors = json.dumps(forecast.get(RefreshField.ERRORS))
        bivouac = Held(f"{FORECAST_FILE} has no Bivouac status; forecast.py's errors: {errors}")
    return {PartId.FORECAST: forecast_part, PartId.BIVOUAC: bivouac}


def checked_time(notes_file: JsonObject, name: str) -> dt.datetime | None:
    value = notes_file.get(CHECKED_UTC)
    return None if value is None else parse_time(value, f"{name} {CHECKED_UTC}")


def notes_outcome(files: RefreshFiles, estimate_time: dt.datetime) -> PartOutcome:
    checked = [
        time
        for time in (
            checked_time(files.reports, NOTES_FILE),
            checked_time(files.forecasters, FORECASTERS_FILE),
        )
        if time is not None
    ]
    if not checked:
        return Held(f"neither {NOTES_FILE} nor {FORECASTERS_FILE} has a {CHECKED_UTC}")
    newest = max(checked)
    age = age_of(newest, estimate_time, "the notes")
    if age > PART_STALE_AFTER:
        when = f"the notes were last checked {stamp(newest)}, {hours(age)} before the estimate"
        return Held(f"{when}: the notes job failed or read nothing, and the old notes were used")
    return {
        PartField.REFRESHED_UTC: stamp(newest),
        PartField.REPORTS: files.reports,
        PartField.FORECASTERS: files.forecasters,
    }


def estimate_outcome(
    data: JsonObject | NoEstimate, estimate_time: dt.datetime, forecast_time: dt.datetime
) -> PartOutcome:
    if isinstance(data, NoEstimate):
        return Held(f"no {DATA_FILE}: msh-update made no estimate (its step's log says why)")
    return {
        PartField.REFRESHED_UTC: stamp(estimate_time),
        PartField.FORECAST_REFRESHED_UTC: stamp(forecast_time),
        **sort_fields(data, DATA_LAYOUT)[PartId.ESTIMATE],
    }


def split_refresh(files: RefreshFiles) -> Split:
    """Pure: the parts this refresh produced, and why each other one was held."""
    estimate_time = (
        files.data.at
        if isinstance(files.data, NoEstimate)
        else parse_time(
            field(files.data, RefreshField.GENERATED_UTC, DATA_FILE), f"{DATA_FILE} generated_utc"
        )
    )
    forecast_time = parse_time(
        field(files.forecast, RefreshField.GENERATED_UTC, FORECAST_FILE),
        f"{FORECAST_FILE} generated_utc",
    )
    outcomes: dict[PartId, PartOutcome] = {
        PartId.ESTIMATE: estimate_outcome(files.data, estimate_time, forecast_time),
        **forecast_outcomes(files.forecast, forecast_time, estimate_time),
        PartId.NOTES: notes_outcome(files, estimate_time),
    }
    parts = {key: value for key, value in outcomes.items() if not isinstance(value, Held)}
    held = {key: value.reason for key, value in outcomes.items() if isinstance(value, Held)}
    notices = tuple(
        f"the {PartId.FORECAST} part's {name} is null: forecast.py could not fetch it this run"
        for name in sorted(FORECAST_FIELDS_NULL_WHEN_MISSING)
        if PartId.FORECAST in parts and parts[PartId.FORECAST][name] is None
    )
    return Split(parts=parts, held=held, notices=notices)


def read_refresh_files(out_dir: Path, state_dir: Path, now: dt.datetime) -> RefreshFiles:
    def read(path: Path) -> JsonObject:
        return as_object(read_json(path), str(path))

    data_path = out_dir / DATA_FILE
    return RefreshFiles(
        data=read(data_path) if data_path.exists() else NoEstimate(now),
        forecast=read(out_dir / FORECAST_FILE),
        reports=read(state_dir / NOTES_FILE),
        forecasters=read(state_dir / FORECASTERS_FILE),
    )


def write_parts(out_dir: Path, split: Split) -> None:
    """Each part written, and each part held removed, so no older copy is published."""
    for part_id in SPLIT_PARTS:
        path = out_dir / PART_FILE[part_id]
        part = split.parts.get(part_id)
        if part is None:
            path.unlink(missing_ok=True)
            log.warning("Held the %s part: %s", part_id, split.held[part_id])
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        _ = path.write_text(json.dumps(part, separators=COMPACT), encoding="utf-8")
        log.info("Wrote %s, refreshed %s", PART_FILE[part_id], part[PartField.REFRESHED_UTC])
    for notice in split.notices:
        log.warning("Note: %s", notice)


def _utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def main(argv: list[str] | None = None, clock: Clock = _utc_now) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="msh-parts", description=__doc__)
    _ = parser.add_argument("folder", type=Path, help="holds data.json and forecast.json")
    _ = parser.add_argument("--state", type=Path, required=True, help="the state/ folder")
    args = parser.parse_args(argv)
    out_dir = Path(str(args.folder))  # pyright: ignore[reportAny]
    state_dir = Path(str(args.state))  # pyright: ignore[reportAny]
    try:
        split = split_refresh(read_refresh_files(out_dir, state_dir, clock()))
    except (OSError, ShapeError, PartsError) as error:
        log.error("Splitting the refresh in %s: %s", out_dir, error)  # noqa: TRY400 (no traceback)
        return 1
    write_parts(out_dir, split)
    return 0
