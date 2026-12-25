# Step 9b: the measurement

Read when: you change the contact length, the statuses or the result image, or a frame has a status you don't expect.
Last verified: 2026-12-25, 35d6374

## What it is

Pipeline step 9 (`src/hough_lines.py`). It turns the single-channel contour image into Hough line segments, removes near-duplicates, picks one near-horizontal line (chip/workpiece edge) and one near-vertical line (tool edge), and reports the contact length as the vertical pixel distance between their lowest points. A positive length is burned into an annotated copy of the cropped frame, and every outcome is returned as a `Measurement` that becomes one row of `Output/results.csv`.

## Key files / paths

- `src/hough_lines.py`: all of the logic described here (339 lines, 7 functions)
- `src/measurement.py`: `MeasurementStatus` (a `StrEnum`) and the frozen dataclass `Measurement(status, horizontal_y=None, vertical_y=None, contact_length_px=None)`. It imports nothing from the project.
- `src/process_image.py:207-221`: step 9 calls `measure_contact_length(contour_image, cropped_image, HOUGH_VOTES_THRESHOLD, HOUGH_MIN_LINE_LENGTH, HOUGH_MAX_LINE_GAP, image_name)` = `(…, 90, 90, 80, …)` through `_run_step("Hough", …)` and unpacks `hough_image_plot, measurement` (`:221`)
- `src/contours.py`: produces the input `contour_image` (white contours, thickness 2, on black, single channel)
- `src/random_color.py`: `random_line_color()`, a random bright BGR color (each channel 120-255)
- `src/folder_loop.py:17`: `OUTPUT_HOUGH_RESULTS_FOLDER`, where result images go; `:20-28`: `OUTPUT_RESULTS_CSV` and `RESULTS_CSV_HEADER`, where the `Measurement`s are written (see [results](results.md))
- `tests/test_detect_hough_lines.py` (real `HoughLinesP` on a synthetic image), `tests/test_clean_lines.py`, `tests/test_line_classification.py`, `tests/test_measure_contact_length.py`: unit tests (what they do not cover is listed in [known-gaps](../decisions/known-gaps.md))
- Constants: [parameters](parameters.md)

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

`measure_contact_length` returns `(hough_image_plot, Measurement)`. The `Measurement` (`src/measurement.py`) is a frozen dataclass `(status, horizontal_y, vertical_y, contact_length_px)`, with `None` for anything not measured. Statuses set here:

| Status | When | Log | y values / length |
|---|---|---|---|
| `ok` | both lines found, length > 0, result image saved | INFO `contact length = <n>px + t` | all three |
| `suspect` | both lines found, length <= 0; no result image | WARNING "non-positive" | all three |
| `no_hough_lines` | `detect_hough_lines` returned `None` | WARNING `No Hough lines detected ...` | none |
| `no_horizontal_line` | horizontal classifier found nothing | WARNING `Y Points not found on horizontal line!` | `vertical_y` if that line was found |
| `no_vertical_line` | vertical classifier found nothing (checked after horizontal) | WARNING `Y Points not found on vertical line!` | `horizontal_y` |
| `opencv_error` | `cv2.error` in the classifiers or in `save_result_image` | WARNING `Not computable! OpenCV error: ...` | none |

`process_image` adds two more: `unreadable` (`imread` → `None`, step 1) and `error` (any step raised, or an exception escaped `process_image`). In every case above `measure_contact_length` returns `hough_image_plot`, so step 10 runs. Any other exception (including a `cv2.error` in `detect_hough_lines`/`clean_lines`) becomes a `Hough` step failure, status `error`, and then no plot is saved either.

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
- A positive result is not necessarily a correct one. `ok` means only that both lines were found in the right order. On series D3 the "vertical line" is sometimes a short piece of the chip outline just above the workpiece line, giving 3–11 px against a D3 mean of 138 (see [known-gaps](../decisions/known-gaps.md)).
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

### Geometry

   In the diagram below, the two red lines are the detected edges. `a` is the distance from the top of the frame to the horizontal (chip/workpiece) line, and `b` the distance to the lowest point of the vertical (tool) line. `c = a - b` is what the code measures (`contact_length`). `d`, from the horizontal line down to the tool tip, is the cutting depth `t`, which is not visible as an edge. The full contact length is `c + d`.

   | Geometry (blueprint) |
   |---|
   | ![Blueprint](../../Documentation/Images/Blueprint.png) |

   | Overlay result |
   |---|
   | ![Overlay](../../Documentation/Images/Overlay.png) |

## Gotchas / conventions

- **Mutation:** lines, circles and `Y1`/`Y2` labels are drawn directly onto the caller's `original_image` (`process_image`'s `cropped_image`, which is a `.copy()` and so never aliases the resized frame used by the plot). Because both classifiers always run, a frame where only one line is found still gets that line drawn, but it is never saved. Its y does reach the CSV.
- **Ambiguous labels:** `Y1`/`Y2` name the endpoint index, not the line. A typical result shows two `Y2: …` labels, one per line. The horizontal one sits above its line (offset -30) and the vertical one 150 px to the left of and 40 px below its point.
- **Non-deterministic colors:** three `random_line_color()` calls per frame (horizontal, vertical, text), unseeded, so result images differ byte-for-byte between runs of the same input.
- **Always a plot, sometimes a result:** `Output/folder_plot_results/<stem>.png` is written for every frame that reaches step 10 (the Hough step did not raise). `Output/folder_hough_results/<name>.bmp` is written only for status `ok` (both lines found, length > 0). The `status` column of `Output/results.csv` says why every other frame has no result image.
- Drawing constants (`LINE_THICKNESS`, `MARKER_RADIUS`, `MARKER_THICKNESS`, `FONT_SCALE`, `FONT_THICKNESS`, `HOUGH_PLOT_LINE_COLOR`) are at the top of the file (`:22-30`). Label offsets, the `(100, 100)` text position, the Hough pre-blur and the raw-line thickness are inline literals.
