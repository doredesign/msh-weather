"""Read and check a mountain's config in mountains/<id>.json (plan 08).

Fails loudly, naming the file and the field, on anything that is not the
shape mountain.py describes: a missing field, a wrong type, a repeated key, a
level or sno-park at a point that does not exist, a station or sno-park that
does not exist named by a base's snow or a written source, an estimate whose
outcomes do not cover every way its formulas can come out, or a 3D view
wider than its grid.
"""

from itertools import product
from pathlib import Path

from pipeline.json_shape import JsonObject, ShapeError, as_int, as_list, as_object, field, read_json
from pipeline.mountain import (
    Access,
    BaseSnow,
    Box,
    Estimate,
    Formula,
    Level,
    MeasuredAtBase,
    MonthDay,
    Mountain,
    NearestStation,
    Nomads,
    NoSnowNumber,
    Outcome,
    Park,
    Point,
    Season,
    SnowKind,
    Station,
    Summit,
    Term,
)
from pipeline.mountain_fields import (
    Key,
    int_at,
    number_at,
    object_at,
    objects_at,
    one_of,
    optional_str_at,
    str_at,
)
from pipeline.mountain_page import check_page, page_from
from pipeline.mountain_read_notes import check_notes, ground_from, note_source_from

MOUNTAINS_DIR = Path(__file__).resolve().parents[3] / "mountains"
CONFIG_SUFFIX = ".json"
MONTHS = 12
DAYS_IN_A_MONTH = 31


def config_path(mountain_id: str, folder: Path = MOUNTAINS_DIR) -> Path:
    return folder / f"{mountain_id}{CONFIG_SUFFIX}"


def read_mountain(path: Path) -> Mountain:
    """Read and check a mountain's config; fails naming the file and the field."""
    return to_mountain(read_json(path), str(path))


def _box(value: JsonObject, where: str) -> Box:
    box = Box(
        north=number_at(value, Key.NORTH, where),
        south=number_at(value, Key.SOUTH, where),
        west=number_at(value, Key.WEST, where),
        east=number_at(value, Key.EAST, where),
    )
    if box.south >= box.north or box.west >= box.east:
        raise ShapeError(f"{where}: south must be below north and west before east, got {box}")
    return box


def _point(value: JsonObject, where: str) -> Point:
    return Point(
        key=str_at(value, Key.KEY, where),
        lat=number_at(value, Key.LAT, where),
        lon=number_at(value, Key.LON, where),
        nws_grid=str_at(value, Key.NWS_GRID, where),
    )


def _level(value: JsonObject, where: str) -> Level:
    season = optional_str_at(value, Key.SEASON, where)
    if season is not None and season not in set(Season):
        raise ShapeError(f"{where}.{Key.SEASON}: expected one of {list(Season)}, got {season!r}")
    return Level(
        id=str_at(value, Key.ID, where),
        name=str_at(value, Key.NAME, where),
        place=str_at(value, Key.PLACE, where),
        point=str_at(value, Key.POINT, where),
        elev_ft=int_at(value, Key.ELEV_FT, where),
        season=None if season is None else Season(season),
    )


def _station(value: JsonObject, where: str) -> Station:
    return Station(
        key=str_at(value, Key.KEY, where),
        name=str_at(value, Key.NAME, where),
        triplet=str_at(value, Key.TRIPLET, where),
        lat=number_at(value, Key.LAT, where),
        lon=number_at(value, Key.LON, where),
        elev_ft=int_at(value, Key.ELEV_FT, where),
        nws_grid=str_at(value, Key.NWS_GRID, where),
        nohrsc_id=optional_str_at(value, Key.NOHRSC_ID, where),
    )


def _formula(value: JsonObject, where: str) -> Formula:
    terms = tuple(
        Term(
            station=str_at(term, Key.STATION, term_where),
            coefficient=number_at(term, Key.COEFFICIENT, term_where),
        )
        for term, term_where in objects_at(value, Key.TERMS, where)
    )
    if not terms:
        raise ShapeError(f"{where}.{Key.TERMS}: a formula needs at least one station")
    return Formula(
        terms=terms,
        intercept=number_at(value, Key.INTERCEPT, where),
        readings=int_at(value, Key.READINGS, where),
        loo_error_in=number_at(value, Key.LOO_ERROR_IN, where),
    )


def _formula_index(value: object, where: str) -> int | None:
    return None if value is None else as_int(value, where)


def _outcome(value: JsonObject, where: str) -> Outcome:
    used = as_list(field(value, Key.FORMULAS, where), f"{where}.{Key.FORMULAS}")
    return Outcome(
        formulas=tuple(
            _formula_index(index, f"{where}.{Key.FORMULAS}[{position}]")
            for position, index in enumerate(used)
        ),
        method=str_at(value, Key.METHOD, where),
        typical_error_in=int_at(value, Key.TYPICAL_ERROR_IN, where),
    )


def _estimate(value: JsonObject, where: str) -> Estimate:
    parts_where = f"{where}.{Key.PARTS}"
    parts = tuple(
        tuple(
            _formula(as_object(formula, f"{parts_where}[{part}][{index}]"), parts_where)
            for index, formula in enumerate(as_list(formulas, f"{parts_where}[{part}]"))
        )
        for part, formulas in enumerate(as_list(field(value, Key.PARTS, where), parts_where))
    )
    estimate = Estimate(
        fit=str_at(value, Key.FIT, where),
        parts=parts,
        outcomes=tuple(_outcome(item, at) for item, at in objects_at(value, Key.OUTCOMES, where)),
    )
    _check_outcomes(estimate, where)
    return estimate


def _check_outcomes(estimate: Estimate, where: str) -> None:
    """Every combination the formulas can produce has exactly one outcome."""
    wanted = _combinations(estimate.parts)
    named = [outcome.formulas for outcome in estimate.outcomes]
    if sorted(named, key=str) != sorted(wanted, key=str):
        raise ShapeError(
            f"{where}.{Key.OUTCOMES}: expected one outcome for each of {wanted}, got {named}"
        )


def _combinations(parts: tuple[tuple[Formula, ...], ...]) -> list[tuple[int | None, ...]]:
    """Each way the parts can come out, leaving out the one where none could."""
    choices: list[list[int | None]] = [[*range(len(formulas)), None] for formulas in parts]
    return [done for done in product(*choices) if any(c is not None for c in done)]


def _snow(value: JsonObject, where: str) -> BaseSnow:
    match one_of(SnowKind, str_at(value, Key.KIND, where), f"{where}.{Key.KIND}"):
        case SnowKind.ESTIMATE:
            return _estimate(value, where)
        case SnowKind.MEASURED:
            return MeasuredAtBase(station=str_at(value, Key.STATION, where))
        case SnowKind.NEAREST_STATION:
            return NearestStation(station=str_at(value, Key.STATION, where))
        case SnowKind.NONE:
            return NoSnowNumber()


def _park(value: JsonObject, where: str) -> Park:
    return Park(
        key=str_at(value, Key.KEY, where),
        name=str_at(value, Key.NAME, where),
        point=str_at(value, Key.POINT, where),
        elev_ft=int_at(value, Key.ELEV_FT, where),
        snow=_snow(object_at(value, Key.SNOW, where), f"{where}.{Key.SNOW}"),
    )


def _access(container: JsonObject, where: str) -> Access | None:
    if Key.ACCESS not in container:
        return None
    value = object_at(container, Key.ACCESS, where)
    at = f"{where}.{Key.ACCESS}"
    closed = object_at(value, Key.USUALLY_CLOSED, at)
    closed_at = f"{at}.{Key.USUALLY_CLOSED}"
    return Access(
        key=str_at(value, Key.KEY, at),
        url=str_at(value, Key.URL, at),
        usually_closed_from=_month_day(object_at(closed, Key.FROM, closed_at), closed_at),
        usually_closed_to=_month_day(object_at(closed, Key.TO, closed_at), closed_at),
    )


def _month_day(value: JsonObject, where: str) -> MonthDay:
    month_day = MonthDay(month=int_at(value, Key.MONTH, where), day=int_at(value, Key.DAY, where))
    if not 1 <= month_day.month <= MONTHS or not 1 <= month_day.day <= DAYS_IN_A_MONTH:
        raise ShapeError(f"{where}: no such day as {month_day}")
    return month_day


def to_mountain(value: object, where: str) -> Mountain:
    config = as_object(value, where)
    summit = object_at(config, Key.SUMMIT, where)
    nomads = object_at(config, Key.NOMADS, where)
    mountain = Mountain(
        id=str_at(config, Key.ID, where),
        name=str_at(config, Key.NAME, where),
        summit=Summit(
            lat=number_at(summit, Key.LAT, f"{where}.{Key.SUMMIT}"),
            lon=number_at(summit, Key.LON, f"{where}.{Key.SUMMIT}"),
            elev_ft=int_at(summit, Key.ELEV_FT, f"{where}.{Key.SUMMIT}"),
        ),
        nws_office=str_at(config, Key.NWS_OFFICE, where),
        nomads=Nomads(
            gfs_box=_box(object_at(nomads, Key.GFS_BOX, where), f"{where}.{Key.GFS_BOX}"),
            hrrr_box=_box(object_at(nomads, Key.HRRR_BOX, where), f"{where}.{Key.HRRR_BOX}"),
        ),
        points=tuple(_point(item, at) for item, at in objects_at(config, Key.POINTS, where)),
        levels=tuple(_level(item, at) for item, at in objects_at(config, Key.LEVELS, where)),
        stations=tuple(_station(item, at) for item, at in objects_at(config, Key.STATIONS, where)),
        parks=tuple(_park(item, at) for item, at in objects_at(config, Key.PARKS, where)),
        access=_access(config, where),
        notes=tuple(
            note_source_from(item, at) for item, at in objects_at(config, Key.NOTES, where)
        ),
        ground=ground_from(object_at(config, Key.GROUND, where), f"{where}.{Key.GROUND}"),
        page=page_from(config, where),
    )
    _check_references(mountain, where)
    check_notes(mountain, where)
    check_page(
        mountain.page,
        [station.key for station in mountain.stations],
        [park.key for park in mountain.parks],
        where,
    )
    return mountain


def _check_references(mountain: Mountain, where: str) -> None:
    """Every key is unique, and every name a level, park or formula uses exists."""
    points = [point.key for point in mountain.points]
    stations = [station.key for station in mountain.stations]
    for kind, keys in (("point", points), ("station", stations)):
        if len(set(keys)) != len(keys):
            raise ShapeError(f"{where}: {kind} keys repeat: {keys}")
    if set(points) & set(stations):
        raise ShapeError(
            f"{where}: a station key is also a point key: {set(points) & set(stations)}"
        )
    for user, point in [(level.id, level.point) for level in mountain.levels] + [
        (park.key, park.point) for park in mountain.parks
    ]:
        if point not in points:
            raise ShapeError(f"{where}: {user} names point {point!r}, not one of {points}")
    for park in mountain.parks:
        if unknown := _snow_stations(park.snow) - set(stations):
            raise ShapeError(f"{where}: {park.key}'s snow names unknown stations {unknown}")


def _snow_stations(snow: BaseSnow) -> set[str]:
    match snow:
        case Estimate():
            return {term.station for part in snow.parts for f in part for term in f.terms}
        case MeasuredAtBase() | NearestStation():
            return {snow.station}
        case NoSnowNumber():
            return set()
