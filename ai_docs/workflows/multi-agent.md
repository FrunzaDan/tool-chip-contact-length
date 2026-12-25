# Parallel work with several agents

Read when: more than one agent works on this repo at once, or you plan such work.
Last verified: 2026-12-25, 35d6374

## Who owns what

| Area | Paths |
|---|---|
| Preprocessing | `src/contours.py`, the step functions in `src/process_image.py`, `tests/test_process_image_steps.py`, `tests/test_contours.py` |
| Line detection and measurement | `src/hough_lines.py`, the other `tests/test_*line*.py`, `tests/test_measure_contact_length.py` |
| Batch and output | `src/folder_loop.py`, `src/plot.py`, `src/logging_config.py`, `tests/test_folder_loop.py` |
| Lead only | `src/measurement.py`, the constants in `src/process_image.py`, `pyproject.toml`, `CLAUDE.md`, `ai_docs/index.md` |

Contract first: `Measurement`, `MeasurementStatus` and `RESULTS_CSV_HEADER` are what the areas share. The lead changes them before anyone starts.

## Worktrees

- `Output/` and `Logs/` are per checkout, so two runs in one checkout overwrite each other's `results.csv`. Use one worktree per agent.
- A new worktree has no `.venv` (run `./build.sh`) and no extracted dataset. Link it instead of extracting 404 frames again:
  `ln -s <main checkout>/Input/Complete_Dataset Input/Complete_Dataset`.
- To compare a change, keep the old `Output/results.csv` and diff it with the new one; images differ on every run (random colours).

## Report (max 15 lines)

Files changed · checks run with results · contract changes · whether a full run was done, with the `Results by status` line · open questions.
