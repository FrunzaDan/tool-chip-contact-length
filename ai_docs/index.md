# Index

Open only the rows that match the task.

| Read when... | File | Lines |
|---|---|---|
| New here; module layout, call order, import rules | [architecture/overview](architecture/overview.md) | 75 |
| Adding a step, failure path or log line; unexpected exit code | [architecture/errors-and-logging](architecture/errors-and-logging.md) | 37 |
| A machining or vision term is unclear | [architecture/glossary](architecture/glossary.md) | 69 |
| Reading, resizing, crop, threshold, morphology, contours, diagnostic plot | [pipeline/steps](pipeline/steps.md) | 95 |
| Hough detection, line cleanup, choosing the two lines | [pipeline/line-detection](pipeline/line-detection.md) | 86 |
| Contact length, statuses, result image | [pipeline/measurement](pipeline/measurement.md) | 106 |
| Changing any constant | [pipeline/parameters](pipeline/parameters.md) | 132 |
| `results.csv`, skipped files, known numbers of a full run | [pipeline/results](pipeline/results.md) | 43 |
| Something looks wrong, or before fixing an oddity | [decisions/known-gaps](decisions/known-gaps.md) | 85 |
| Adding or running tests; what is not covered | [testing/testing](testing/testing.md) | 34 |
| `build.sh`, `run.sh`, setup problems | [workflows/build-and-run](workflows/build-and-run.md) | 63 |
| Ruff, mypy, VS Code settings | [workflows/dev-tools](workflows/dev-tools.md) | 42 |
| Several agents at once, worktrees | [workflows/multi-agent](workflows/multi-agent.md) | 26 |

## Feature map

There is no frontend. Tests are in `tests/`.

| Feature | Code | Tests |
|---|---|---|
| Batch loop, CSV | `src/folder_loop.py`, `src/measurement.py` | `test_folder_loop.py` |
| Preprocessing (steps 1-7) | `src/process_image.py` | `test_process_image_steps.py` |
| Contours (step 8) | `src/contours.py` | `test_contours.py` |
| Lines, length (step 9) | `src/hough_lines.py` | `test_detect_hough_lines.py`, `test_clean_lines.py`, `test_line_classification.py`, `test_measure_contact_length.py` |
| Diagnostic plot (step 10) | `src/plot.py` | none |
| Logging, entry point | `src/logging_config.py`, `src/main.py` | none |

For people, not for tasks: `README.md`, `Documentation/`.
