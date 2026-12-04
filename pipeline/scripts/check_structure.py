"""Structure checks Ruff has no rule for. Exits 1 naming every file that fails.

- A module over 300 lines of code (blank and comment lines not counted).
- A test that checks nothing: no assert, pytest.raises or pytest.warns.
- A test that asserts inside an if, loop, try or match, where the assert can
  be skipped without the test noticing.

forecast.py and update.py are skipped: they moved unchanged from the artifact
and are refactored under golden-output tests later (see pyproject.toml).
"""

import ast
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKED_DIRS = ("src", "tests", "scripts")
MOVED_UNCHANGED = frozenset(
    {
        ROOT / "src" / "pipeline" / "forecast.py",
        ROOT / "src" / "pipeline" / "update.py",
    }
)
MAX_CODE_LINES = 300
TEST_PREFIX = "test_"
CHECKING_CALLS = frozenset({"raises", "warns"})
SKIPPABLE = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.TryStar, ast.Match)

log = logging.getLogger("check_structure")


def code_lines(source: str) -> int:
    return sum(
        1 for line in source.splitlines() if line.strip() and not line.strip().startswith("#")
    )


def checks_something(test: ast.FunctionDef) -> bool:
    for node in ast.walk(test):
        if isinstance(node, ast.Assert):
            return True
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in CHECKING_CALLS
        ):
            return True
    return False


def skippable_asserts(test: ast.FunctionDef) -> list[int]:
    lines: list[int] = []
    for block in ast.walk(test):
        if isinstance(block, SKIPPABLE):
            lines.extend(node.lineno for node in ast.walk(block) if isinstance(node, ast.Assert))
    return sorted(set(lines))


def problems_in_tests(path: Path, tree: ast.Module) -> list[str]:
    problems: list[str] = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or not node.name.startswith(TEST_PREFIX):
            continue
        if not checks_something(node):
            problems.append(f"{path}:{node.lineno} {node.name} checks nothing")
        problems.extend(
            f"{path}:{line} {node.name} asserts inside an if, loop, try or match"
            for line in skippable_asserts(node)
        )
    return problems


def file_problems(path: Path) -> list[str]:
    source = path.read_text(encoding="utf-8")
    problems: list[str] = []
    lines = code_lines(source)
    if lines > MAX_CODE_LINES:
        problems.append(f"{path}: {lines} lines of code, more than {MAX_CODE_LINES}")
    if path.name.startswith(TEST_PREFIX):
        problems.extend(problems_in_tests(path, ast.parse(source, filename=str(path))))
    return problems


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    paths = sorted(
        path
        for folder in CHECKED_DIRS
        for path in (ROOT / folder).rglob("*.py")
        if path not in MOVED_UNCHANGED
    )
    problems = [problem for path in paths for problem in file_problems(path)]
    for problem in problems:
        log.error("%s", problem)
    if problems:
        return 1
    log.info("Structure checks passed on %d files", len(paths))
    return 0


if __name__ == "__main__":
    sys.exit(main())
