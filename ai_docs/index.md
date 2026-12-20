# Tool-Chip Contact Length (TCCL) — Documentation

## In plain English

When a lathe or milling tool cuts metal, the chip it peels off stays in contact with the tool's face for a short distance before curling away. That distance is the **tool-chip contact length**. A high-speed camera photographs the cutting zone, and this program measures that distance automatically, in pixels, from each photo.

It works the way you might do it by hand with tracing paper. It turns the photo black-and-white so the tool and chip stand out from the background, then cleans up the shape so its edge is one smooth line instead of a noisy, jagged one. It finds the two straight edges that matter (the flat edge of the workpiece/chip, and the edge of the tool) and measures the vertical gap between them. The rest of this document walks through how each of those steps is implemented, with a picture of what the image looks like at every stage. Unfamiliar terms are defined in [glossary.md](glossary.md).

## Overview

This application measures the **tool-chip contact length** in metal-cutting frames taken by a high-speed camera. It uses classic computer vision (OpenCV, no machine learning) to isolate the cutting tool and the chip in each frame, detect two straight edges (a near-horizontal chip/workpiece edge and a near-vertical tool edge), and report the vertical pixel distance between them.

The program is a batch pipeline. It loops over every `.bmp` in one input folder, runs each through the same pipeline, and writes up to two files per image plus one row of a results table:

- An annotated result image with the two detected lines, their reference points and the text `Dist = <n>px + t`. It is written only when both lines were found and the length is positive.
- A 6-panel diagnostic plot of the intermediate stages, for visual checking and debugging. It is written whenever the pipeline reaches its last step, including frames where the measurement failed.
- One row in `Output/results.csv` for every processed `.bmp`: its status (`ok`, `suspect`, `no_vertical_line`, ...), the two reference points' y and the contact length, with empty cells for values that weren't measured. The CSV is rewritten on every run.

Measurements are in pixels of the **resized, 1080 px-wide** frame. The dataset has 4 series of 101 frames (`D1_*`–`D4_*`): D1, D2 and D4 are 768×648 natively and D3 is 1024×496. One pixel therefore maps to a different native size per series (×768/1080 vs ×1024/1080). No pixel-to-mm calibration is applied. The values are collected in `Output/results.csv` (see [step 9](#9-hough-line-detection-and-measurement-hough_linespy) and [Batch loop and results table](#batch-loop-and-results-table)), and each positive length is also logged at INFO as `<image>: contact length = <n>px + t`. A status of `ok` means only that both lines were found and the length is positive, not that the length is right: series D3 in particular gives implausibly small values on some frames (see [known_gaps.md](known_gaps.md)). See [`Documentation/Diagrams/TCCL_General_Flow.jpeg`](../Documentation/Diagrams/TCCL_General_Flow.jpeg) for the original flow diagram.

## How the code fits together

```
run.sh ─► src/main.py  main(): configure_logging() → folder_loop.process_folder() → exit code 0/1
            list Input/Complete_Dataset/ (sorted by name), then open Output/results.csv for writing
            for each entry:
              skip directories, dot-files, non-".bmp" files
              _measure_image(path) → process_image.process_image(path) → Measurement
                read → resize → crop right half → grayscale → Otsu → closing → dilation   (each step in _run_step())
                → contours.get_contours()               blur + Canny + keep long contours
                → hough_lines.measure_contact_length()  Hough → clean → classify → measure → save result image
                                                        returns (hough_image_plot, Measurement)
                → plot.save_entire_process_plot()       6-panel diagnostic grid
              write one CSV row (image, status, horizontal_y_px, vertical_y_px, contact_length_px), flush
            log "Saved results table: ..." and "Results by status: ok=.., suspect=.., ..."
```

Module imports: `main` → `folder_loop`, `logging_config`; `folder_loop` → `process_image`, `measurement`; `process_image` → `contours`, `hough_lines`, `plot`, `measurement`; `hough_lines` → `folder_loop` (for the output path), `random_color`, `measurement`; `plot` → `folder_loop`. `measurement` imports nothing from the project, so it adds no edge to the cycle. The `hough_lines`/`plot` → `folder_loop` back-edge is an import cycle. It works only because the constants are read at call time, not import time (see [known_gaps.md](known_gaps.md)).

There is no shared state between images. The only aggregate output is `Output/results.csv`, written by `folder_loop` from the `Measurement` each frame returns, plus the per-status counts in the log. Each frame produces at most one annotated image, one plot, one CSV row, and its log lines.

## Where to look

| Question | Doc |
|---|---|
| What each pipeline step does, with pictures | this file → [Step-by-step pipeline](#step-by-step-pipeline) |
| How the two lines are chosen and the length computed | [line_detection_and_measurement.md](line_detection_and_measurement.md) |
| Which constant to change, and whether it affects the result | [pipeline_parameters.md](pipeline_parameters.md) |
| Setup, `run.sh`/`build.sh`, Ruff/mypy/pytest, VS Code | [dev_environment.md](dev_environment.md) |
| What `Output/results.csv` contains, and the status values | this file → [Batch loop and results table](#batch-loop-and-results-table) |
| What the tests cover | this file → [Test suite](#test-suite) |
| Known bugs, hacks and missing pieces | [known_gaps.md](known_gaps.md) |
| What a term means (Otsu, Hough, directed angle, `t`, ...) | [glossary.md](glossary.md) |
| What's documented and what isn't yet | [todo.md](todo.md) |
| How to maintain these docs | [learning_approach.md](learning_approach.md) |

## Project layout

```
build.sh                Dev checks: sets up .venv with the dev extra, then Ruff, mypy, pytest (never runs the app)
run.sh                  Run script: finds Python 3.11+, creates/uses .venv, installs missing runtime deps, runs the app, logs + summary
pyproject.toml          PEP 621 manifest: deps (opencv-python, numpy), `dev` extra (pytest, ruff, mypy), tool config. [build-system] (setuptools) only so `pip install -e` works; the app runs as scripts

src/                    Flat modules (no package), imported as top-level names, e.g. `import folder_loop`
  main.py               main(): configure_logging(), then folder_loop.process_folder(); returns exit code 0/1
  folder_loop.py        process_folder(): iterates the input folder (sorted), calls process_image for each .bmp, writes Output/results.csv; owns the folder/CSV path constants and creates the Output/ image folders on import
  measurement.py        MeasurementStatus (StrEnum) and the frozen Measurement dataclass: one frame's result, one CSV row. Imports nothing from the project
  process_image.py      process_image(): the per-image pipeline plus _run_step/_STEP_FAILED, returns a Measurement; owns the preprocessing, Canny and Hough constants
  contours.py           get_contours(): blur + Canny + contour filtering, returns a single-channel contour image
  hough_lines.py        measure_contact_length(): Hough detection, clean_lines, line classification, contact-length calculation, save_result_image; returns (plot image, Measurement)
  plot.py               save_entire_process_plot(): the 6-panel diagnostic grid (OpenCV compositing)
  random_color.py       random_line_color(): random bright BGR color for annotations
  logging_config.py     configure_logging(): rotating file + console handlers on the root logger

tests/                  31 pytest unit tests in 8 files, see "Test suite" below
ai_docs/                This documentation (AI-oriented knowledge base)
Documentation/          Flow diagram, per-step example images (used below), Project_Overview.md, original write-up (PDF/TCCL.pages)
.vscode/                Debug config, install/clean/lint/type-check/test tasks, Ruff as formatter, recommended extensions

Input/Complete_Dataset.zip     Sample dataset (~100 MB, 404 .bmp frames: series D1–D4 × 101), force-added to git despite the Input/ ignore rule
Input/uncompress_here          Placeholder note, also force-added
Input/Complete_Dataset/        Source .bmp frames, extracted from the zip. Git-ignored; must exist or the run fails with exit code 1
Output/folder_hough_results/   Annotated result images (same name as input, .bmp), only for frames with status ok
Output/folder_plot_results/    Diagnostic grids (<image_stem>.png), one per frame that reached the plot step
Output/results.csv             One row per processed .bmp (status, y values, contact length), rewritten on every run
Logs/                          run_<timestamp>.log (from run.sh) and TCCL_process_<timestamp>.log (from the app itself)
```

## How to run it

**Easiest: use the provided script.**

```
./run.sh
```

`run.sh` (macOS/Linux, or Windows via WSL/Git Bash) does setup and run in one step:
1. Finds a Python interpreter on `PATH` (`python3`, then `python`) and requires 3.11+. 3.11 is the floor because the script parses `pyproject.toml` with the standard-library `tomllib`. It creates `.venv` with that interpreter if missing and uses `.venv`'s Python from then on.
2. Reads `[project.dependencies]` from `pyproject.toml`, checks each package with `pip show` (logging its installed version and location), and `pip install`s only the missing ones into `.venv`. The check is presence-only: a too-old installed version counts as satisfied.
3. Runs `src/main.py` from inside `src/` and tees its output into `Logs/run_<timestamp>.log`. Then it logs a summary: input frame count, result/plot files created by this run, the path of `Output/results.csv`, and timings. It exits with the app's exit code.

Details: [dev_environment.md](dev_environment.md).

**Manual alternative:**

1. Create and activate a virtual environment (`python3 -m venv .venv && source .venv/bin/activate`), then `pip install -e .` (or `pip install opencv-python numpy`). Installing into a package-managed system Python may be refused (PEP 668).
2. Run `python src/main.py`, or `python main.py` from inside `src/`. Either works from any working directory: Python puts the script's own folder (`src/`) on `sys.path`, which is what lets the modules import each other as top-level names, and every data path is anchored on `__file__`. What does *not* work is importing the modules without `src/` on `sys.path`, e.g. `python -m src.main`. Tests get it via pytest's `pythonpath`.

Either way, put the `.bmp` frames in `Input/Complete_Dataset/` first. A fresh clone has only the zip, so extract it in place (`cd Input && unzip Complete_Dataset.zip`). Files are processed in sorted name order. The two `Output/` image folders are created automatically when `folder_loop` is imported, and `Logs/` by `configure_logging()` (and by `run.sh`). Each run creates new timestamped log files and rewrites `Output/results.csv`; earlier images with the same name are overwritten, but images from frames that no longer produce one are not deleted.

**Development:** `./build.sh` sets up `.venv` with `pip install -e '.[dev]'` and runs every check: `ruff check .`, `ruff format --check .`, `mypy`, `pytest`. `--skip-tests` skips pytest. The same checks are available as VS Code tasks. See [dev_environment.md](dev_environment.md).

## Step-by-step pipeline

Each image goes through the same sequence of steps in `process_image.process_image(image_path: Path)`; `image_name` is `image_path.name`.

**Step wrapper.** Every step runs through `_run_step(step_name, image_name, func, *args, **kwargs)`. On success it returns `func`'s result. On *any* exception it logs `"<step_name> Error at <image_name>"` with the traceback (`logger.exception`) and returns the `_STEP_FAILED` sentinel. After each step up to Hough, `if result is _STEP_FAILED: return _STEP_ERROR` stops processing of that image only and returns `Measurement(MeasurementStatus.ERROR)`; the batch continues. A failed Plot step instead returns the measurement already made in step 9. The step names used in logs are `Read`, `Resize`, `Crop`, `Grayscale`, `Otsu`, `Morphological Closing`, `Dilation`, `Contours`, `Hough`, `Plot`.

A sentinel is used instead of `None` because a step may legitimately return `None` (`_read_image` on an unreadable file, and the plot step, which returns nothing). `_STEP_FAILED` is the single member of the private `Enum` `_StepFailed`. `_run_step` is typed with `ParamSpec`/`TypeVar` and returns `R | Literal[_StepFailed.STEP_FAILED]`, so after each identity check mypy narrows `result` to the step's real return type.

> The example images below are screenshots from the original write-up (`Documentation/Images/`). They illustrate each stage but are not files the current code writes. In particular, no "cleaned lines" image is produced.

### 1. Read

`_read_image(image_path)` loads the file with `cv2.imread(str(image_path))` as 8-bit BGR. `cv2.imread` doesn't raise on failure; it returns `None` for a missing, corrupt or unsupported file. `process_image` checks that case explicitly and logs `"Could not read image (missing, corrupt, or unsupported format): <name>"` at ERROR, then returns `Measurement(MeasurementStatus.UNREADABLE)`. No result image or plot is produced.

### 2. Resize

`_resize_to_fixed_width` resizes to a fixed width of `RESIZE_WIDTH = 1080` px, with height `int(h * 1080 / w)` and `cv2.INTER_LINEAR`. All later pixel thresholds and kernel sizes assume this scale, whatever the camera's native resolution.

| Original |
|---|
| ![Original](../Documentation/Images/Original.png) |

### 3. Crop (right half)

*In plain terms: throw away the left half of the photo. The cutting action always happens on the right side of the frame, so there's no point analyzing the rest.*

`_crop_right_half` keeps columns `shape[1] // 2` onward. In this camera setup the tool-chip interface is always on the right, so cropping removes irrelevant background and halves the pixels to process. The crop is returned as a real copy (`.copy()`), not a NumPy view. Step 9 draws its annotations onto this image, and they must not leak into the resized image shown in the diagnostic plot's `Original` panel.

| Cropped (half) |
|---|
| ![Half](../Documentation/Images/Half.png) |

### 4. Grayscale

`_convert_to_grayscale` applies `cv2.cvtColor(..., COLOR_BGR2GRAY)` to produce the single-channel image that thresholding expects.

### 5. Otsu threshold

*In plain terms: turn the gray photo into pure black and white, letting the computer pick the best cutoff point automatically instead of guessing a fixed brightness value.*

`_apply_otsu_threshold` calls `cv2.threshold(image, 0, OTSU_MAX_VALUE, THRESH_BINARY | THRESH_OTSU)`. Otsu's method picks a global threshold from the histogram (the `0` passed in is ignored), and pixels above it become `OTSU_MAX_VALUE` (255), the rest 0. This separates the bright tool/chip material from the dark background.

| Binary |
|---|
| ![Binary](../Documentation/Images/Binary.png) |

### 6. Morphological closing

*In plain terms: patch up tiny holes or speckles inside the white shape so it's one solid blob instead of a shape full of little dark dots.*

`_apply_morphological_closing` runs `cv2.morphologyEx(MORPH_CLOSE)` with a 4×4 all-ones kernel (`MORPH_CLOSE_KERNEL_SIZE`) for 10 iterations (`MORPH_CLOSE_ITERATIONS`). This fills small dark holes inside the bright regions, producing solid shapes for the tool and chip.

| Noise reduction (closing) |
|---|
| ![Noise_Reduction](../Documentation/Images/Noise_Reduction.png) |

### 7. Dilation

*In plain terms: fatten up the white shape a bit more, so any remaining thin gaps along its edge get sealed shut before we try to trace that edge.*

`_apply_dilation` runs `cv2.dilate` with a 3×3 all-ones kernel (`DILATION_KERNEL_SIZE`) for 8 iterations (`DILATION_ITERATIONS`). It grows the white regions further, sealing remaining gaps along the contact zone so the edge traced next is continuous.

| Dilation |
|---|
| ![Dilation](../Documentation/Images/Dilation.png) |

### 8. Contours / Canny edges (`contours.py`)

*In plain terms: trace the outline of the solid white blob as a clean line, and throw away any tiny stray outlines that are just leftover noise.*

`get_contours(dilated_image, CANNY_THRESHOLD_1, CANNY_THRESHOLD_2, CANNY_APERTURE_SIZE)` raises `ValueError("No valid Dilation Image provided.")` if given `None`, which `_run_step` turns into a `Contours` step failure. Otherwise:
1. Gaussian blur, `CONTOUR_BLUR_KERNEL_SIZE = (9, 9)`, sigma `CONTOUR_BLUR_SIGMA = 1`, smooths the mask boundary.
2. `cv2.Canny(blurred, 100, 200, apertureSize=3)` extracts edges. The aperture must be passed by keyword, because Canny's 4th positional parameter is the `edges` output buffer. It used to be passed positionally, so `CANNY_APERTURE_SIZE` was silently ignored; results were unaffected only because OpenCV's default aperture is also 3.
3. `cv2.findContours(canny, RETR_EXTERNAL, CHAIN_APPROX_NONE)` finds the outermost contours.
4. Only contours with closed arc length `> MIN_CONTOUR_ARC_LENGTH` (500 px) are drawn, white (255) and 2 px thick, onto a black **single-channel** image the size of the mask. Short noise contours are discarded. It logs `"Contours detected: <n>"`, where n counts all contours found, not just the kept ones.

If the blur or Canny call raises `cv2.error`, it is logged at ERROR and the (still blank) contour image is returned. The pipeline continues and the Hough step then finds no lines. A failure in `findContours`/`drawContours` is *not* caught here and becomes a `Contours` step failure.

| Canny / contours |
|---|
| ![Canny](../Documentation/Images/Canny.png) |

### 9. Hough line detection and measurement (`hough_lines.py`)

*In plain terms: this is the "measuring" step. Find the two straight edges that matter (the flat workpiece/chip edge and the tool's edge), mark the key point on each, and subtract to get the contact length.*

Called as `measure_contact_length(contour_image, cropped_image, HOUGH_VOTES_THRESHOLD=90, HOUGH_MIN_LINE_LENGTH=90, HOUGH_MAX_LINE_GAP=80, image_name)`. Full detail in [line_detection_and_measurement.md](line_detection_and_measurement.md).

1. **Line detection** (`detect_hough_lines`). The contour image is blurred again (3×3, sigma 1) and passed to the probabilistic Hough transform: `cv2.HoughLinesP(img, rho=1, theta=π/180, threshold=90, lines=None, minLineLength=90, maxLineGap=80)`. Every raw segment is drawn in red (BGR `(0, 0, 255)`, thickness 3) onto `hough_image_plot`, a black 3-channel image used for the plot's last panel. When it finds nothing, `HoughLinesP` returns `None` (OpenCV 4) or an empty array (OpenCV 5), and `detect_hough_lines` returns `None` for both. In that case a warning `"No Hough lines detected for <name>; skipping contact-length calculation."` is logged and the function returns early with status `no_hough_lines`.

   Otherwise the result is reshaped to `(N, 4)` int32 rows of `(x1, y1, x2, y2)`. OpenCV 4 returns `(N, 1, 4)` and OpenCV 5 (the pinned `opencv-python>=5.1.0.95`) returns `(N, 4)`, so this reshape is what makes both versions work. Before it was added, OpenCV 5 made every frame with lines fail at this step (see the Resolved list in [known_gaps.md](known_gaps.md)).
2. **Line cleanup** (`clean_lines`). Each segment's angle is `degrees(atan2(x2 - x1, y2 - y1))`. A segment within 4.5° (`ANGLE_SIMILARITY_THRESHOLD_DEGREES`) of an already-kept angle is dropped, first-seen wins. This turns the `(N, 4)` Hough array into an `(M, 4)` array of distinct lines. The angle is deliberately *directed* (a segment and its reverse differ): normalizing it was tested and lost 34 of 314 measurements (a figure measured earlier; with OpenCV 5.1.0 the full dataset currently gives 302 `ok` and 5 `suspect` measurements).

   | Hough lines (raw) | Cleaned lines |
   |---|---|
   | ![Hough_Lines](../Documentation/Images/Hough_Lines.png) | ![Cleaned_Lines](../Documentation/Images/Cleaned_Lines.png) |

3. **Classification.** Both classifiers take the *first* qualifying line in Hough order, not the best one:
   - **Horizontal** (`get_horizontal_line_y_index(cleaned_lines, image)`): `|y1 - y2| < 10` (`HORIZONTAL_LINE_MAX_DY`), the top edge of the workpiece/chip.
   - **Vertical** (`get_vertical_line_y_index(cleaned_lines, contour_image, image)`): `|x1 - x2| < 4` (`VERTICAL_LINE_MAX_DX`) and a position test against half the contour image's height and width. That test is dimensionally odd on purpose (empirically tuned, see [known_gaps.md](known_gaps.md)). This line is the tool's contact edge.

   For each, the endpoint with the larger y (lower on screen) is the reference point. The line is drawn in a random bright color, the point is circled, and a `Y1:`/`Y2:` label is printed. Each function returns `(y, image)` or `None`. Both are called before either result is checked, so if only one line is found, its annotations are drawn onto the crop but never saved. Its y is still recorded in the returned `Measurement` (e.g. `no_vertical_line` with `horizontal_y` set).

4. **Contact length calculation.**

   ```
   contact_length = y_point_of_horizontal - y_point_of_vertical
   ```

   This is only the part of the contact length visible in the image. The full contact length is `contact_length + t`, where `t` is the **cutting depth** between the tool and the material. `t` is a constant of the cutting setup that can't be computed from the image, so the result is labeled `Dist = <n>px + t` and `t` is added outside this program.

   A result `<= 0` logs a WARNING `"<name>: computed contact length is non-positive (<n>px) - likely horizontal/vertical line misclassification. Marked suspect in the results CSV; no result image saved."` and returns status `suspect`, with both y values and the length. No result image is saved. A positive result logs INFO `"<name>: contact length = <n>px + t"` and goes on to the result image.

   In the diagram below, the two red lines are the detected edges. `a` is the distance from the top of the frame to the horizontal (chip/workpiece) line, and `b` the distance to the lowest point of the vertical (tool) line. `c = a - b` is what the code measures (`contact_length`). `d`, from the horizontal line down to the tool tip, is the cutting depth `t`, which is not visible as an edge. The full contact length is `c + d`.

   | Geometry (blueprint) |
   |---|
   | ![Blueprint](../Documentation/Images/Blueprint.png) |

5. **Result image** (`save_result_image`), only for a positive length. The text `Dist = <n>px + t` is drawn at (100, 100) in a random color on the annotated crop, which is saved with `cv2.imwrite` to `Output/folder_hough_results/<image_name>` (same name and `.bmp` format as the input). The annotations are drawn directly onto `cropped_image`, a mutation by design. An `imwrite` failure is logged at ERROR, not raised, and the status stays `ok`. A `cv2.error` raised inside `save_result_image` is caught by its own guard and gives status `opencv_error`.

   | Overlay result |
   |---|
   | ![Overlay](../Documentation/Images/Overlay.png) |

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

### 10. Diagnostic plot (`plot.py`)

`save_entire_process_plot(resized_image, otsu_thresholded_image, morph_closed_image, dilated_image, contour_image, hough_image_plot, image_name)` assembles a 2×3 grid with these panels:

| Column 1 | Column 2 | Column 3 |
|---|---|---|
| `Original` (the resized **full** frame, not the crop, so no annotations) | `OTSU BINARY` | `MORPH CLOSING: 4x4` |
| `DILATION: 3x3` | `CANNY` (actually the filtered contour image) | `HOUGH LINES` (raw segments in red) |

The image name is the grid's title. Each panel is a 28 px title bar over a 380×300 cell. Grayscale images are converted to BGR, scaled to fit with the aspect ratio preserved (`INTER_AREA`), centered on white (letterboxed), and framed with a 1 px black border. Panels are tiled with 6 px gutters on a light-gray background, giving a 1164×714 px canvas. The panel titles are hardcoded strings, so `4x4`/`3x3` won't follow kernel changes. The grid is saved as `Output/folder_plot_results/<image_stem>.png`. A `cv2.error` or `False` from `imwrite` is logged at ERROR, not raised.

The grid is composited with OpenCV (resize + tile + `cv2.putText`) rather than Matplotlib, which is no longer a dependency. Per the function's docstring, profiling showed Matplotlib's `savefig()` alone took ~94% of total per-image processing time, and the OpenCV version produces the same grid in roughly a quarter of the time. That figure comes from the docstring; no benchmark is checked in.

After a successful plot step, `process_image` logs `"Finished processing image [<name>]"` and a `--------------------` separator, then returns the measurement. If the plot step fails, it returns the same measurement without those two lines, so a plot failure never changes the CSV row.

## Batch loop and results table

`folder_loop.process_folder()`:

1. Lists and sorts `INPUT_DATASET_FOLDER.iterdir()` **before** opening the CSV. A missing input folder therefore raises `FileNotFoundError` (exit code 1) without overwriting the previous `Output/results.csv`.
2. Opens `OUTPUT_RESULTS_CSV` (`Output/results.csv`) with mode `"w"`, `newline=""`, UTF-8, and writes the header `RESULTS_CSV_HEADER`: `image,status,horizontal_y_px,vertical_y_px,contact_length_px`.
3. For each entry, applies the skip rules (see [Cross-platform notes](#cross-platform-notes)), then calls `_measure_image(path)`, which runs `process_image.process_image` and turns any exception escaping it into `logger.exception("Exception during image processing")` plus `Measurement(ERROR)`.
4. Writes one row per processed `.bmp`, in sorted order (`_results_csv_row`): the file name, the status string, and the three integers, with an empty cell for each `None`. The file is flushed after every row, so an interrupted run keeps the rows written so far.
5. After the loop, logs INFO `"Saved results table: <path>"` and `"Results by status: ok=<n>, suspect=<n>, ..."` (statuses in enum order, zero counts left out; `no images processed` if there were none).

Row shapes (these values are from `tests/test_folder_loop.py`, not the dataset):

```
image,status,horizontal_y_px,vertical_y_px,contact_length_px
a.bmp,ok,90,10,80
b.bmp,suspect,10,50,-40
boom.bmp,error,,,
c.bmp,no_vertical_line,90,,
```

All values are in pixels of the resized, 1080 px-wide frame, and `contact_length_px` is the image-visible part only (the full contact length is `contact_length_px + t`). Skipped entries (directories, dot-files, non-`.bmp`) get no row.

A full run with OpenCV 5.1.0 on all 404 frames: exit 0, 302 result images, 404 plots, 404 CSV rows. Statuses: `ok` = 302, `suspect` = 5 (D1_P092, P093, P096, P097, P099: -39 to -306 px), `no_vertical_line` = 94, `no_horizontal_line` = 3. Before this table existed, the same 5 suspect frames were saved as result images, giving 307.

| Series | `ok` | mean | min | max (px) | other statuses |
|---|---|---|---|---|---|
| D1 | 73 | 376 | 12 | 409 | 20 `no_vertical_line`, 3 `no_horizontal_line`, 5 `suspect` |
| D2 | 101 | 243 | 203 | 274 | none |
| D3 | 48 | 138 | 3 | 220 | 53 `no_vertical_line` |
| D4 | 80 | 241 | 131 | 301 | 21 `no_vertical_line` |

The D3 minimums (3–11 px on several frames) are not real contact lengths; see "Series D3 measurements are unreliable" in [known_gaps.md](known_gaps.md).

## Logging

- **Setup:** `main()` calls `logging_config.configure_logging()` once. It creates `Logs/` if needed, sets the root logger to INFO, clears any existing root handlers, and attaches a console `StreamHandler` (stderr) plus a `RotatingFileHandler` writing `Logs/TCCL_process_<YYYY-MM-DD_HH-MM-SS>.log` (`maxBytes` 10 MiB, 5 backups). Both use the format `%(asctime)s - %(name)s - %(levelname)s - %(message)s`.
- **Per-module loggers:** every module uses `logging.getLogger(__name__)`, so `%(name)s` is the module name (`folder_loop`, `hough_lines`, ...). It is `__main__` for `main.py`, because that file runs as a script.
- **Lazy formatting:** calls use `%`-style arguments (`logger.info("Saved %s", path)`), not f-strings, which Ruff's `G` rules enforce.
- **No import-time configuration:** importing modules (e.g. from tests) creates no log files.
- **What gets logged per image:** the image number and path, `Contours detected: <n>`, `<name>: contact length = <n>px + t` (INFO, for a positive length), the saved result/plot paths, warnings for each soft failure (including the non-positive "suspect" warning with its value), ERROR with traceback for step failures, and a "Finished processing" line. The preprocessing steps (resize to dilation) log nothing on success.
- **Per run:** `Saved results table: <path>` and `Results by status: ok=.., suspect=.., ...` after the last image. The run is bracketed by `Start!` and `End!`.
- **run.sh's own log:** when launched via `run.sh`, a second file, `Logs/run_<timestamp>.log`, records the environment and dependency checks, a copy of the app's console output, and the run summary.

## Error handling philosophy

Every image is processed independently, at three layers:

1. **`_run_step`** catches any `Exception` from a step, not just `cv2.error`, since real failures often surface as plain Python exceptions. It logs it with the step, image name and traceback, then `process_image` returns `Measurement(ERROR)` for that image (or, for the Plot step, the measurement already made).
2. **`folder_loop._measure_image`** wraps each `process_image` call in `try/except Exception` → `logger.exception("Exception during image processing")`, as a backstop for anything raised outside a step, and records an `error` row. The loop then moves on.
3. **`main()`** catches exceptions escaping `process_folder` itself. Example: a missing `Input/Complete_Dataset/` makes `Path.iterdir()` raise `FileNotFoundError`, which is logged as `"An error occurred"`, and `main()` returns exit code 1; the previous `results.csv` is left untouched, because the folder is listed before the CSV is opened. Otherwise it returns 0, even if individual images failed; the per-status counts in the log and the CSV's `status` column show how many did. `End!` is logged either way.

"Soft" failures are logged rather than raised, and each has its own CSV status: an unreadable file (`unreadable`), no Hough lines (`no_hough_lines`), a horizontal/vertical line not found (`no_horizontal_line`/`no_vertical_line`), `cv2.error` while classifying or saving (`opencv_error`), and a non-positive length (`suspect`, not saved). A blur/Canny `cv2.error` and `imwrite` returning `False` are logged too but get no status of their own: the first usually ends as `no_hough_lines`, the second stays `ok`.

## Test suite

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

Not covered: `detect_hough_lines` on real frames (only the synthetic image above), `save_result_image`, `process_image.process_image` itself (and its `unreadable`/`error` returns), `plot.py`, `logging_config.py`, `main.py`, and any end-to-end run on a real frame. `process_folder` is tested only with `process_image` stubbed. Importing `hough_lines` or `process_image` in tests imports `folder_loop`, which creates the `Output/` folders as a side effect. Tests are linted by Ruff (with `D`, `S101`, `ARG` ignored) but not type-checked: mypy's `files` is `src` only. See [known_gaps.md](known_gaps.md).

## Cross-platform notes

- All paths are `pathlib.Path` objects anchored at `PROJECT_ROOT` (the parent of `src/`), so the app works from any working directory and on Windows, Linux and macOS. They're converted with `str()` only for `cv2.imread`/`cv2.imwrite`.
- `Output/folder_hough_results/` and `Output/folder_plot_results/` are created (`mkdir(parents=True, exist_ok=True)`) at **import** of `folder_loop`. `Output/results.csv` is created (or truncated) by `process_folder`; its parent `Output/` already exists from that import. `Logs/` is created by `configure_logging()`, and also by `run.sh`.
- File-skipping rules in `process_folder`, checked in this order for each entry of the sorted `iterdir()`:
  1. Directories: skipped, INFO `"Skipping directory"`. A hidden directory also lands here.
  2. Any name starting with `.` (e.g. macOS's `.DS_Store`): skipped, INFO `"Skipping hidden/system file"`.
  3. `image_path.suffix != ".bmp"` (case-sensitive): skipped with a WARNING `"Skipping non-BMP image"`, which includes `*.BMP`. Everything left is processed. `run.sh`'s summary counts inputs case-insensitively, so the two can disagree.
- Skipped entries get no CSV row. The logged image counter (`The nr. <n> current image is: ...`) counts only `.bmp` files, so it matches the CSV's row count.

## Documented Concepts

Deeper dives into specific parts of the system, kept as separate files per [learning_approach.md](learning_approach.md):

- [line_detection_and_measurement.md](line_detection_and_measurement.md): Hough line detection, cleanup/classification, the contact-length calculation and the returned `Measurement`
- [pipeline_parameters.md](pipeline_parameters.md): every tunable constant across the pipeline, gathered in one place
- [dev_environment.md](dev_environment.md): how `run.sh`, `build.sh`, `pyproject.toml` and the VS Code config fit together
- [known_gaps.md](known_gaps.md): known bugs, empirically tuned code, and missing pieces for future work
- [glossary.md](glossary.md): domain and computer-vision terms used across these docs
- [todo.md](todo.md): which concepts are documented and which are still pending
- [learning_approach.md](learning_approach.md): how this `ai_docs/` knowledge base is maintained
