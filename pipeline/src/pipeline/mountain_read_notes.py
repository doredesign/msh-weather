"""Read a mountain's written sources and its ground (plan 08), for mountain_read.py."""

from pipeline.json_shape import JsonObject, ShapeError, as_list, as_str, field
from pipeline.mountain import (
    Ground,
    HeaderView,
    LatLon,
    Mountain,
    NoteFor,
    NoteSource,
    SourceKind,
    TextWindow,
)
from pipeline.mountain_fields import (
    Key,
    int_at,
    number_at,
    object_at,
    one_of,
    optional_str_at,
    str_at,
)


def window_at(container: JsonObject, where: str) -> TextWindow | None:
    if field(container, Key.WINDOW, where) is None:
        return None
    value = object_at(container, Key.WINDOW, where)
    at = f"{where}.{Key.WINDOW}"
    ends = as_list(field(value, Key.ENDS, at), f"{at}.{Key.ENDS}")
    if not ends:
        raise ShapeError(f"{at}.{Key.ENDS}: a window needs at least one end")
    return TextWindow(
        start=str_at(value, Key.START, at),
        ends=tuple(as_str(end, f"{at}.{Key.ENDS}[{index}]") for index, end in enumerate(ends)),
    )


def note_source_from(value: JsonObject, where: str) -> NoteSource:
    return NoteSource(
        key=str_at(value, Key.KEY, where),
        source=str_at(value, Key.SOURCE, where),
        who=optional_str_at(value, Key.WHO, where),
        fetch_url=str_at(value, Key.FETCH_URL, where),
        link_prefix=str_at(value, Key.LINK_PREFIX, where),
        note_for=str_at(value, Key.NOTE_FOR, where),
        kind=one_of(SourceKind, str_at(value, Key.KIND, where), f"{where}.{Key.KIND}"),
        brief=str_at(value, Key.BRIEF, where),
        max_chars=int_at(value, Key.MAX_CHARS, where),
        window=window_at(value, where),
    )


def lat_lon_from(value: JsonObject, where: str) -> LatLon:
    return LatLon(lat=number_at(value, Key.LAT, where), lon=number_at(value, Key.LON, where))


def ground_from(value: JsonObject, where: str) -> Ground:
    view = object_at(value, Key.VIEW, where)
    view_where = f"{where}.{Key.VIEW}"
    ground = Ground(
        center=lat_lon_from(object_at(value, Key.CENTER, where), f"{where}.{Key.CENTER}"),
        grid_half_m=number_at(value, Key.GRID_HALF_M, where),
        radius_m=number_at(value, Key.RADIUS_M, where),
        view=HeaderView(
            viewpoint=lat_lon_from(
                object_at(view, Key.VIEWPOINT, view_where), f"{view_where}.{Key.VIEWPOINT}"
            ),
            eye_m=number_at(view, Key.EYE_M, view_where),
            half_width_deg=number_at(view, Key.HALF_WIDTH_DEG, view_where),
        ),
    )
    if not 0 < ground.radius_m <= ground.grid_half_m:
        radius = f"the views' {Key.RADIUS_M} must be above 0"
        grid = f"within the grid's {Key.GRID_HALF_M}"
        got = f"got {ground.radius_m} and {ground.grid_half_m}"
        raise ShapeError(f"{where}: {radius} and {grid}, {got}")
    return ground


def check_notes(mountain: Mountain, where: str) -> None:
    """Each source has its own key, and its note goes to a sno-park or the forecasters."""
    keys = [source.key for source in mountain.notes]
    if len(set(keys)) != len(keys):
        raise ShapeError(f"{where}: written source keys repeat: {keys}")
    parks = [park.key for park in mountain.parks]
    if NoteFor.FORECASTERS in parks:
        raise ShapeError(f"{where}: a sno-park may not be keyed {NoteFor.FORECASTERS!r}")
    allowed = [*parks, NoteFor.FORECASTERS]
    for source in mountain.notes:
        if source.note_for not in allowed:
            wrong = f"written source {source.key} is for {source.note_for!r}"
            raise ShapeError(f"{where}: {wrong}, not one of {allowed}")
