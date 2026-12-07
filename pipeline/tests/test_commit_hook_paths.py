"""The commit hook runs Ruff on each staged Python file by absolute path.

Holds a bug seen on 2026-12-03: commits that included forecast.py and update.py
failed with hundreds of lint errors. Ruff checks a file named on the command
line even when the config excludes it (fixed by force-exclude), and it ignores
that exclusion unless it runs from this folder, which the hook's commands in
package.json must do (`uv run --directory pipeline`). Those two files were then
excluded as moved from the artifact (ADR-0009); plan 08 brought them under the
strict checks, and the hook must still pass every staged file. The test reads
the hook's commands from package.json and
runs them on copies, so a failure can't touch the real files.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline.json_shape import as_list, as_object, as_str, field, read_json

PIPELINE = Path(__file__).resolve().parent.parent
PACKAGE_JSON = PIPELINE.parent / "package.json"
HOOK_KEY = "lint-staged"
PYTHON_FILES = "pipeline/**/*.py"
# How the hook must start each Python command: from this folder, so Ruff
# reads pyproject.toml's exclusions.
RUNS_HERE = "uv run --directory pipeline --locked ruff "
CONFIG = "pyproject.toml"
MOVED_UNCHANGED = ("src/pipeline/forecast.py", "src/pipeline/update.py")
# The package marker, so Ruff sees the copies inside a package, as in the repo.
PACKAGE_INIT = "src/pipeline/__init__.py"
# Ruff from this environment, the one `uv run` gives the hook.
RUFF = Path(sys.executable).parent / "ruff"


def hook_commands() -> list[str]:
    package = as_object(read_json(PACKAGE_JSON), "package.json")
    tasks = as_object(field(package, HOOK_KEY, "package.json"), HOOK_KEY)
    commands = as_list(field(tasks, PYTHON_FILES, HOOK_KEY), PYTHON_FILES)
    return [as_str(command, PYTHON_FILES) for command in commands]


def copy_into(folder: Path) -> None:
    for name in (CONFIG, PACKAGE_INIT, *MOVED_UNCHANGED):
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        _ = shutil.copyfile(PIPELINE / name, target)


def test_the_hook_runs_ruff_from_the_pipeline_folder() -> None:
    commands = hook_commands()
    assert commands
    assert all(command.startswith(RUNS_HERE) for command in commands), commands


@pytest.mark.parametrize("command", hook_commands())
def test_the_commit_hook_leaves_the_moved_scripts_alone(command: str, tmp_path: Path) -> None:
    copy_into(tmp_path)
    ruff_args = command.removeprefix(RUNS_HERE).split()
    paths = [str(tmp_path / name) for name in MOVED_UNCHANGED]
    result = subprocess.run(  # noqa: S603 (ruff's own binary, the hook's arguments)
        [RUFF, *ruff_args, *paths],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    copies = {name: (tmp_path / name).read_bytes() for name in MOVED_UNCHANGED}
    originals = {name: (PIPELINE / name).read_bytes() for name in MOVED_UNCHANGED}
    assert copies == originals
