# Dev Environment & Run Setup

## What it is

How the project's dependencies, the two Bash scripts (`run.sh` to run, `build.sh` to check), the code-quality tools (Ruff, mypy, pytest) and the VS Code config fit together. This is the "getting it running" concept, as opposed to the image-processing pipeline itself.

## Key files / paths

- `pyproject.toml`: PEP 621 manifest. The app runs as scripts, not as an installed package; the `[build-system]` table (setuptools, `setuptools.build_meta`) exists only so `pip install -e '.[dev]'` can install the dependencies the standard way.
  - `requires-python = ">=3.11"`.
  - Runtime deps: `opencv-python>=5.1.0.95`, `numpy>=2.5.5`.
  - `dev` extra: `pytest>=9.2.0`, `ruff>=0.17.7`, `mypy>=2.4.1`.
  - Tool config: `[tool.pytest.ini_options]` (`pythonpath = ["src"]`, `testpaths = ["tests"]`), `[tool.ruff]` (`src = ["src"]`), `[tool.ruff.lint]`, `[tool.ruff.lint.pydocstyle]`, `[tool.ruff.lint.per-file-ignores]`, `[tool.mypy]` (`files = ["src"]`, `strict = true`).
- `run.sh`: setup and run script (Bash, `set -eu`).
- `build.sh`: dev checks (Bash, `set -euo pipefail`). Sets up `.venv`, then runs Ruff, mypy, pytest.
- `src/main.py`: the entry point that both `run.sh` and the VS Code debug config execute, with cwd `src/`.
- `src/logging_config.py`: `configure_logging()`, called once by `main()`. See [index.md → Logging](index.md#logging).
- `tests/`: 31 pytest unit tests in 8 files. See [index.md → Test suite](index.md#test-suite) and [known_gaps.md](known_gaps.md).
- `.vscode/launch.json`: one F5 debug config, `Python Debugger: main.py`.
- `.vscode/tasks.json`: six tasks (see below); the default build task runs `./build.sh`.
- `.vscode/settings.json`: interpreter, import paths, pytest Test Explorer, Ruff on save, Ruff and mypy extension settings.
- `.vscode/extensions.json`: recommends `ms-python.python`, `ms-python.debugpy`, `charliermarsh.ruff` and `ms-python.mypy-type-checker`.
- `.gitignore`: ignores `.venv`, `Input/`, `Logs/*.log`, `Output/folder_hough_results/*.bmp`, `Output/folder_plot_results/*.png`, `Output/results.csv`, `*.egg-info/`, `.ruff_cache/`, `.mypy_cache/`, `.pytest_cache/` and `.DS_Store`. `Input/Complete_Dataset.zip` (~100 MB, 404 frames) and `Input/uncompress_here` are force-added despite the `Input/` rule, so a clone has the zip but not the extracted `Complete_Dataset/` folder. `Logs/.gitkeep` keeps the empty `Logs/` folder in git.

## How it works

### Python version

- 3.11 is the floor everywhere: `requires-python`, `MIN_PYTHON="3.11"` in `build.sh`, and `MIN_PYTHON_MAJOR=3`/`MIN_PYTHON_MINOR=11` in `run.sh`. The reason given in both scripts is that `run.sh` reads `pyproject.toml` with the standard-library `tomllib`, which arrived in 3.11.
- Both scripts check the version twice: first for the interpreter found on `PATH` (`python3`, then `python`), then for `.venv`'s own Python. A `.venv` that is broken or too old is an error ("Delete it and re-run"); it is not rebuilt automatically.
- Installed versions as of 2026-12-19: Python 3.14.11, numpy 2.5.5, OpenCV 5.1.0, pytest 9.2.0, ruff 0.17.7, mypy 2.4.1. `./build.sh` passes with them. OpenCV 5.x changed `HoughLinesP`'s output shape from `(N, 1, 4)` to `(N, 4)`; `detect_hough_lines` normalizes both, so line detection works with OpenCV 4 and 5 (see [index.md step 9](index.md#9-hough-line-detection-and-measurement-hough_linespy)). A full run of the 404-frame dataset with OpenCV 5.1.0 exits 0 and writes 302 result images, 404 plots and 404 rows to `Output/results.csv` (`ok` = 302, `suspect` = 5, `no_vertical_line` = 94, `no_horizontal_line` = 3).

### `run.sh`: the primary entry point

1. **Setup.** Resolves `SCRIPT_DIR`, so it works from any cwd. Runs `mkdir -p Logs` and opens `Logs/run_<YYYY-MM-DD_HH-MM-SS>.log`. Every `log` line goes to the console *and* that file (`tee -a`).
2. **Interpreter.** Finds `python3` or `python` and logs OS/arch (`uname`), interpreter path, implementation and full version, then enforces 3.11+. Creates `.venv` with it if missing (failure → see run log). From then on it uses `.venv/bin/python`, or `.venv/Scripts/python.exe` under Git Bash on Windows. It checks that `pip --version` works and suggests `ensurepip` if not.
3. **Dependency check.** Loads `[project.dependencies]` via an inline `tomllib` snippet, one spec per line. For each spec, `sed` strips everything from the first `<>=!~;[` to get the bare package name. Then `pip show <name>`: found → `[OK]` with installed version and location; not found → `[MISSING]`. Missing specs are installed with their full version spec (`pip install "numpy>=2.5.5"`), with pip's output going only to the run log, and the new versions are logged as `[INSTALLED]`. It installs runtime deps only, never the `dev` extra.
4. **Run.** Creates a marker temp file `Logs/.output_marker.XXXXXX`, then `cd src && "$PYTHON_BIN" main.py 2>&1 | tee -a run.log`. It uses `set +e` and `${PIPESTATUS[0]}` to capture the app's exit code through the pipe.
5. **Summary.** Input count is `find Input/Complete_Dataset -maxdepth 1 -type f -iname "*.bmp"`, which is case-insensitive, unlike the app. Result and plot counts are files in the two `Output/` folders `-newer` than the marker, i.e. created by *this* run. It then logs the path of `Output/results.csv` (`Measurements table:`), which it doesn't count or check, then image-processing time and total script time (`1h 02m 03s` / `2m 03s` / `45s`) and the run-log path, then deletes the marker.
6. **Exit.** If the app's exit code is nonzero, it logs `ERROR: Application exited with status <n>` and exits with that code. Otherwise it logs success and `===== TCCL run script finished =====`.

### `main()` exit code

`main()` returns an exit code, passed to `sys.exit`: `0` on success, `1` if the batch itself failed (e.g. missing `Input/Complete_Dataset/`). A failure on a single image does not change it. `run.sh` passes it through.

### `build.sh`: the check entry point

It never runs `src/main.py` or touches the dataset. Its only option is `--skip-tests`; any other argument prints usage and exits 1. It prints five numbered stages and stops at the first failure:

1. `[1/5] Checking prerequisites`: finds `python3`/`python` and enforces 3.11+.
2. `[2/5] Installing dependencies into .venv`: creates `.venv` if missing, verifies its Python, then `pip install --quiet --disable-pip-version-check -e '.[dev]'`. This is the same install as the VS Code task, run on every build, so it is idempotent but not instant.
3. `[3/5] ... (Ruff)`: `ruff check .` then `ruff format --check .`. The check reports problems and never modifies files. `ruff check` lints the 17 `.py` files (and `pyproject.toml`). `ruff format` also includes the repo's Markdown files (`*.md`), where it checks Python code blocks.
4. `[4/5] Type-checking (mypy)`: bare `mypy`, which picks up `files = ["src"]` from config.
5. `[5/5] Running unit tests (pytest)`: `pytest`, or `Skipped (--skip-tests)`.

All tools run as `"$VENV_PYTHON" -m <tool>`, so no venv activation is needed. Last verified result (2026-12-19): Ruff "All checks passed!" with 28 files already formatted (17 `.py` + 11 `.md`), mypy "Success: no issues found in 9 source files", pytest 31 passed, "Build complete.", exit 0. The workspace-level `build-all.sh` one folder up (outside this repo) also invokes it.

### Editable install

`pip install -e '.[dev]'` (quote it in zsh) builds through the declared `setuptools.build_meta` backend (`setuptools>=61`, fetched into pip's isolated build environment). Before 2026-12-20 there was no `[build-system]` table and the install only worked through pip's legacy setuptools fallback. Setuptools auto-discovers `src/` and leaves a git-ignored `src/tool_chip_contact_length.egg-info/`. Nothing imports the project as a package; the install exists to pull in the deps and dev tools.

### pytest

Run from the repo root: `./build.sh`, `.venv/bin/python -m pytest`, or `pytest` in an activated venv. `pythonpath = ["src"]` puts `src/` on `sys.path`, so the flat modules import as `import hough_lines` without installing the project. `testpaths = ["tests"]` limits collection to `tests/`. No other pytest options or plugins are configured.

### Ruff

[Ruff](https://docs.astral.sh/ruff/) is both linter and formatter, replacing Black, isort, flake8 and pydocstyle. `src = ["src"]` makes the `src/` modules sort as first-party imports.

- **Enabled rule sets** (`select`): pycodestyle `E`/`W`, pyflakes `F`, isort `I`, pep8-naming `N`, pydocstyle `D` (`convention = "pep257"`), pyupgrade `UP`, bugbear `B`, simplify `SIM`, blind-except `BLE` (a broad `except Exception` must log a traceback or re-raise), logging-format `G` (lazy `%` args, no f-strings), pathlib `PTH`, bandit `S`, comprehensions `C4`, pie `PIE`, perflint `PERF`, NumPy `NPY`, pytest-style `PT`, return `RET`, unused-arguments `ARG`, pylint errors/warnings `PLE`/`PLW`, and Ruff's own `RUF`.
- **Per-file ignores:** `tests/*` skips `D` (no docstrings needed), `S101` (`assert`) and `ARG` (monkeypatched stand-ins ignore their args). `src/random_color.py` skips `S311` (non-cryptographic `random`).
- **Defaults:** no `line-length` or `target-version` is set. Line length is Ruff's default, 88, and the target version is inferred from `requires-python` (3.11), which is what `UP` modernizes toward.

### mypy

`strict = true`, `files = ["src"]`, so only `src/` is type-checked, not `tests/`. OpenCV's bundled stubs type most return values as a broad `MatLike`, so results are narrowed with `typing.cast` to `npt.NDArray[np.uint8]` (images) or `npt.NDArray[np.int32] | None` (`HoughLinesP`). `_run_step`'s `ParamSpec`/`Literal` typing lets mypy narrow each step's result after the `_STEP_FAILED` check.

### VS Code

- **`launch.json`:** `Python Debugger: main.py` (`type: debugpy`). Runs `${workspaceFolder}/src/main.py` with cwd `src/` in the integrated terminal, with `justMyCode: true` and no args. It has no pre- or post-debug task: F5 neither reinstalls dependencies nor wipes caches.
- **`tasks.json`:** every task runs from `${workspaceFolder}`. Like `build.sh`, the tool tasks call `.venv/bin/python -m <tool>` directly instead of activating the venv.

  | Task | Group | Command | Notes |
  |---|---|---|---|
  | `Build (build.sh)` | build (default, ⇧⌘B) | `./build.sh` | Same checks as the command line; creates `.venv` if missing |
  | `Install Python Dependencies` | build | `.venv/bin/python -m pip install -e .[dev]` | Same install as `build.sh` stage 2 |
  | `Lint & Format (ruff)` | build | `ruff check --fix .` then `ruff format .` | **Modifies files**, unlike `build.sh`'s `--check` |
  | `Type Check (mypy)` | build | `.venv/bin/python -m mypy` | Same as `build.sh` stage 4 |
  | `Run Tests (pytest)` | test (default) | `.venv/bin/python -m pytest` | Same as `build.sh` stage 5 |
  | `Clean Python Project` | none | `rm -rf .pytest_cache .mypy_cache .ruff_cache` | Leaves `__pycache__/`, `*.egg-info/`, `.venv`, `Output/`, `Logs/` |

- **`settings.json`:**
  - `python.defaultInterpreterPath` is `${workspaceFolder}/.venv/bin/python` and `python-envs.defaultEnvManager` is venv.
  - `python.analysis.extraPaths: ["src"]` puts `src/` on Pylance's import path, mirroring pytest's `pythonpath`. Return-type and variable-type inlay hints are on.
  - `python.testing.pytestEnabled: true` (and unittest off) puts the pytest suite in the Test Explorer, using the `[tool.pytest.ini_options]` config.
  - For Python files the formatter is Ruff, with `formatOnSave`. `codeActionsOnSave` runs `source.fixAll.ruff` and `source.organizeImports.ruff` set to `"explicit"`, i.e. on a manual save, not on auto-save.
  - `ruff.importStrategy` and `mypy-type-checker.importStrategy` are both `fromEnvironment`, so the extensions use the Ruff and mypy installed in the selected interpreter (`.venv`), the same versions `build.sh` uses. Without it the Ruff extension uses its bundled Ruff, which can format differently from `ruff format --check`.

## Gotchas / conventions

- **Two independent install paths, both driven by `pyproject.toml`:**
  - `run.sh` installs runtime deps only, and only the missing ones.
  - `pip install -e '.[dev]'`, run by `build.sh` and the VS Code task, installs everything every time.
- **`run.sh`'s check is presence-only.** `pip show` succeeds for any installed version, so an existing `numpy` older than the `>=2.5.5` floor is reported `[OK]` and not upgraded. Run `./build.sh` (or `pip install -e .`) to enforce the floors.
- **Most VS Code tasks assume `.venv` already exists.** On a fresh clone, run the default build task (`./build.sh`) or `./run.sh` once first; both create `.venv`.
- **The VS Code tasks and `defaultInterpreterPath` use POSIX venv paths** (`.venv/bin/...`), so they won't work from plain Windows cmd/PowerShell without edits. `run.sh` and `build.sh` require Bash (WSL or Git Bash on Windows) and do handle the `Scripts/python.exe` layout.
- **The modules in `src/` import each other as top-level names** (`import folder_loop`), so `src/` must be on `sys.path`. Running the script (`python src/main.py`, from any cwd) puts it there automatically, and data paths come from `__file__`, so cwd doesn't matter. `run.sh`'s `cd src` and `launch.json`'s `cwd: src` are therefore not required. Pytest needs `pythonpath = ["src"]` because it doesn't run a script. `python -m src.main` does not work, since `src` is not a package.
- **Importing modules has one side effect:** importing `folder_loop` (directly, or via `hough_lines`/`plot`/`process_image`) creates `Output/folder_hough_results/` and `Output/folder_plot_results/`. `Output/results.csv` is written only by `process_folder`; `tests/test_folder_loop.py` points it at `tmp_path`. Logging is *not* configured on import, so tests don't create log files.
- **Docs are part of the build.** Ruff's formatter picks up every `*.md` file, so a Python-fenced code block in a doc that isn't Ruff-formatted fails `./build.sh` stage 3. The docs here use unlabeled fences for pseudo-code, which Ruff leaves alone.
- **No git hooks or CI:** the checks run only when invoked by hand, through `build.sh`, or through the VS Code tasks. VS Code also formats and fixes files on save.
- **Use the venv's Python, not the system `python3`.** The system interpreter usually lacks the deps, and package-managed Pythons such as Homebrew's refuse a global `pip install` (PEP 668).
