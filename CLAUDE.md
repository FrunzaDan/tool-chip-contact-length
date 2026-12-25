# Tool-Chip Contact Length

A Python batch program (OpenCV, no machine learning) that measures the tool-chip contact length in high-speed camera frames of metal cutting. For
every `.bmp` in `Input/Complete_Dataset/` it finds the chip/workpiece edge and the tool edge, takes the vertical distance in pixels, and writes a row to
`Output/results.csv`, an annotated image and a diagnostic plot. Nine flat modules in `src/`, entry `src/main.py`.

Before non-trivial work, read `ai_docs/index.md`, then open only the docs that match the task.

## Commands (repo root)

| Task | Command |
|---|---|
| All checks (installs into `.venv`, Ruff, mypy, pytest) | `./build.sh` (`--skip-tests`) |
| Tests | `.venv/bin/python -m pytest` |
| Lint, format check, types | `.venv/bin/python -m ruff check .`, `.venv/bin/python -m ruff format --check .`, `.venv/bin/python -m mypy` |
| Full run on the dataset | `./run.sh`: only when asked. It is slow and rewrites `Output/`. There is no option for one image series: it always reads all of `Input/Complete_Dataset/` |

## Environment

- Use `.venv/bin/python`; the system `python3` lacks the dependencies. OpenCV is 5.x, whose `HoughLinesP` returns `(N, 4)`, not `(N, 1, 4)`.
- The dataset is git-ignored. A fresh clone or worktree has only `Input/Complete_Dataset.zip`; no test needs it.
- No server, port, database or CI.

## Hard rules

- Don't "fix" the directed angle in `clean_lines`, the crossed vertical-line thresholds or the `+ t` label: each was tested and is deliberate. Read
  `ai_docs/decisions/known-gaps.md` before changing anything that looks wrong.
- Status `ok` means both lines were found, not that the length is right (series D3 is unreliable). Never report `ok` counts as accuracy.
- Lengths are pixels of the 1080 px-wide resized frame. Never present them as mm or camera pixels.
- Unit tests don't pin results on real frames. After changing a constant marked M in `ai_docs/pipeline/parameters.md`, say that only a full run can
  confirm it, and ask before starting one.
- Modules import each other as top-level names (`import folder_loop`). Never write `from folder_loop import ...` in `hough_lines` or `plot`: it breaks
  the import cycle.
- Ruff also formats Python code blocks in Markdown, so use unlabelled fences for pseudo-code in docs.

When code and docs disagree, trust the code and fix the doc in the same change.
