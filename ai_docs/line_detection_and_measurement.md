# Line Detection & Contact-Length Measurement

## What it is

Pipeline step 9 (`src/hough_lines.py`). It turns the single-channel contour image into Hough line segments, removes near-duplicates, picks one near-horizontal line (chip/workpiece edge) and one near-vertical line (tool edge), and reports the contact length as the vertical pixel distance between their lowest points. A positive length is burned into an annotated copy of the cropped frame, and every outcome is returned as a `Measurement` that becomes one row of `Output/results.csv`.

## Key files / paths

- `src/hough_lines.py`: all of the logic described here (339 lines, 7 functions)
- `src/measurement.py`: `MeasurementStatus` (a `StrEnum`) and the frozen dataclass `Measurement(status, horizontal_y=None, vertical_y=None, contact_length_px=None)`. It imports nothing from the project.
- `src/process_image.py:207-221`: step 9 calls `measure_contact_length(contour_image, cropped_image, HOUGH_VOTES_THRESHOLD, HOUGH_MIN_LINE_LENGTH, HOUGH_MAX_LINE_GAP, image_name)` = `(…, 90, 90, 80, …)` through `_run_step("Hough", …)` and unpacks `hough_image_plot, measurement` (`:221`)
- `src/contours.py`: produces the input `contour_image` (white contours, thickness 2, on black, single channel)
- `src/random_color.py`: `random_line_color()`, a random bright BGR color (each channel 120-255)
- `src/folder_loop.py:17`: `OUTPUT_HOUGH_RESULTS_FOLDER`, where result images go; `:20-28`: `OUTPUT_RESULTS_CSV` and `RESULTS_CSV_HEADER`, where the `Measurement`s are written (see [index.md → Batch loop and results table](index.md#batch-loop-and-results-table))
- `tests/test_detect_hough_lines.py` (real `HoughLinesP` on a synthetic image), `tests/test_clean_lines.py`, `tests/test_line_classification.py`, `tests/test_measure_contact_length.py`: unit tests (what they do not cover is listed in [known_gaps.md](known_gaps.md))
- Constants: [pipeline_parameters.md](pipeline_parameters.md)

## Hough output shape: OpenCV 4 and 5

`cv2.HoughLinesP` returns different shapes across OpenCV versions: OpenCV 4 returns `(N, 1, 4)` and `None` when nothing is found, while OpenCV 5 (the pinned `opencv-python>=5.1.0.95`) returns `(N, 4)` and an empty array when nothing is found. `detect_hough_lines` hides this difference: it returns `None` for either "nothing found" form and otherwise reshapes to **`(N, 4)`** int32 rows of `(x1, y1, x2, y2)`. Everything downstream (`clean_lines`, the classifiers) works on `(N, 4)` / `(M, 4)` arrays only.

Before this was handled, the code indexed `hough_line[0]` and assumed `(N, 1, 4)`. With OpenCV 5 that raised `TypeError` on every frame with lines, and no result images or plots were written. The unit tests did not catch it because they built the Hough arrays by hand. `tests/test_detect_hough_lines.py` now runs the real `HoughLinesP`. See the Resolved list in [known_gaps.md](known_gaps.md).

## Input geometry (real dataset)

The dataset has 404 8-bit BMP frames in four series of 101: D1, D2 and D4 are **768 × 648** px, and D3 is **1024 × 496** px. Step 2 resizes to 1080 px wide and step 3 keeps the right half, so `contour_image` and `original_image` are:

| Series | Native | Resized (`int(h * 1080 / w)`) | Crop (rows × cols) | `half_height` / `half_width` | 1 measured px = |
|---|---|---|---|---|---|
| D1, D2, D4 | 768 × 648 | 1080 × 911 | 911 × 540 | 455.5 / 270.0 | 768/1080 ≈ 0.711 native px |
| D3 | 1024 × 496 | 1080 × 523 | 523 × 540 | 261.5 / 270.0 | 1024/1080 ≈ 0.948 native px |

Every coordinate below is in crop space: x grows left→right and y grows **top→bottom**. Because the scale differs between series, D3 lengths are not directly comparable with D1/D2/D4 lengths in native pixels.

## How it works

### `measure_contact_length(contour_image, original_image, votes_valid_line, min_line_length, max_line_gap, image_name)` (`:33-128`)

The orchestrator. Returns `(hough_image_plot, Measurement)`. `hough_image_plot` is a black `(H, W, 3)` uint8 image of every raw Hough line, returned in **every** non-exception path, so the diagnostic plot (step 10) is always produced. The `Measurement` carries the status and whatever values were measured.

1. `hough_image_plot = np.zeros((H, W, 3), uint8)` (`:53-55`).
2. `detect_hough_lines(...)` (`:57-63`). If it returns `None`, log WARNING `No Hough lines detected for <image>; skipping contact-length calculation.` and return `Measurement(NO_HOUGH_LINES)` (`:64-69`).
3. `cleaned_lines = clean_lines(hough_lines)` (`:71`).
4. Inside `try` (`:74-83`): **both** classifiers always run, horizontal first then vertical (`:75-80`). Each draws on `original_image` as soon as it finds its line, even if the other one then fails. The `try` covers only these two calls: `except cv2.error` logs WARNING `Not computable! OpenCV error: …` and returns `Measurement(OPENCV_ERROR)` (`:81-83`).
5. Each found line's y is kept (`:85-86`). If horizontal is `None`, log WARNING `Y Points not found on horizontal line!` and return `NO_HORIZONTAL_LINE` with `vertical_y` filled in if the vertical line was found (`:87-91`). Otherwise, if vertical is `None`, log WARNING `Y Points not found on vertical line!` and return `NO_VERTICAL_LINE` with `horizontal_y` (`:92-96`). Nothing is saved in either case.
6. Otherwise `contact_length = y_point_of_horizontal - y_point_of_vertical` (`:102`). If `<= 0`, log WARNING `<image>: computed contact length is non-positive (<n>px) - likely horizontal/vertical line misclassification. Marked suspect in the results CSV; no result image saved.` and return `SUSPECT` with both y values and the length (`:104-117`). **No result image is saved.**
7. Otherwise log INFO `<image>: contact length = <n>px + t` (`:119`), then `save_result_image(image_name, annotated_image, contact_length)` inside its own `try`/`except cv2.error`, which logs the same `Not computable!` warning and returns `OPENCV_ERROR` (`:120-124`). `annotated_image` comes from the horizontal result. Both results hold the same `original_image` object, so it carries both lines' annotations.
8. Return `Measurement(OK, y_horizontal, y_vertical, contact_length)` (`:126-128`). A failed `imwrite` inside `save_result_image` is only logged, so the status stays `ok` even without a result image.

A `cv2.error` in `detect_hough_lines` or `clean_lines`, or any non-`cv2` exception, propagates to `_run_step`, which logs `Hough Error at <image>` and returns `_STEP_FAILED`. `process_image` then returns `Measurement(ERROR)` and **no diagnostic plot** is made for that frame (`process_image.py:219-220`).

### `detect_hough_lines(contour_image, votes_valid_line, min_line_length, max_line_gap, hough_image_plot)` (`:131-164`)

- `cv2.GaussianBlur(contour_image, (3, 3), 1)` (`:143`), hard-coded literals. HoughLinesP counts every non-zero pixel as an edge point, so the blur widens the 2-px contour stroke by about one pixel on each side. That gives more candidate points and more near-parallel duplicate segments, which `clean_lines` then has to remove.
- `cv2.HoughLinesP(blurred, 1, np.pi / 180, votes_valid_line, None, min_line_length, max_line_gap)` (`:146-154`). Positional args: `rho=1` px, `theta=1°`, `threshold=90` votes, `lines=None` (the output-buffer slot, correctly filled with `None`; compare the Canny keyword fix in `contours.py:48-55`), `minLineLength=90` px, `maxLineGap=80` px.
- Returns `None` when nothing is found. OpenCV 4 signals that with `None` and OpenCV 5 with an empty array, so both are checked (`hough_lines is None or hough_lines.size == 0`, `:156-158`).
- Otherwise it normalizes with `hough_lines.reshape(-1, 4)` (`:159-161`), so OpenCV 4's `(N, 1, 4)` and OpenCV 5's `(N, 4)` both become `(N, 4)`. It draws each segment on `hough_image_plot` in `HOUGH_PLOT_LINE_COLOR` (BGR `(0, 0, 255)`, red), with thickness `3` as a literal (not `LINE_THICKNESS`) (`:162-163`), and returns the `(N, 4)` int32 array (`:164`).

### `clean_lines(hough_lines)` (`:167-196`): angle-only de-duplication

- Input: `detect_hough_lines`' `(N, 4)` array, each row unpacked directly as `x1, y1, x2, y2` (`:184`). Output: `(M, 4)` int32, or `np.empty((0, 4), int32)` if nothing survives (`:194-196`).
- Per segment, in HoughLinesP's output order: `angle = degrees(atan2(x2 - x1, y2 - y1))` (`:185`). Note the argument order: **dx first, then dy**. That makes the angle measured from the +y (downward) axis:

  | Segment direction | angle |
  |---|---|
  | pointing down (y increasing) | 0° |
  | pointing right (x increasing) | +90° |
  | pointing left | -90° |
  | pointing up | ±180° |

- A segment is dropped if `abs(angle - kept) <= 4.5` (`ANGLE_SIMILARITY_THRESHOLD_DEGREES`, inclusive) for **any** already-kept angle (`:186-192`). Otherwise it is kept and its angle is recorded.
- Consequences:
  - **Directed.** A segment and its reverse differ by 180°, so both survive. This is deliberate (see Gotchas).
  - **No wrap-around.** 179° and -179° differ by 358°, so two near-upward segments on either side of ±180° are both kept.
  - **Order-dependent; first one wins.** The kept line is whichever came first in HoughLinesP's output, not the longest, most-voted or best-placed one.
  - **Position-unaware.** Two parallel edges far apart with the same direction collapse to one, so the second may be lost even if it is the one the classifier needs.

### `get_horizontal_line_y_index(cleaned_lines, image)` (`:276-306`): chip/workpiece edge

- Picks a color with `random_line_color()` first, even if no line qualifies (`:285`).
- **First** line with `abs(y1 - y2) < 10` (`HORIZONTAL_LINE_MAX_DY`, strict, so dy = 10 is rejected) (`:289-290`). There is no position or x-extent test.
- Draws the full segment (`LINE_THICKNESS` 3) and then returns the **largest y** (the lowest point on screen) with `image` (`:293-304`):
  - `y2 > y1`: marker at `(x2, y2)`, text `Y2: <y2>` at `(x2 - 20, y1 - 30)`. Returns `y2`.
  - `y2 == y1`: marks and labels **both** endpoints, `Y2` at `(x2 - 20, y1 - 30)` and `Y1` at `(x1 + 20, y1 - 30)`. Returns `y1`.
  - `y1 > y2`: marker at `(x1, y1)`, text `Y1: <y1>` at `(x1 + 20, y1 - 30)`. Returns `y1`.
- Returns `None` if no line qualifies.

### `get_vertical_line_y_index(cleaned_lines, contour_image, image)` (`:232-273`): tool edge

- Picks a color first (`:243`). Then `half_height = contour_image.shape[0] / 2` and `half_width = contour_image.shape[1] / 2` (floats, `:251-252`). With real data these are 455.5 / 270.0 (D1, D2, D4) and 261.5 / 270.0 (D3).
- **First** line where both hold (`:254-261`):
  - `is_vertical`: `abs(x1 - x2) < 4` (`VERTICAL_LINE_MAX_DX`, strict)
  - `meets_position_thresholds`: `(x1 > half_height or x2 > half_height) and (y1 > half_width or x2 > half_width)`

  The comparisons are dimensionally crossed: x is compared with half the **height**, and the second clause mixes `y1` with `x2` (probably intended to be `y2`). This is kept on purpose. Per the in-code NOTE (`:245-250`), the "correct" pairing rejects the real tool edge, which sits in the upper part of the crop. **The second clause almost never decides anything.** A line that passes the first clause and `is_vertical` has `x2 > half_height - 4`:
  - D1/D2/D4 (911 × 540 crop): `x2 > 452.5 > 270`, so the clause is always true. The effective filter is "near-vertical and x > 455.5", i.e. the rightmost ~84 px of the crop.
  - D3 (523 × 540 crop): `x2 > 258.5`, so the `y1 > 270` alternative matters only for lines with `x2` between about 259 and 270. Otherwise the effective filter is "near-vertical and x > 261.5", roughly the right half of the crop.
- Draws the segment, then returns the **largest y** (`:264-271`):
  - `y2 > y1`: marker at `(x2, y2)`, text `Y2: <y2>` at `(x2 - 150, y2 + 40)`. Returns `y2`.
  - otherwise (including `y1 == y2`): marker at `(x1, y1)`, text `Y1: <y1>` at `(x1 - 150, y1 + 40)`. Returns `y1`.
- Returns `None` if no line qualifies.

### `_draw_point_label(image, marker_point, text_point, label, value, color)` (`:199-229`)

`cv2.putText(image, f"{label}: {value}", text_point, FONT_HERSHEY_SIMPLEX, FONT_SCALE=1.2, color, FONT_THICKNESS=3, LINE_AA)`, then `cv2.circle(image, marker_point, MARKER_RADIUS=10, color, thickness=MARKER_THICKNESS=2, lineType=LINE_8)`. The text is placed at an offset from the marker, not at the marker. Mutates `image`.

### `save_result_image(image_name, annotated_image, contact_length)` (`:309-339`)

Called only for a positive length (status `ok`).


- `output_path = folder_loop.OUTPUT_HOUGH_RESULTS_FOLDER / image_name`. The file keeps the input's name and `.bmp` extension, and any earlier file with that name is overwritten.
- Draws `Dist = <n>px + t` at the fixed position `(100, 100)` (top-left area of the crop), in a third random color with `FONT_HERSHEY_SIMPLEX`, scale 1.2, thickness 3 and `LINE_AA` (`:317-332`).
- `cv2.imwrite`: logs INFO `Saved hough image: <path>` on success and ERROR `Failed to save image: <path>` on failure. Nothing is raised (`:334-339`). The numeric length is logged by the caller just before (`:119`) and returned in the `Measurement`.

## The measurement

```
contact_length = y_point_of_horizontal - y_point_of_vertical      # hough_lines.py:102
reported as:   "Dist = <contact_length>px + t"                    # hough_lines.py:321
recorded as:   Measurement(OK, horizontal_y, vertical_y, contact_length_px)   # hough_lines.py:126-128
```

- y grows downward. The horizontal chip/workpiece line is expected to be **below** the bottom of the detected tool edge, so a valid result is positive. A result of zero or less means the two lines are in the wrong vertical order, which usually means a misclassified line. It is returned as `suspect` and not saved as a result image.
- A positive result is not necessarily a correct one. `ok` means only that both lines were found in the right order. On series D3 the "vertical line" is sometimes a short piece of the chip outline just above the workpiece line, giving 3–11 px against a D3 mean of 138 (see [known_gaps.md](known_gaps.md)).
- Only y is used. x positions, line slopes and lengths do not enter the number, so the method assumes the tool edge is vertical and the chip edge horizontal in the frame. There is no tilt correction.
- Units are pixels **of the resized 1080-px-wide image**. Multiply by 768/1080 (D1/D2/D4) or 1024/1080 (D3) for native camera pixels. There is no mm calibration in the code.
- `+ t` is intentional. `t` is the cutting depth between the tool and the material, a constant of the cutting setup that is not visible in the image. The program measures only the image-visible part and `t` is added outside the program. Do not remove it or try to substitute a value in code.

### Worked example (D1-style 911 × 540 crop, verified by calling the classifiers directly)

`cleaned_lines = [[100, 600, 400, 604], [470, 200, 471, 520]]`

| Line | Angle | Horizontal test | Vertical test | Result |
|---|---|---|---|---|
| A `(100,600)→(400,604)` | 89.24° | \|600-604\| = 4 < 10, so it qualifies (first match) | \|100-400\| = 300, fails | `y2 = 604` (y2 > y1); `Y2: 604` drawn at (380, 570) |
| B `(470,200)→(471,520)` | 0.18° | \|200-520\| = 320, fails | \|470-471\| = 1 < 4; 470 > 455.5; y1 = 200 > 270 is false but x2 = 471 > 270 is true, so it qualifies | `y2 = 520`; `Y2: 520` drawn at (321, 560) |

`contact_length = 604 - 520 = 84` → `Dist = 84px + t` (≈ 60 native camera px for a D1/D2/D4 frame, + t). The 89.24° vs 0.18° angles are far apart, so `clean_lines` keeps both. Line B reversed (`(471,520)→(470,200)`) would be -179.82° and would also survive alongside B.

## Gotchas / conventions

- **Mutation:** lines, circles and `Y1`/`Y2` labels are drawn directly onto the caller's `original_image` (`process_image`'s `cropped_image`, which is a `.copy()` and so never aliases the resized frame used by the plot). Because both classifiers always run, a frame where only one line is found still gets that line drawn, but it is never saved. Its y does reach the CSV.
- **Ambiguous labels:** `Y1`/`Y2` name the endpoint index, not the line. A typical result shows two `Y2: …` labels, one per line. The horizontal one sits above its line (offset -30) and the vertical one 150 px to the left of and 40 px below its point.
- **Directed angle in `clean_lines` is deliberate.** Normalizing to an undirected angle (mod 180) was tested and dropped 34 of 314 successful measurements (figure from the in-code NOTE, measured earlier; with OpenCV 5.1.0 the full dataset currently gives 302 `ok` + 5 `suspect`, which together are the 307 frames where both lines were found). Because dedup ignores position, the directed angle is what lets a second parallel edge survive, often the one the vertical search needs. A real fix needs position-aware dedup. See [known_gaps.md](known_gaps.md).
- **Vertical position thresholds are dimensionally odd on purpose.** Re-validate on the full dataset before touching them. See [known_gaps.md](known_gaps.md).
- **First match, not best match:** both classifiers return the first qualifying line in `cleaned_lines`, whose order is HoughLinesP's output order. It is not sorted by position, length or votes.
- **Non-deterministic colors:** three `random_line_color()` calls per frame (horizontal, vertical, text), unseeded, so result images differ byte-for-byte between runs of the same input.
- **Always a plot, sometimes a result:** `Output/folder_plot_results/<stem>.png` is written for every frame that reaches step 10 (the Hough step did not raise). `Output/folder_hough_results/<name>.bmp` is written only for status `ok` (both lines found, length > 0). The `status` column of `Output/results.csv` says why every other frame has no result image.
- Drawing constants (`LINE_THICKNESS`, `MARKER_RADIUS`, `MARKER_THICKNESS`, `FONT_SCALE`, `FONT_THICKNESS`, `HOUGH_PLOT_LINE_COLOR`) are at the top of the file (`:22-30`). Label offsets, the `(100, 100)` text position, the Hough pre-blur and the raw-line thickness are inline literals.
