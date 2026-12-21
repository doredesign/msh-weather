"""Check each published part against the data contract (plan 11, stage C).

The contract is written in TypeScript (src/lib/dataContract.ts) and exported
to JSON Schema by `npm run schemas`, one file per part in schemas/ at the repo
root. A part that does not fit its schema is held back: msh-check removes it
from OUT_DIR/parts/, so the publish job does not upload it and the part's last
good copy stays live, and the run's log names each field and value that did
not fit. When every part this run produced is held, the run fails.

The parts checked are the ones the data job makes (parts_settings.CHECKED_PARTS):
those msh-parts splits out, and the station readings msh-stations writes. A
part may also have a rule its schema cannot say (the station readings' lists
must line up); msh-check hands those in, and a part that fits its schema and
breaks its rule is held the same way.

This is the only module that imports jsonschema (pyproject.toml bans it
elsewhere), and the data job is the only one that installs it.
"""

import json
import logging
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import override

from jsonschema import Draft202012Validator, SchemaError, ValidationError

from pipeline.json_shape import JsonObject, ShapeError, as_list, as_object
from pipeline.parts_settings import CHECKED_PARTS, PART_FILE, PartId

log = logging.getLogger("contract")

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "schemas"
SCHEMA_SUFFIX = ".schema.json"
# jsonschema's names: the keyword for a field that must be there, and the
# root of a JSON path.
REQUIRED_KEYWORD = "required"
JSON_PATH_ROOT = "$"
WHOLE_PART = "the part"
MISSING = "missing"
MAX_VALUE_CHARS = 80
# A held part's annotation lists at most this many mismatches.
MAX_LISTED = 8
WARNING_ANNOTATION = "::warning::"

type Annotate = Callable[[str], None]


@dataclass(frozen=True)
class Mismatch:
    """One place a part does not fit its schema."""

    path: str  # "parks.marble.verdict", or WHOLE_PART
    found: str  # the value there, as JSON and cut short, or MISSING
    problem: str

    @override
    def __str__(self) -> str:
        return f"{self.path}: {self.problem} (found {self.found})"


# A rule a part's schema cannot say: every place the parsed part breaks it.
type PartRule = Callable[[object], tuple[Mismatch, ...]]
NO_RULES: Mapping[PartId, PartRule] = {}


@dataclass(frozen=True)
class PartsChecked:
    passed: tuple[PartId, ...]
    held: dict[PartId, tuple[Mismatch, ...]]


def schema_path(part: PartId, folder: Path = SCHEMAS_DIR) -> Path:
    return folder / f"{part}{SCHEMA_SUFFIX}"


def read_schema(part: PartId, folder: Path = SCHEMAS_DIR) -> JsonObject:
    """The part's schema, itself checked as JSON Schema; raises ShapeError naming the file."""
    path = schema_path(part, folder)
    schema = as_object(parse_part(path.read_text(encoding="utf-8"), str(path)), str(path))
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as error:
        raise ShapeError(f"{path}: not a JSON Schema ({error.message})") from error
    return schema


def reject_constant(constant: str) -> object:
    """NaN and Infinity: Python reads them, the page's JSON.parse does not."""
    raise ShapeError(f"{constant} is not a number the page can read")


def parse_part(text: str, where: str) -> object:
    try:
        return json.loads(text, parse_constant=reject_constant)  # pyright: ignore[reportAny]
    except json.JSONDecodeError as error:
        raise ShapeError(f"{where}: not valid JSON ({error})") from error
    except ShapeError as error:
        raise ShapeError(f"{where}: {error}") from error


def shown(value: object) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= MAX_VALUE_CHARS else f"{text[:MAX_VALUE_CHARS]}..."


def field_path(json_path: str) -> str:
    """jsonschema's "$.parks.marble" as "parks.marble"; the root as WHOLE_PART."""
    if json_path == JSON_PATH_ROOT:
        return WHOLE_PART
    return json_path.removeprefix(JSON_PATH_ROOT).removeprefix(".")


def joined(parent: str, name: str) -> str:
    return name if parent == WHOLE_PART else f"{parent}.{name}"


def error_mismatches(error: ValidationError) -> list[Mismatch]:
    """A missing field is named by its own path, as the page names it."""
    path = field_path(error.json_path)
    if error.validator == REQUIRED_KEYWORD:
        present = as_object(error.instance, path)
        required = as_list(error.validator_value, f"{path} {REQUIRED_KEYWORD}")
        return [
            Mismatch(joined(path, str(name)), MISSING, "a field the contract requires")
            for name in required
            if str(name) not in present
        ]
    return [Mismatch(path, shown(error.instance), error.message)]


def check_part(body: object, schema: JsonObject) -> tuple[Mismatch, ...]:
    """Every place the part does not fit its schema, in path order; empty when it fits."""
    found: dict[tuple[str, str], Mismatch] = {}
    for error in Draft202012Validator(schema).iter_errors(body):
        for mismatch in error_mismatches(error):
            _ = found.setdefault((mismatch.path, mismatch.problem), mismatch)
    return tuple(sorted(found.values(), key=lambda mismatch: mismatch.path))


def check_part_file(
    path: Path, schema: JsonObject, rule: PartRule | None = None
) -> tuple[Mismatch, ...]:
    """The part against its schema, then, when it fits, against its own rule."""
    try:
        body = parse_part(path.read_text(encoding="utf-8"), str(path))
    except (OSError, ShapeError) as error:
        return (Mismatch(WHOLE_PART, MISSING, str(error)),)
    mismatches = check_part(body, schema)
    if mismatches or rule is None:
        return mismatches
    return rule(body)


def check_parts(
    out_dir: Path, schemas_dir: Path = SCHEMAS_DIR, rules: Mapping[PartId, PartRule] = NO_RULES
) -> PartsChecked:
    """Each part this run wrote under OUT_DIR/parts/, against its schema and its rule.

    A part its step held back has no file, and is neither passed nor held here.
    """
    passed: list[PartId] = []
    held: dict[PartId, tuple[Mismatch, ...]] = {}
    for part in CHECKED_PARTS:
        path = out_dir / PART_FILE[part]
        if not path.exists():
            continue
        mismatches = check_part_file(path, read_schema(part, schemas_dir), rules.get(part))
        if mismatches:
            held[part] = mismatches
        else:
            passed.append(part)
    return PartsChecked(passed=tuple(passed), held=held)


def annotate_stdout(line: str) -> None:
    """A GitHub Actions annotation must start its own line on the job's output."""
    _ = sys.stdout.write(f"{line}\n")
    _ = sys.stdout.flush()


def hold_parts(out_dir: Path, checked: PartsChecked, annotate: Annotate = annotate_stdout) -> None:
    """Remove each held part, so it is not uploaded, and say why in the run's log."""
    for part, mismatches in checked.held.items():
        (out_dir / PART_FILE[part]).unlink()
        listed = "; ".join(str(mismatch) for mismatch in mismatches[:MAX_LISTED])
        more = len(mismatches) - MAX_LISTED
        tail = f"; and {more} more" if more > 0 else ""
        contract = f"the data contract (schemas/{part}{SCHEMA_SUFFIX})"
        why = f"it does not fit {contract}, so its last good copy stays live"
        annotate(f"{WARNING_ANNOTATION}Held the {part} part: {why}. {listed}{tail}")
    for part in checked.passed:
        log.info("The %s part fits the data contract", part)


def all_held_problems(checked: PartsChecked) -> list[str]:
    """A failed check when this run produced parts and none of them fits the contract."""
    if checked.passed or not checked.held:
        return []
    named = ", ".join(sorted(checked.held))
    return [f"every part this run produced fails the data contract ({named}); nothing to publish"]


def check_and_hold_parts(
    out_dir: Path,
    schemas_dir: Path = SCHEMAS_DIR,
    annotate: Annotate = annotate_stdout,
    rules: Mapping[PartId, PartRule] = NO_RULES,
) -> list[str]:
    """msh-check's part of plan 11: check, hold, and the problems that fail the run."""
    if not any((out_dir / PART_FILE[part]).exists() for part in CHECKED_PARTS):
        log.warning("No parts in %s to check: no step wrote one this run", out_dir)
        return []
    try:
        checked = check_parts(out_dir, schemas_dir, rules)
    except (OSError, ShapeError) as error:
        return [f"Reading the data contract in {schemas_dir}: {error}"]
    hold_parts(out_dir, checked, annotate)
    return all_held_problems(checked)
