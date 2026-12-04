## 3.6 Python: data pipeline scripts (MSH Weather)

Drafted 2026-12-03 for MSH Weather: three to five scripts (numpy, pygrib, beautifulsoup4, the anthropic SDK) that run on GitHub Actions `ubuntu-latest` and on this Mac, with Python 3.12, in a repo whose site is Node and Astro. Part 2's ideas carry over; its tools do not. Versions checked 2026-12-03 on PyPI and each tool's docs: uv 0.13.12 (Homebrew's 0.13.1 on this Mac is enough), Ruff 0.17.6, basedpyright 1.40.2, pytest 9.2.0, coverage 7.18.0. Every tool is a dev dependency in the lockfile and runs through `uv run`, so nothing is installed globally. The config below was run on a scratch project before it was written down.

### Layout (the 2.1 split)

- **Python lives in `pipeline/`** with its own `pyproject.toml`, `uv.lock` and `.python-version` (`3.12`). The Node tools never walk `.venv`; Ruff and pytest never walk `node_modules`.
- **One package, `pipeline/src/<name>/`,** built with `uv_build`. Each script is a module with a `main()` listed in `[project.scripts]`, so Actions and this Mac run the same command (`uv run --locked fetch-forecast`). Code that computes reads no file, network or clock; `main` does the I/O and passes data in.
- **One module per outside system:** `grib.py` alone imports pygrib, `scrape.py` alone bs4, `llm.py` alone anthropic (and takes the client as an argument, so tests pass a fake). Ruff enforces it (below).

### Type checking (the 2.2 equivalent): basedpyright, `typeCheckingMode = "all"`

- **Why not ty:** ty 1.1.0 is stable and the fastest, but has no rule for missing annotations or for `Any` leaking in from untyped code, which is the `noImplicitAny` hole. Revisit when it gains one.
- **Why not mypy:** 2.4 with `--strict` and its optional codes comes close, but `Any` from `json.loads` or an untyped library passes unless `disallow_any_expr` is on, which is coarse.
- **What `all` gives:** every rule as an error and `failOnWarnings`. `reportAny` stops `Any` at the boundary (a `json.loads` result must be narrowed before use), `reportUnnecessaryComparison` is no-unnecessary-condition, `reportImplicitOverride` is noImplicitOverride, `reportMatchNotExhaustive` is the exhaustiveness check, and `reportPossiblyUnbound`, `reportUnusedCallResult` and `reportUnusedCoroutine` are on. `# type: ignore` does nothing; the only escape is `# pyright: ignore[rule]`, and `reportIgnoreCommentWithoutRule` makes it name the rule. Its wheel brings its own Node. numpy's types raised nothing on the trial.
- **pygrib is untyped** (no `py.typed` or `.pyi` in 2.1.8, no `types-pygrib`). `reportMissingTypeStubs` fails until `pipeline/typings/pygrib/__init__.pyi` (basedpyright's default `stubPath`) declares the calls `grib.py` uses, and only those.

### Ruff lint (the 2.3 equivalent)

`select = ["ALL"]`, every stable rule. Safe because the lockfile pins Ruff, so new rules arrive only with an upgrade Peter chooses. Preview rules only by exact code (`explicit-preview-rules`).

- **Complexity ceilings,** Part 2's numbers: complexity 10 (`C901`), 4 arguments (`PLR0913`, `PLR0917`), 10 branches (`PLR0912`), 40 statements (`PLR0915`, standing in for function length: Ruff counts statements, not lines), 6 returns (`PLR0911`), 15 locals and nesting 3 (`PLR0914`, `PLR1702`, both preview). Ruff has no module length rule, so `scripts/check_structure.py` fails a file over 300 lines of code.
- **Fail loudly:** `E722` bare except, `BLE001` blind except, `S110`/`S112` except-pass and except-continue, `TRY203` useless try-except, `B904` raise without `from` inside except. `contextlib.suppress` is banned (below), and `SIM105`, which recommends it, is off.
- **No print:** `T201`, `T203`. `T201` flags `print(..., file=sys.stderr)` too (checked in Ruff's source), so output goes through `logging`, which writes to stderr, the Actions log included. That is Part 2's "warn and error only".
- **No TODO, FIXME, XXX, HACK:** `FIX001` to `FIX004`.
- **Suppressions stay honest:** `PGH003` blanket type ignore, `PGH004` blanket noqa, `RUF100` unused noqa.
- **Boundary rules:** `TID251` banned-api on `pygrib`, `bs4` and `anthropic`, lifted by `per-file-ignores` for each one's single module; `ban-relative-imports = "all"`.
- **Test integrity:** banned-api also refuses `pytest.mark.skip`, `skipif`, `xfail`, `pytest.skip`, `pytest.xfail`, `pytest.importorskip` and unittest's `skip`, `skipIf`, `skipUnless`, `expectedFailure` (checked: it flags attribute use, not only imports). `ERA001` catches commented-out tests. `check_structure.py` fails a test with no `assert`, `pytest.raises` or `pytest.warns`, and one that asserts inside an `if`, loop, `try` or `match`.
- **Off, with the reason in the config:** `D` (docstrings; Part 2 does not require them), `TD` (duplicates `FIX`), `CPY` (copyright header), `COM812` (fights the formatter, per Ruff's docs), `TRY003`, `EM101`, `EM102` (where a message string sits; style, not safety). In tests only: `S101`, `PLR2004`.

### Formatting (the 2.4 equivalent)

`ruff format`, line length 100 to match Prettier, double quotes. Checked with `ruff format --check`.

### Tests and coverage (the 2.5 equivalent)

- **pytest 9's native `[tool.pytest]` table:** `strict = true` (strict config, markers, xfail and parametrization ids), `filterwarnings = ["error"]`, `empty_parameter_set_mark = "fail_at_collect"`, `testpaths = ["tests"]`.
- **Focused tests:** pytest has no `.only`. A run is narrowed through config (`-k` or `--deselect` in `addopts`, `testpaths`) or `conftest.py` (`collect_ignore`, `pytest_collection_modifyitems`), so both are gate files, and verify passes pytest no path.
- **Coverage** with `coverage run -m pytest` (no pytest-cov): `branch = true`, which counts branches in the total, and `fail_under = 90`. `exclude_lines` is set, which replaces the default list, so `# pragma: no cover` no longer excludes anything (checked).
- **Tests never touch the network or Claude:** GRIB, HTML and API response samples live in `tests/fixtures/`.

### The verify command (the 2.6 equivalent): `pipeline/scripts/check.sh`

`set -eu`, `export UV_LOCKED=1` (every uv command refuses a stale lockfile), each stage's name printed: `uv lock --check`, `uv sync`, `ruff format --check`, `ruff check`, `basedpyright`, `check_structure.py`, `coverage run -m pytest`, `coverage report`. The root `package.json` gains `"verify:pipeline": "sh pipeline/scripts/check.sh"`, and `verify` ends with `&& npm run verify:pipeline`, so one command still decides whether work is finished.

### Pre-commit, through the existing husky and lint-staged

`"pipeline/**/*.py": ["uv run --project pipeline --locked ruff check --fix", "uv run --project pipeline --locked ruff format"]` in `lint-staged`. Ruff finds `pipeline/pyproject.toml` from each file's path (checked from the repo root). The pre-commit framework is left out: a second hook manager beside husky, with its own tool environments outside the lockfile.

### Dependencies

`uv.lock` is universal and holds a sha256 for every wheel and sdist (checked), so `uv sync --locked` installs exactly what was locked on both platforms; pip-compile is not needed. `requires-python = "==3.12.*"`, `[tool.uv] required-version`, dev tools pinned with `==`. pygrib 2.1.8's wheels bundle eccodes (the library and its definitions) for macOS 15+ arm64 and x86_64 and manylinux2014 x86_64 and aarch64, CPython 3.10 to 3.14, and pull in pyproj. It imported on this Mac with no Homebrew eccodes.

### GitHub Actions

The exception to 2.7: the workflow runs the pipeline on a schedule; it runs no checks. `astral-sh/setup-uv` pinned to a commit SHA with the version in a comment, as its README shows (`36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2`), and `actions/checkout` the same way. Steps: `uv sync --locked --no-dev`, then `uv run --locked --no-dev <script>`, the API key from a repository secret.

### Agent guards (the 2.9 equivalent)

The same hooks, with these gate files: `pipeline/pyproject.toml`, `pipeline/uv.lock`, `pipeline/.python-version`, `pipeline/scripts/check.sh`, `pipeline/scripts/check_structure.py`, `pipeline/tests/conftest.py`, plus Part 2's `package.json`, `.husky/pre-commit`, `.claude/settings.json` and `.claude/hooks/`. The Bash guard treats `uv add`, `uv remove`, `uv lock --upgrade` or `-P`, and `uv pip` as dependency changes. The PostToolUse hook runs `uv run --project pipeline --locked ruff format` on a written `.py` file. Every config lives in `pyproject.toml`, under one header:

```toml
# GATE FILE. Every check on the pipeline is configured here: the type checker
# (basedpyright), the linter and formatter (Ruff), the test runner (pytest),
# the coverage floor, and the dependencies uv locks. A rule turned off, a
# threshold lowered, a test path narrowed or an exclusion added here fails
# silently: the checks still pass, they just check less.
#
# Writes here are blocked by a PreToolUse hook in .claude/settings.json.
# Changing a rule is allowed. Changing one to make an error go away is not.
# Say what you were about to change and why, and let Peter decide.
```

### Editor and spelling

`.vscode/extensions.json` adds `charliermarsh.ruff` and `detachhead.basedpyright` (which turns Pylance off itself). The repo's cspell, if it has one, adds `pipeline/**/*.py` to its globs.
