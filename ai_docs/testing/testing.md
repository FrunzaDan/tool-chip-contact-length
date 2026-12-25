# Tests

Read when: you add or run tests, or need to know what a change is not covered by.
Last verified: 2026-12-25, 35d6374

`tests/` holds 31 pytest unit tests in 8 files. They run from the repo root via `./build.sh` or `.venv/bin/python -m pytest`, with `pythonpath = ["src"]` set in `pyproject.toml`. They use small synthetic NumPy arrays and images only, never the dataset, and need no fixtures beyond pytest's built-in `monkeypatch`/`caplog`/`tmp_path` (plus one local fixture in `test_folder_loop.py`).

| File | Tests | Covers |
|---|---|---|
| `test_clean_lines.py` | 3 | `clean_lines`: near-duplicate angles collapse to one line; distinct angles (vertical/horizontal/diagonal) are kept; empty `(0, 4)` input gives a `(0, 4)` array |
| `test_contours.py` | 3 | `get_contours`: `None` raises `ValueError`; a large filled square yields a non-blank single-channel image; a tiny square (perimeter < 500) yields an all-black image |
| `test_detect_hough_lines.py` | 3 | `detect_hough_lines` with the **real** `cv2.HoughLinesP` on a synthetic 300×300 edge image (one horizontal, one vertical line): returns an `(N, 4)` array with at least 2 rows and draws onto the plot; its output feeds `clean_lines`, which keeps at least 2 lines; a blank image returns `None` and draws nothing |
| `test_folder_loop.py` | 2 | `process_folder` with `process_image` stubbed and the input folder/CSV in `tmp_path`: one CSV row per `.bmp` in sorted order, including an `error` row for an exception, with `.DS_Store`, `x.BMP` and a subfolder skipped, and the `Results by status` log line; a missing input folder raises `FileNotFoundError` and leaves the previous CSV unchanged |
| `test_line_classification.py` | 5 | horizontal: returns the larger y and mutates the same image; `dy == HORIZONTAL_LINE_MAX_DY` is rejected (exclusive). vertical: returns the larger y for a line past the position thresholds; `dx == VERTICAL_LINE_MAX_DX` is rejected; empty input → `None` |
| `test_measure_contact_length.py` | 6 | `measure_contact_length` with its internals monkeypatched: a positive length is saved, returned as `ok` and logged (`contact length = 80px`); a negative length is `suspect`, flagged "non-positive" and not saved; zero is `suspect`; a missing horizontal line keeps `vertical_y`, a missing vertical line keeps `horizontal_y`; `detect_hough_lines` returning `None` gives `no_hough_lines`, logs "No Hough lines detected" and still returns the plot image |
| `test_process_image_steps.py` | 8 | `_resize_to_fixed_width` keeps the aspect ratio; `_crop_right_half` keeps the right half and returns an independent copy; Otsu output is only {0, 255}; dilation grows a single pixel; closing fills a small hole (kernel/iterations monkeypatched to 3×3 ×1 for determinism); `_run_step` returns the result on success and `_STEP_FAILED` on an exception |
| `test_random_color.py` | 1 | 50 samples of `random_line_color()` stay within `[MIN_CHANNEL_VALUE, MAX_CHANNEL_VALUE]` |

## Not covered

- `save_result_image` (`hough_lines.py:309`), which is monkeypatched away in `tests/test_measure_contact_length.py:33-38`. (`detect_hough_lines` is tested against the real `cv2.HoughLinesP` in `tests/test_detect_hough_lines.py`, but only on a synthetic 300 × 300 image.)
- `get_horizontal_line_y_index` branches `y1 == y2` and `y1 > y2` (`:299-304`); only `y2 > y1` is tested
- `get_vertical_line_y_index` rejection by the **position** test and the `y1`-lowest branch (`:257-260`, `:270-271`)
- `measure_contact_length`'s two `cv2.error` paths, in classification and in saving (`:81-83`, `:122-124`). The other statuses it returns are tested.
- `process_image.process_image` itself, including its `unreadable` (`process_image.py:146-151`) and `error` returns and the "plot failed, measurement kept" path (`:236-237`); also `_read_image`, `_convert_to_grayscale`
- `plot.py`, `logging_config.py`, `main.py`. `folder_loop.process_folder` is tested only with `process_image` stubbed (`tests/test_folder_loop.py`), so the real pipeline never feeds the CSV in a test.
- any real or fixture image. A parameter change is only caught by a full `./run.sh` plus manual comparison (e.g. diffing two runs' `Output/results.csv`).

There is no CI (no `.github/`), so tests and `./build.sh` run only when invoked by hand.

## Conventions

- Use small synthetic arrays, `monkeypatch` for module constants and functions (they are read at call time), and `caplog` on a named logger. There is no end-to-end test on a real frame.
- Importing `hough_lines` or `process_image` in tests imports `folder_loop`, which creates the `Output/` folders as a side effect. Tests are linted by Ruff (with `D`, `S101`, `ARG` ignored) but not type-checked: mypy's `files` is `src` only.
