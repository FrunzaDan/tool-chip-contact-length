# Known Gaps

## What it is

Things that are incomplete, fragile, or tuned by trial and error, checked against the current code, grouped by impact, and cited by `file:line`. They are listed so future work can start here instead of rediscovering them in the code. Background on the measurement logic: [line_detection_and_measurement.md](line_detection_and_measurement.md). Background on the constants: [pipeline_parameters.md](pipeline_parameters.md).

## Key files / paths

- `src/hough_lines.py`: most measurement-related gaps
- `src/folder_loop.py`, `src/main.py`: batch/I-O gaps
- `src/measurement.py`: the per-frame status and values written to `Output/results.csv`
- `tests/`: coverage gaps

## High impact: correctness and usefulness of the results

### Series D3 measurements are unreliable

A full run with OpenCV 5.1.0 gives these `ok` values per series (px of the resized frame):

| Series | `ok` | mean | min | max | other statuses |
|---|---|---|---|---|---|
| D1 | 73 | 376 | 12 | 409 | 20 `no_vertical_line`, 3 `no_horizontal_line`, 5 `suspect` |
| D2 | 101 | 243 | 203 | 274 | none |
| D3 | 48 | 138 | 3 | 220 | 53 `no_vertical_line` |
| D4 | 80 | 241 | 131 | 301 | 21 `no_vertical_line` |

On D3, 53 of 101 frames find no vertical line, and several `ok` values are implausibly small: D3_P090 = 3, P087 = 4, P041 = 5, P043 = 5, P047 = 6 and P044 = 11 px, against a D3 mean of 138. In the D3_P090 diagnostic plot, the chip's serrated outline merges with the tool after dilation, so the tool's straight edge is never traced as a contour of its own. The "vertical line" that gets picked is a short near-vertical piece of the chip outline just above the workpiece line. D1_P100 (12 px) may be the same case. So `ok` (`measurement.py`, set at `hough_lines.py:126-128`) means only that both lines were found and the length is positive. It does not mean the length is correct, and nothing in the code checks plausibility.

This is a consequence of two other gaps below: the vertical filter selects a very different region on D3's 523 × 540 crop (see "Vertical-line position thresholds"), and every parameter was tuned without regard for D3's different size and geometry (see "Parameters are tuned to one dataset"). **Fix:** flag values outside a plausibility range per series (e.g. a new status), or tune the preprocessing/vertical filter per series; at minimum, check the D3 plots before using D3 values.

### Results are in resized-image pixels, with no calibration

The length is a y-difference in the 1080-px-wide resized crop (`process_image.py:25, 77`), not native camera pixels (×768/1080 ≈ 0.711 for the 768 × 648 series D1/D2/D4, ×1024/1080 ≈ 0.948 for the 1024 × 496 series D3) and not mm. The scale therefore differs between series in the same run. Nothing records the scale factor or a px→mm calibration, and `t` (cutting depth, the `+ t` in the label, `hough_lines.py:318-321`) has to be added by hand in matching units. `Output/results.csv` has the same units and no scale column.

### Measurement is a pure y-difference between first-matched lines

`hough_lines.py:102`: `contact_length = y_horizontal - y_vertical`. x, slope and line length are ignored (no tilt compensation), and each line is the **first** qualifying one after an order-dependent dedup (`:254-271`, `:287-304`), not the best. There is no confidence score; the CSV `status` only separates found/not found/non-positive.

### Vertical-line position thresholds are dimensionally inconsistent, and half of them is dead

`hough_lines.py:251-259`: `half_height` is compared with x-coordinates, and `half_width` with a mix of `y1` and `x2` (the `x2` is probably a typo for `y2`). The in-code NOTE (`:245-250`) says the "correct" pairing was tested and regressed detection. **New finding:** on the 911 × 540 crop (D1/D2/D4), any line that passes `is_vertical` and `x > 455.5` also has `x2 > 270`, so the `(y1 > half_width or x2 > half_width)` clause is always true. The effective filter is just "near-vertical and in the rightmost ~84 px". On the 523 × 540 D3 crop (`half_height` 261.5), the `y1` alternative matters only for lines with `x2` between about 259 and 270. The same code therefore selects very different regions per series: the rightmost ~84 px versus roughly the right half. On D3 that wider region is where short chip-outline pieces get picked as the "tool edge" (see "Series D3 measurements are unreliable"). The tests use a 100 × 100 image (`tests/test_line_classification.py:39-44`), where `half_height == half_width`, so they cannot reveal this. **Fix:** replace it with an explicit, documented region (e.g. an x-fraction of the width), validated on the full dataset.

### Line de-duplication is position-unaware and uses a directed angle

`hough_lines.py:167-196`: duplicates are decided by angle alone (≤ 4.5°, inclusive), first-seen wins, and the angle is directed (`atan2(dx, dy)`, so a segment and its reverse differ by 180°). Normalizing (mod 180) looks like the obvious fix but dropped 34 of 314 measurements (a figure from the code's NOTE, measured earlier; with OpenCV 5.1.0 the same dataset gives 307 frames with both lines found: 302 `ok` + 5 `suspect`), because the directed angle is what currently lets a second parallel edge survive. There is also no wrap-around at ±180° (179° and -179° are not duplicates). **Fix:** position-aware dedup (angle + perpendicular offset), then select by position/length rather than first match.

### Parameters are tuned to one dataset/camera setup

Every **M** value in [pipeline_parameters.md](pipeline_parameters.md) was tuned by hand on the 404-frame dataset (D1/D2/D4: 768 × 648, D3: 1024 × 496). The px thresholds therefore already run at two different native scales, and the vertical filter's region depends on the frame's aspect ratio. Nothing adapts to image content, and there is no documented tuning procedure and no stored baseline of expected per-frame results. `Output/results.csv` makes such a baseline easy to produce, but none is checked in, and the run gives clearly worse results on D3 than on the other series (see "Series D3 measurements are unreliable").

## Medium impact: robustness, operability, maintainability

### No end-to-end or regression test

`tests/` has 31 unit tests in 8 files (`python3 -m pytest`, config in `pyproject.toml`). Not covered:

- `save_result_image` (`hough_lines.py:309`), which is monkeypatched away in `tests/test_measure_contact_length.py:33-38`. (`detect_hough_lines` is now tested against the real `cv2.HoughLinesP` in `tests/test_detect_hough_lines.py`, but only on a synthetic 300 × 300 image.)
- `get_horizontal_line_y_index` branches `y1 == y2` and `y1 > y2` (`:299-304`); only `y2 > y1` is tested
- `get_vertical_line_y_index` rejection by the **position** test and the `y1`-lowest branch (`:257-260`, `:270-271`)
- `measure_contact_length`'s two `cv2.error` paths, in classification and in saving (`:81-83`, `:122-124`). The other statuses it returns are tested.
- `process_image.process_image` itself, including its `unreadable` (`process_image.py:146-151`) and `error` returns and the "plot failed, measurement kept" path (`:236-237`); also `_read_image`, `_convert_to_grayscale`
- `plot.py`, `logging_config.py`, `main.py`. `folder_loop.process_folder` is tested only with `process_image` stubbed (`tests/test_folder_loop.py`), so the real pipeline never feeds the CSV in a test.
- any real or fixture image. A parameter change is only caught by a full `./run.sh` plus manual comparison (e.g. diffing two runs' `Output/results.csv`).

There is no CI (no `.github/`), so tests and `./build.sh` run only when invoked by hand.

### Stale images survive re-runs

`Output/results.csv` is rewritten on every run (`folder_loop.py:68`), so it always matches the current run. The image folders are not: `folder_loop.py:32-33` creates them but never clears them. A frame that succeeded in an earlier run and fails now (including one that is now `suspect`, which is no longer saved) keeps its old `Output/folder_hough_results/<name>.bmp`. `run.sh` counts only files newer than its marker, but anyone browsing the folder sees the old result. Trust the CSV's `status` column over the folder's contents.

### The exit code ignores per-image failures

The log now summarizes them: after the loop, `process_folder` logs `Results by status: ok=…, suspect=…, …` (`folder_loop.py:100-108`), and the CSV has a status per frame. The exit code still does not: `main.py:20-27` returns 0 unless the whole batch raises (e.g. a missing input folder → `FileNotFoundError` from `iterdir`, `folder_loop.py:65`). A run where every frame fails, or an empty input folder (`Results by status: no images processed`), still exits 0, so a script calling `run.sh` has to read the CSV or the log to notice.

### A non-`cv2` exception in the Hough step also loses the diagnostic plot

`hough_lines.py:74-83` and `:120-124` only catch `cv2.error`, and only around classification and around saving. Anything raised by `detect_hough_lines`/`clean_lines`, or any other exception type, makes `_run_step("Hough")` return `_STEP_FAILED`, and `process_image.py:219-220` then returns `Measurement(ERROR)` before step 10. The CSV row says only `error`; the cause is in the log. That is exactly the frame where the plot would be most useful.

### Some failures are swallowed rather than reported as step failures

`contours.py:42-44, 56-58`: a `cv2.error` in the blur or Canny call is logged (no traceback) and a blank image is returned. The pipeline continues and the Hough step then reports "No Hough lines detected", which hides the real cause. Also, `contours.py:72` logs the count of **all** contours, not the kept (>500 px) ones.

### No CLI arguments or config file

`folder_loop.py:15-20` hard-codes paths relative to the repo, including `Output/results.csv`. Using another dataset means replacing `Input/Complete_Dataset/` or editing source. There are no `--input`/`--output`/parameter flags and no config file. Processing is strictly sequential and single-process (`folder_loop.py:73-97`).

### Only lowercase `.bmp` files are processed

`folder_loop.py:87`: `image_path.suffix != ".bmp"` is case-sensitive, so `frame.BMP` is logged as "Skipping non-BMP image" and gets no CSV row. Other formats OpenCV can read (PNG, TIFF) are skipped too. `run.sh:206` counts inputs with `-iname "*.bmp"` (case-insensitive), so its "Input images found" disagrees for such files.

### Import-time side effects and an import cycle

Importing `folder_loop` creates both `Output/` image folders (`folder_loop.py:32-33`). `hough_lines` (`:11`) and `plot` (`:11`) import `folder_loop` just for its folder constants, so importing them (e.g. in tests) has the same side effect. There is a real import cycle, `folder_loop` → `process_image` → `hough_lines`/`plot` → `folder_loop`. It works only because every module uses plain `import x` and reads `folder_loop.*` at call time. A `from folder_loop import …` in `hough_lines`/`plot` would break it. The new `measurement.py` imports nothing from the project, so the `from measurement import …` in `folder_loop`, `process_image` and `hough_lines` is safe and adds nothing to the cycle. **Fix:** move the paths into a small `paths.py`/config module in the same way.

## Low impact: cosmetic and reproducibility

- **Random annotation colors** (`random_color.py:12-14`, unseeded; called 3× per frame in `hough_lines.py:243, 285, 317`) make result images differ byte-for-byte across runs, so outputs can't be diffed.
- **Ambiguous labels:** both lines are labeled `Y1`/`Y2` by endpoint index (`hough_lines.py:268-303`), so a result typically shows two `Y2: …` labels.
- **Plot titles:** the 5th panel is `CANNY` though it shows the filtered contour image (kept to match `Documentation/Images/Canny.png`). The 1st panel, `Original`, is the resized full frame, not the measured crop. `MORPH CLOSING: 4x4` / `DILATION: 3x3` are literal strings that go stale if the kernels change (`plot.py:117-124`).
- **Resize truncation:** `int(h * 1080 / w)` (`process_image.py:77`) gives 911 instead of 911.25 (D1/D2/D4) and 523 instead of 523.125 (D3). This is negligible, but the aspect ratio is not exactly preserved.

## Resolved (kept so they aren't re-reported)

Each item was verified against the current code.

- **Pipeline crashed with OpenCV 5.x (`HoughLinesP` output shape):** OpenCV 5 returns `cv2.HoughLinesP` lines as `(N, 4)` (and an empty array instead of `None` when nothing is found), while the code assumed OpenCV 4's `(N, 1, 4)`. The `hough_line[0]` unpack raised `TypeError` on every frame with lines, so `_run_step("Hough")` logged `Hough Error at <image>` and no result images or plots were written, while `./build.sh` still passed. Fixed in `detect_hough_lines`: it returns `None` for `None` or an empty array (`hough_lines.py:156-158`), then normalizes with `reshape(-1, 4)` (`:159-161`) and returns `(N, 4)` on both OpenCV 4 and 5. `clean_lines` unpacks `(N, 4)` rows directly (`:183-184`). `tests/test_detect_hough_lines.py` (3 tests) now runs the real `HoughLinesP` on a synthetic image. A full run with OpenCV 5.1.0 found both lines on 307 frames (then all saved; now 302 `ok` result images + 5 `suspect`) and wrote 404 plots.
- **Measured values were not recorded anywhere machine-readable:** the length was only burned into the result image and logged only when non-positive, and `measure_contact_length` returned just the plot image. Now it returns `(hough_image_plot, Measurement)` (`hough_lines.py:33-128`, `measurement.py`), logs each positive length at INFO (`hough_lines.py:119`), and `process_folder` writes one row per processed `.bmp` to `Output/results.csv` (`folder_loop.py:68-97`), with `image,status,horizontal_y_px,vertical_y_px,contact_length_px` and a per-status count in the log. Tested in `tests/test_measure_contact_length.py` and `tests/test_folder_loop.py`.
- **Non-positive contact lengths were only flagged, not rejected:** a result `<= 0` used to be saved as a result image like a valid one, and counted by `run.sh`. It is now status `suspect` in the CSV, with its values, and no result image is saved (`hough_lines.py:104-117`). On the full dataset these are 5 frames: D1_P092, P093, P096, P097 and P099 (-39 to -306 px).
- **Canny aperture ignored:** it is now passed as `apertureSize=` (`contours.py:48-55`). It was previously in the `edges` positional slot, with no effect on results because the default is also 3.
- **"Stray literal" `+ t` in the result text:** this is intentional, not a bug. `t` is the cutting depth (`hough_lines.py:318-321`).
- **No automated tests:** there are now 31 unit tests in 8 files. See the coverage gaps above.
- **No sanity check on the contact length:** a non-positive length is now warned about and rejected as `suspect` (`hough_lines.py:104-117`). There is still no upper/lower plausibility check for positive values (see "Series D3 measurements are unreliable").
- **`get_contours` returned a 1×1 stub on bad input:** it now raises `ValueError` on `None` (`contours.py:27-28`) and returns a full-size blank image on a `cv2.error`.
- **Unused `.env` support:** no `dotenv` reference remains in `src/`, `run.sh`, `build.sh` or `pyproject.toml`.
- **Missing docs scaffold:** `ai_docs/todo.md` and `ai_docs/glossary.md`, referenced by `learning_approach.md`, now exist.
- **Matplotlib plotting bottleneck:** the plot is composited with OpenCV now (`plot.py:99-116`).
