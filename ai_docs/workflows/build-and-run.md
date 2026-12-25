# Build and run

Read when: you run or change `build.sh` or `run.sh`, or setup fails.
Last verified: 2026-12-25, 35d6374

### Python version

- 3.11 is the floor everywhere: `requires-python`, `MIN_PYTHON="3.11"` in `build.sh`, and `MIN_PYTHON_MAJOR=3`/`MIN_PYTHON_MINOR=11` in `run.sh`. The reason given in both scripts is that `run.sh` reads `pyproject.toml` with the standard-library `tomllib`, which arrived in 3.11.
- Both scripts check the version twice: first for the interpreter found on `PATH` (`python3`, then `python`), then for `.venv`'s own Python. A `.venv` that is broken or too old is an error ("Delete it and re-run"); it is not rebuilt automatically.
- OpenCV 5.x changed `HoughLinesP`'s output shape from `(N, 1, 4)` to `(N, 4)`; `detect_hough_lines` normalizes both, so line detection works with OpenCV 4 and 5 (see [line-detection](../pipeline/line-detection.md)). Expected numbers of a full run: [results](../pipeline/results.md).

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

All tools run as `"$VENV_PYTHON" -m <tool>`, so no venv activation is needed. It checks the Markdown files too. The workspace-level `build-all.sh` one folder up (outside this repo) also invokes it.

### Editable install

`pip install -e '.[dev]'` (quote it in zsh) builds through the declared `setuptools.build_meta` backend (`setuptools>=61`, fetched into pip's isolated build environment). Setuptools auto-discovers `src/` and leaves a git-ignored `src/tool_chip_contact_length.egg-info/`. Nothing imports the project as a package; the install exists to pull in the deps and dev tools.

### pytest

Run from the repo root: `./build.sh`, `.venv/bin/python -m pytest`, or `pytest` in an activated venv. `pythonpath = ["src"]` puts `src/` on `sys.path`, so the flat modules import as `import hough_lines` without installing the project. `testpaths = ["tests"]` limits collection to `tests/`. No other pytest options or plugins are configured.

## Without the script

1. Create and activate a virtual environment (`python3 -m venv .venv && source .venv/bin/activate`), then `pip install -e .` (or `pip install opencv-python numpy`). Installing into a package-managed system Python may be refused (PEP 668).
2. Run `python src/main.py`, or `python main.py` from inside `src/`. Either works from any working directory: Python puts the script's own folder (`src/`) on `sys.path`, which is what lets the modules import each other as top-level names, and every data path is anchored on `__file__`. What does *not* work is importing the modules without `src/` on `sys.path`, e.g. `python -m src.main`. Tests get it via pytest's `pythonpath`.

Either way, put the `.bmp` frames in `Input/Complete_Dataset/` first. A fresh clone has only the zip, so extract it in place (`cd Input && unzip Complete_Dataset.zip`). Files are processed in sorted name order. The two `Output/` image folders are created automatically when `folder_loop` is imported, and `Logs/` by `configure_logging()` (and by `run.sh`). Each run creates new timestamped log files and rewrites `Output/results.csv`; earlier images with the same name are overwritten, but images from frames that no longer produce one are not deleted.

## Gotchas

- **Git-ignored:** `.venv`, `Input/`, `Logs/*.log`, `Output/folder_hough_results/*.bmp`, `Output/folder_plot_results/*.png`, `Output/results.csv`, `*.egg-info/`, `.ruff_cache/`, `.mypy_cache/`, `.pytest_cache/` and `.DS_Store`. `Input/Complete_Dataset.zip` (~100 MB, 404 frames) and `Input/uncompress_here` are force-added despite the `Input/` rule, so a clone has the zip but not the extracted `Complete_Dataset/` folder. `Logs/.gitkeep` keeps the empty `Logs/` folder in git.
- **Two independent install paths, both driven by `pyproject.toml`:**
  - `run.sh` installs runtime deps only, and only the missing ones.
  - `pip install -e '.[dev]'`, run by `build.sh` and the VS Code task, installs everything every time.
- **`run.sh`'s check is presence-only.** `pip show` succeeds for any installed version, so an existing `numpy` older than the `>=2.5.5` floor is reported `[OK]` and not upgraded. Run `./build.sh` (or `pip install -e .`) to enforce the floors.
- **The modules in `src/` import each other as top-level names** (`import folder_loop`), so `src/` must be on `sys.path`. Running the script (`python src/main.py`, from any cwd) puts it there automatically, and data paths come from `__file__`, so cwd doesn't matter. `run.sh`'s `cd src` and `launch.json`'s `cwd: src` are therefore not required. Pytest needs `pythonpath = ["src"]` because it doesn't run a script. `python -m src.main` does not work, since `src` is not a package.
- **Importing modules has one side effect:** importing `folder_loop` (directly, or via `hough_lines`/`plot`/`process_image`) creates `Output/folder_hough_results/` and `Output/folder_plot_results/`. `Output/results.csv` is written only by `process_folder`; `tests/test_folder_loop.py` points it at `tmp_path`. Logging is *not* configured on import, so tests don't create log files.
- **Docs are part of the build.** Ruff's formatter picks up every `*.md` file, so a Python-fenced code block in a doc that isn't Ruff-formatted fails `./build.sh` stage 3. The docs here use unlabeled fences for pseudo-code, which Ruff leaves alone.
- **No git hooks or CI:** the checks run only when invoked by hand, through `build.sh`, or through the VS Code tasks. VS Code also formats and fixes files on save.
- **Use the venv's Python, not the system `python3`.** The system interpreter usually lacks the deps, and package-managed Pythons such as Homebrew's refuse a global `pip install` (PEP 668).
