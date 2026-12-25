# Ruff, mypy and VS Code

Read when: you change lint, type-check or editor settings, or a check rejects your code.
Last verified: 2026-12-25, 35d6374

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
  - `python.analysis.extraPaths: ["src"]` puts `src/` on Pylance's import path, mirroring pytest's `pythonpath`.
  - `python.testing.pytestEnabled: true` (and unittest off) puts the pytest suite in the Test Explorer, using the `[tool.pytest.ini_options]` config.
  - For Python files the formatter is Ruff, with `formatOnSave`. `codeActionsOnSave` runs `source.fixAll.ruff` and `source.organizeImports.ruff` set to `"explicit"`, i.e. on a manual save, not on auto-save.
  - `ruff.importStrategy` and `mypy-type-checker.importStrategy` are both `fromEnvironment`, so the extensions use the Ruff and mypy installed in the selected interpreter (`.venv`), the same versions `build.sh` uses. Without it the Ruff extension uses its bundled Ruff, which can format differently from `ruff format --check`.

## Gotchas

- **Most VS Code tasks assume `.venv` already exists.** On a fresh clone, run the default build task (`./build.sh`) or `./run.sh` once first; both create `.venv`.
- **The VS Code tasks and `defaultInterpreterPath` use POSIX venv paths** (`.venv/bin/...`), so they won't work from plain Windows cmd/PowerShell without edits. `run.sh` and `build.sh` require Bash (WSL or Git Bash on Windows) and do handle the `Scripts/python.exe` layout.
