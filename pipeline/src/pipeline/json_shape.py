"""Narrow parsed JSON (typed as object) to the shapes the pipeline expects.

Every helper names where the value came from, so a failure says which file
and which field was wrong.
"""

import json
from pathlib import Path
from typing import cast

type JsonObject = dict[str, object]


class ShapeError(ValueError):
    """A JSON value is not the shape the pipeline expects."""


def parse_json(text: str | bytes, where: str) -> object:
    try:
        parsed = cast("object", json.loads(text))
    except json.JSONDecodeError as error:
        raise ShapeError(f"{where}: not valid JSON ({error})") from error
    return parsed


def read_json(path: Path) -> object:
    return parse_json(path.read_text(encoding="utf-8"), str(path))


def as_object(value: object, where: str) -> JsonObject:
    if not isinstance(value, dict):
        raise ShapeError(f"{where}: expected an object, got {type(value).__name__}")
    narrowed: JsonObject = {}
    for key, item in cast("dict[object, object]", value).items():
        if not isinstance(key, str):
            raise ShapeError(f"{where}: expected string keys, got {type(key).__name__}")
        narrowed[key] = item
    return narrowed


def as_list(value: object, where: str) -> list[object]:
    if not isinstance(value, list):
        raise ShapeError(f"{where}: expected a list, got {type(value).__name__}")
    return list(cast("list[object]", value))


def as_str(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise ShapeError(f"{where}: expected a string, got {type(value).__name__}")
    return value


def as_number(value: object, where: str) -> float:
    """A JSON number (int or float, never a bool) as a float."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ShapeError(f"{where}: expected a number, got {value!r}")
    return float(value)


def as_int(value: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ShapeError(f"{where}: expected a whole number, got {value!r}")
    return value


def field(container: JsonObject, name: str, where: str) -> object:
    if name not in container:
        raise ShapeError(f"{where}: missing {name}")
    return container[name]
