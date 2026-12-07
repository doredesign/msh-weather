"""mountains/<id>/setup.json: the per-mountain picks only the setup script reads.

Neither the pipeline nor the site reads these, so they stay out of the
config: named places (landmarks), which of them the terrain file and the
skyline mark, and which Forest Service trails and roads (and which of the
site's own lines) the 3D view draws, in which layer and under what name.

{
  "landmarks": [{"key", "name", "lat", "lon", "source"}],
  "terrain_marks": [landmark key, ...],        written into terrain.json by key
  "skyline_marks": [{"level": level id, "landmark": landmark key (optional)}],
  "routes": {
    "trails": [{"number", "layer", "name", "to_confirm" (optional)}],
    "roads": [the same],
    "own_lines": {"file", "lines": [{"title", "key", "layer", "name"}]} or null,
    "stretches": [{"number", "start": landmark key, "to_nearer_end_of": number}]
  }
}

A skyline mark without a landmark stands at its level's point in the config;
the summit level's mark is the highest ground near the summit. "to_confirm"
says why a pick waits on a person, and the setup report lists it.
"""

import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

SETUP_FILE = "setup.json"


class Layer(StrEnum):
    """ROUTE_LAYER in src/lib/settings.ts."""

    CLIMBING = "climbing"
    LOOWIT = "loowit"  # the trail round the mountain
    ROADS = "roads"
    TRAILS = "trails"


class SetupKey(StrEnum):
    LANDMARKS = "landmarks"
    KEY = "key"
    NAME = "name"
    LAT = "lat"
    LON = "lon"
    SOURCE = "source"
    TERRAIN_MARKS = "terrain_marks"
    SKYLINE_MARKS = "skyline_marks"
    LEVEL = "level"
    LANDMARK = "landmark"
    ROUTES = "routes"
    TRAILS = "trails"
    ROADS = "roads"
    NUMBER = "number"
    LAYER = "layer"
    TO_CONFIRM = "to_confirm"
    OWN_LINES = "own_lines"
    FILE = "file"
    LINES = "lines"
    TITLE = "title"
    STRETCHES = "stretches"
    START = "start"
    TO_NEARER_END_OF = "to_nearer_end_of"


class SetupError(ValueError):
    """The setup file is not the shape this module reads."""


@dataclass(frozen=True)
class Landmark:
    key: str
    name: str
    lat: float
    lon: float
    source: str


@dataclass(frozen=True)
class SkylineMark:
    level: str
    landmark: str | None


@dataclass(frozen=True)
class RoutePick:
    number: str
    layer: Layer
    name: str
    to_confirm: str | None


@dataclass(frozen=True)
class OwnLine:
    title: str
    key: str
    layer: Layer
    name: str


@dataclass(frozen=True)
class OwnLines:
    file: str
    path_in_repo: str
    lines: tuple[OwnLine, ...]


@dataclass(frozen=True)
class Stretch:
    number: str
    start: str
    to_nearer_end_of: str


@dataclass(frozen=True)
class MountainSetup:
    landmarks: tuple[Landmark, ...]
    terrain_marks: tuple[str, ...]
    skyline_marks: tuple[SkylineMark, ...]
    trails: tuple[RoutePick, ...]
    roads: tuple[RoutePick, ...]
    own_lines: OwnLines | None
    stretches: tuple[Stretch, ...]


def _get(value: dict, key: SetupKey, kind: type | tuple[type, ...], where: str):
    if not isinstance(value, dict) or key not in value:
        raise SetupError(f"{where}: missing {key!r}")
    item = value[key]
    if isinstance(item, bool) or not isinstance(item, kind):
        raise SetupError(f"{where}.{key}: expected {kind}, got {item!r}")
    return item


def _optional(value: dict, key: SetupKey, kind: type, where: str):
    return _get(value, key, kind, where) if key in value and value[key] is not None else None


def _list(value: dict, key: SetupKey, where: str) -> list[tuple[dict, str]]:
    return [(item, f"{where}.{key}[{i}]") for i, item in enumerate(_get(value, key, list, where))]


def _layer(value: dict, where: str) -> Layer:
    name = _get(value, SetupKey.LAYER, str, where)
    if name not in set(Layer):
        raise SetupError(f"{where}.{SetupKey.LAYER}: expected one of {[str(x) for x in Layer]}, got {name!r}")
    return Layer(name)


def _pick(value: dict, where: str) -> RoutePick:
    number = _get(value, SetupKey.NUMBER, str, where)
    name = _get(value, SetupKey.NAME, str, where)
    return RoutePick(number, _layer(value, where), name, _optional(value, SetupKey.TO_CONFIRM, str, where))


def read_setup(path: Path, repo: Path) -> MountainSetup:
    """The setup file, checked; every key it refers to must be defined in it, and its own lines file must exist."""
    where = str(path.relative_to(repo)) if path.is_relative_to(repo) else str(path)
    raw = json.loads(path.read_text())
    landmarks = tuple(
        Landmark(
            _get(item, SetupKey.KEY, str, at),
            _get(item, SetupKey.NAME, str, at),
            float(_get(item, SetupKey.LAT, (int, float), at)),
            float(_get(item, SetupKey.LON, (int, float), at)),
            _get(item, SetupKey.SOURCE, str, at),
        )
        for item, at in _list(raw, SetupKey.LANDMARKS, where)
    )
    known = {mark.key for mark in landmarks}
    if len(known) != len(landmarks):
        raise SetupError(f"{where}: landmark keys repeat")
    terrain_marks = tuple(_get(raw, SetupKey.TERRAIN_MARKS, list, where))
    if not all(isinstance(key, str) for key in terrain_marks):
        raise SetupError(f"{where}.{SetupKey.TERRAIN_MARKS}: expected landmark keys, got {terrain_marks!r}")
    skyline_marks = tuple(
        SkylineMark(_get(item, SetupKey.LEVEL, str, at), _optional(item, SetupKey.LANDMARK, str, at))
        for item, at in _list(raw, SetupKey.SKYLINE_MARKS, where)
    )
    routes = _get(raw, SetupKey.ROUTES, dict, where)
    at = f"{where}.{SetupKey.ROUTES}"
    trails = tuple(_pick(item, item_at) for item, item_at in _list(routes, SetupKey.TRAILS, at))
    roads = tuple(_pick(item, item_at) for item, item_at in _list(routes, SetupKey.ROADS, at))
    own_raw = _optional(routes, SetupKey.OWN_LINES, dict, at)
    own_lines = None
    if own_raw is not None:
        own_at = f"{at}.{SetupKey.OWN_LINES}"
        file = _get(own_raw, SetupKey.FILE, str, own_at)
        if not (path.parent / file).exists():
            raise SetupError(f"{own_at}.{SetupKey.FILE}: {path.parent / file} does not exist")
        lines = tuple(
            OwnLine(
                _get(item, SetupKey.TITLE, str, line_at),
                _get(item, SetupKey.KEY, str, line_at),
                _layer(item, line_at),
                _get(item, SetupKey.NAME, str, line_at),
            )
            for item, line_at in _list(own_raw, SetupKey.LINES, own_at)
        )
        own_lines = OwnLines(file, str((path.parent / file).relative_to(repo)), lines)
    stretches = tuple(
        Stretch(
            _get(item, SetupKey.NUMBER, str, s_at),
            _get(item, SetupKey.START, str, s_at),
            _get(item, SetupKey.TO_NEARER_END_OF, str, s_at),
        )
        for item, s_at in _list(routes, SetupKey.STRETCHES, at)
    )
    setup = MountainSetup(landmarks, terrain_marks, skyline_marks, trails, roads, own_lines, stretches)
    _check_references(setup, where)
    return setup


def _check_references(setup: MountainSetup, where: str) -> None:
    known = {mark.key for mark in setup.landmarks}
    numbers = [r.number for r in setup.trails + setup.roads]
    numbers += [line.key for line in setup.own_lines.lines] if setup.own_lines else []
    if len(set(numbers)) != len(numbers):
        raise SetupError(f"{where}: route numbers and own line keys repeat: {numbers}")
    used = list(setup.terrain_marks) + [m.landmark for m in setup.skyline_marks if m.landmark is not None]
    used += [s.start for s in setup.stretches]
    unknown = sorted(set(used) - known)
    if unknown:
        raise SetupError(f"{where}: no landmark keyed {unknown}")
    for stretch in setup.stretches:
        missing = {stretch.number, stretch.to_nearer_end_of} - set(numbers)
        if missing:
            raise SetupError(
                f"{where}: the stretch of {stretch.number} names routes it does not draw: {sorted(missing)}"
            )
    levels = [m.level for m in setup.skyline_marks]
    if len(set(levels)) != len(levels):
        raise SetupError(f"{where}: skyline marks repeat a level: {levels}")
