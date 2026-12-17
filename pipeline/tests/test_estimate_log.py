import copy
import gzip
import json
from pathlib import Path
from typing import cast

import pytest

from pipeline.estimate_log import add_entry, formula_stations, log_entry, main
from pipeline.mountain_read import config_path, read_mountain

GOLDEN_DATA = Path(__file__).parent / "fixtures" / "golden" / "data.json.gz"
GOLDEN_REFRESH = "2026-12-05T00:20:41+00:00"
ST_HELENS = read_mountain(config_path("mt-st-helens"))
EMPTY_LOG = '{"entries":[]}'

type Json = dict[str, object]


def golden_data() -> Json:
    with gzip.open(GOLDEN_DATA, "rt", encoding="utf-8") as file:
        return cast("Json", json.load(file))


def node(value: object, *path: str | int) -> Json:
    """The object at path, the same object (not a copy), so a test can change it."""
    current = value
    for step in path:
        if isinstance(step, int):
            current = cast("list[object]", current)[step]
        else:
            current = cast("Json", current)[step]
    if not isinstance(current, dict):
        raise TypeError(f"expected an object at {path}")
    return cast("Json", current)


def write_json(path: Path, value: object) -> Path:
    _ = path.write_text(json.dumps(value), encoding="utf-8")
    return path


def read_log(path: Path) -> Json:
    return cast("Json", json.loads(path.read_text(encoding="utf-8")))


def entries(path: Path) -> list[Json]:
    return cast("list[Json]", read_log(path)["entries"])


def run_log(tmp_path: Path, data: Json, log_text: str = EMPTY_LOG) -> tuple[int, Path]:
    data_path = write_json(tmp_path / "data.json", data)
    log_path = tmp_path / "estimate_log.json"
    _ = log_path.write_text(log_text, encoding="utf-8")
    return main([str(data_path), "--log", str(log_path)]), log_path


def test_marble_mountain_is_logged_from_the_golden_refresh(tmp_path: Path) -> None:
    status, log_path = run_log(tmp_path, golden_data())
    assert status == 0
    logged = entries(log_path)
    assert len(logged) == 1
    assert logged[0]["refresh_utc"] == GOLDEN_REFRESH
    marble = node(logged[0], "parks", "marble")
    assert marble["now"] == 1.7
    assert marble["err"] == 8
    assert marble["method"] == "June Lake + Pepper Creek"
    assert marble["verdict"] == "bare"
    assert marble["stations"] == {
        "jl": {"depth": 1.0, "time_utc": "2026-12-05 00:00Z"},
        "pc": {"depth": 1.0, "time_utc": "2026-12-04 23:00Z"},
    }
    assert "basis" not in marble


def test_the_projection_carries_the_forecast_it_ran_on(tmp_path: Path) -> None:
    _, log_path = run_log(tmp_path, golden_data())
    projection = cast("list[Json]", node(entries(log_path)[0], "parks", "marble")["projection"])
    assert len(projection) == 7
    assert projection[0] == {
        "date": "2026-12-04",
        "depth": 0.3,
        "low": 0.3,
        "high": 0.3,
        "snow_in": 0.0,
        "precip_in": 0.0,
        "tmean_f": 37.4,
    }
    assert projection[6] == {
        "date": "2026-12-10",
        "depth": 0.0,
        "low": 0.0,
        "high": 0.0,
        "snow_in": 1.0,
        "precip_in": 2.24,
        "tmean_f": 37.3,
    }


def test_every_station_is_logged_with_its_projection(tmp_path: Path) -> None:
    _, log_path = run_log(tmp_path, golden_data())
    stations = node(entries(log_path)[0], "stations")
    assert sorted(stations) == ["jl", "pc", "sc", "sl", "sm", "sw"]
    june_lake = node(stations, "jl")
    assert june_lake["depth"] == 1.0
    assert june_lake["time_utc"] == "2026-12-05 00:00Z"
    assert cast("list[object]", june_lake["projection"])[0] == ["2026-12-04", 0.2]
    assert cast("list[object]", june_lake["projection_range"])[6] == ["2026-12-10", 0.4, 0.4]
    assert "series" not in june_lake


def test_the_log_is_compact_and_has_no_season_series(tmp_path: Path) -> None:
    _, log_path = run_log(tmp_path, golden_data())
    text = log_path.read_text(encoding="utf-8")
    assert ", " not in text.replace("June Lake + Pepper Creek", "")
    assert '"series"' not in text
    assert len(text) < 8000


def test_a_rerun_of_the_same_refresh_replaces_its_entry(tmp_path: Path) -> None:
    data = golden_data()
    _, log_path = run_log(tmp_path, data)
    node(data, "parks", "marble")["now"] = 2.5
    data_path = write_json(tmp_path / "data.json", data)
    assert main([str(data_path), "--log", str(log_path)]) == 0
    logged = entries(log_path)
    assert len(logged) == 1
    assert node(logged[0], "parks", "marble")["now"] == 2.5


def test_entries_stay_in_refresh_order(tmp_path: Path) -> None:
    later: Json = {"refresh_utc": "2026-12-05T12:20:00+00:00", "parks": {}, "stations": {}}
    earlier: Json = {"refresh_utc": "2026-12-04T12:20:00+00:00", "parks": {}, "stations": {}}
    status, log_path = run_log(tmp_path, golden_data(), json.dumps({"entries": [later, earlier]}))
    assert status == 0
    refreshes = [entry["refresh_utc"] for entry in entries(log_path)]
    assert refreshes == [
        "2026-12-04T12:20:00+00:00",
        GOLDEN_REFRESH,
        "2026-12-05T12:20:00+00:00",
    ]


def test_a_missing_log_fails_and_is_not_started(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    data_path = write_json(tmp_path / "data.json", golden_data())
    log_path = tmp_path / "estimate_log.json"
    assert main([str(data_path), "--log", str(log_path)]) == 1
    assert not log_path.exists()
    assert f"Reading the estimate log {log_path}" in caplog.text


def test_an_unreadable_log_fails_and_is_left_as_it_was(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    status, log_path = run_log(tmp_path, golden_data(), '{"entries": [')
    assert status == 1
    assert log_path.read_text(encoding="utf-8") == '{"entries": ['
    assert "not valid JSON" in caplog.text


def test_a_log_of_the_wrong_shape_fails_naming_the_field(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    status, log_path = run_log(tmp_path, golden_data(), '{"forecasts": {}}')
    assert status == 1
    assert log_path.read_text(encoding="utf-8") == '{"forecasts": {}}'
    assert f"Adding to the estimate log {log_path}: estimate_log.json: missing entries" in (
        caplog.text
    )


def test_a_missing_data_file_fails(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    log_path = tmp_path / "estimate_log.json"
    _ = log_path.write_text(EMPTY_LOG, encoding="utf-8")
    missing = tmp_path / "data.json"
    assert main([str(missing), "--log", str(log_path)]) == 1
    assert log_path.read_text(encoding="utf-8") == EMPTY_LOG
    assert f"Reading this run's {missing}" in caplog.text


def test_a_data_file_of_the_wrong_shape_names_the_field(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    data = golden_data()
    del node(data, "parks", "marble")["verdict"]
    status, log_path = run_log(tmp_path, data)
    assert status == 1
    assert log_path.read_text(encoding="utf-8") == EMPTY_LOG
    assert "data.json parks.marble: missing verdict" in caplog.text


def test_the_basis_is_copied_when_data_json_has_one() -> None:
    data = golden_data()
    basis: Json = {"way": "reported", "reports": [{"source": "Forest Service", "depth_in": 8}]}
    node(data, "parks", "marble")["basis"] = copy.deepcopy(basis)
    entry = log_entry(data, ST_HELENS)
    assert node(entry, "parks", "marble")["basis"] == basis
    assert "basis" not in node(entry, "parks", "lonebutte")


def test_a_station_with_no_latest_logs_nulls() -> None:
    data = golden_data()
    node(data, "stations", "pc")["latest"] = None
    entry = log_entry(data, ST_HELENS)
    assert node(entry, "parks", "marble", "stations", "pc") == {"depth": None, "time_utc": None}
    assert node(entry, "stations", "pc")["depth"] is None


def test_a_park_with_no_estimate_logs_nulls_and_no_projection() -> None:
    data = golden_data()
    park = node(data, "parks", "marble")
    park.update(
        now=None, err=None, method=None, verdict="unknown", projection=[], projection_range=[]
    )
    marble = node(log_entry(data, ST_HELENS), "parks", "marble")
    assert (marble["now"], marble["err"], marble["method"]) == (None, None, None)
    assert marble["verdict"] == "unknown"
    assert marble["projection"] == []


def test_a_projection_day_with_no_range_logs_null_low_and_high() -> None:
    data = golden_data()
    node(data, "parks", "marble")["projection_range"] = []
    projection = cast(
        "list[Json]", node(log_entry(data, ST_HELENS), "parks", "marble")["projection"]
    )
    assert (projection[0]["low"], projection[0]["high"]) == (None, None)


def test_a_projection_day_with_no_forecast_day_fails() -> None:
    data = golden_data()
    days = cast("list[object]", node(data, "parks", "marble", "forecast")["days"])
    del days[0]
    with pytest.raises(ValueError, match=r"parks\.marble\.projection: 2026-12-04 has no forecast"):
        _ = log_entry(data, ST_HELENS)


def test_a_projection_row_of_the_wrong_width_fails() -> None:
    data = golden_data()
    node(data, "stations", "jl")["projection"] = [["2026-12-04", 0.2, 0.3]]
    with pytest.raises(ValueError, match=r"stations\.jl\.projection\[0\]: expected a date and 1"):
        _ = log_entry(data, ST_HELENS)


def test_formula_stations_are_named_once_in_order() -> None:
    marble, lone_butte = ST_HELENS.parks
    assert formula_stations(marble) == ("jl", "pc")
    assert formula_stations(lone_butte) == ("sm", "sl", "pc")


def test_add_entry_keeps_other_fields_of_the_log() -> None:
    entry: Json = {"refresh_utc": GOLDEN_REFRESH}
    assert add_entry({"about": "test", "entries": []}, entry) == {
        "about": "test",
        "entries": [entry],
    }
