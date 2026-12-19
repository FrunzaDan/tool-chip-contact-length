# Pipeline Tunable Parameters

## What it is

Every number or setting that controls how an image is processed or how outputs look, as named constants and as literals inlined in calls. Each entry gives its location, value, what it controls, and whether changing it changes the **measured length** (M), only **visuals** (V), **performance** (P), or only **I/O / logging** (IO). The pipeline steps themselves are described in [index.md](index.md), and the Hough step in [line_detection_and_measurement.md](line_detection_and_measurement.md).

## Key files / paths

- `src/process_image.py:25-43`: resize, Otsu, morphology, Canny and Hough constants. Canny and Hough values are passed down as arguments (`:200-202`, `:214-216`).
- `src/contours.py:12-14`: contour blur and the minimum contour length
- `src/hough_lines.py:17-30`: line-classification and annotation constants
- `src/plot.py:16-35`: diagnostic-grid layout
- `src/random_color.py:6-7`: annotation color range
- `src/logging_config.py:9-13`: log location, format, rotation
- `src/folder_loop.py:15-28`: input/output folder paths, the results CSV path and its header

Nothing is configurable at runtime. There is no CLI, no config file and no environment variables, so every value below is changed by editing source.

## How it works

Kind: **C** = named `UPPER_CASE` constant, **L** = hard-coded literal.

### Preprocessing (`process_image.py`)

| Name / location | Value | Kind | Controls | Effect |
|---|---|---|---|---|
| `RESIZE_WIDTH` `:25` | `1080` | C | Every frame resized to this width, height `int(h * 1080 / w)` (truncated); 768×648 → 1080×911 (D1/D2/D4), 1024×496 → 1080×523 (D3) | **M** (sets the pixel scale of the result: 1 px = 768/1080 or 1024/1080 native px, and all px thresholds below assume it), P |
| interpolation `:79` | `cv2.INTER_LINEAR` | L | Resize interpolation | M (slight) |
| crop `:90` | `image.shape[1] // 2` | L | Keep columns from the midpoint rightward (right half, `.copy()`) | **M** (x-coordinates and `half_width` in the vertical filter), P |
| Otsu threshold arg `:101` | `0` | L | Ignored: `THRESH_OTSU` computes the threshold | none |
| `OTSU_MAX_VALUE` `:29` | `255` | C | Foreground value of the binary mask | **M** (Canny's 100/200 gradient thresholds assume a 0/255 mask) |
| threshold type `:101` | `THRESH_BINARY \| THRESH_OTSU` | L | Bright = foreground, global automatic threshold | **M** |
| `MORPH_CLOSE_KERNEL_SIZE` `:31` | `(4, 4)` | C | Rectangular all-ones kernel (`np.ones`) for `MORPH_CLOSE` | **M** |
| `MORPH_CLOSE_ITERATIONS` `:32` | `10` | C | Closing iterations | **M**, P |
| `DILATION_KERNEL_SIZE` `:34` | `(3, 3)` | C | Rectangular all-ones kernel for `cv2.dilate` | **M** |
| `DILATION_ITERATIONS` `:35` | `8` | C | Dilation iterations (the mask edge moves outward by about 8 px) | **M**, P |
| `CANNY_THRESHOLD_1` / `_2` `:37-38` | `100` / `200` | C | Canny hysteresis thresholds, passed to `get_contours` | **M** |
| `CANNY_APERTURE_SIZE` `:39` | `3` | C | Sobel aperture, passed as keyword `apertureSize=` (`contours.py:54`) | **M** |
| `HOUGH_VOTES_THRESHOLD` `:41` | `90` | C | HoughLinesP `threshold` (accumulator votes) | **M** |
| `HOUGH_MIN_LINE_LENGTH` `:42` | `90` | C | HoughLinesP `minLineLength` (px) | **M** |
| `HOUGH_MAX_LINE_GAP` `:43` | `80` | C | HoughLinesP `maxLineGap` (px) | **M** |

### Contours (`contours.py`)

| Name / location | Value | Kind | Controls | Effect |
|---|---|---|---|---|
| `CONTOUR_BLUR_KERNEL_SIZE` `:12` | `(9, 9)` | C | Gaussian blur before Canny | **M** |
| `CONTOUR_BLUR_SIGMA` `:13` | `1` | C | Its sigma | **M** |
| `MIN_CONTOUR_ARC_LENGTH` `:14` | `500` | C | Keep contours with closed `arcLength > 500` px (strict) | **M** |
| findContours mode `:62` | `RETR_EXTERNAL`, `CHAIN_APPROX_NONE` | L | Outer contours only, every point kept | **M** |
| `arcLength(contour, True)` `:67` | `closed=True` | L | Perimeter measured as a closed curve | **M** (via the 500 filter) |
| drawContours `:70` | color `255`, thickness `2` | L | Stroke drawn into `contour_image`, the Hough input | **M** (stroke width → Hough votes and line positions) |

### Hough and classification (`hough_lines.py`)

| Name / location | Value | Kind | Controls | Effect |
|---|---|---|---|---|
| pre-blur `:143` | `(3, 3)`, sigma `1` | L | GaussianBlur on the contour image before HoughLinesP; widens the stroke | **M** |
| `rho` `:148` | `1` | L | Distance resolution, px | **M** |
| `theta` `:149` | `np.pi / 180` | L | Angle resolution, 1° | **M** |
| `ANGLE_SIMILARITY_THRESHOLD_DEGREES` `:18` | `4.5` | C | `clean_lines`: drop a segment if within ≤ 4.5° (directed `atan2`) of any kept one | **M** |
| `HORIZONTAL_LINE_MAX_DY` `:20` | `10` | C | Horizontal if `\|y1 - y2\| < 10` (strict) | **M** |
| `VERTICAL_LINE_MAX_DX` `:19` | `4` | C | Vertical if `\|x1 - x2\| < 4` (strict) | **M** |
| vertical position thresholds `:251-252` | `shape[0] / 2`, `shape[1] / 2` | L | `half_height` (455.5 for D1/D2/D4, 261.5 for D3) compared to x; `half_width` (270) compared to `y1` / `x2` | **M** (see [line_detection_and_measurement.md](line_detection_and_measurement.md)) |
| `HOUGH_PLOT_LINE_COLOR` `:30` | `(0, 0, 255)` | C | Raw Hough lines on the plot's `HOUGH LINES` panel (red, BGR) | V |
| raw-line thickness `:163` | `3` | L | Same panel; not `LINE_THICKNESS` | V |
| `LINE_THICKNESS` `:23` | `3` | C | Selected horizontal and vertical lines on the result image | V |
| `MARKER_RADIUS` / `MARKER_THICKNESS` `:24-25` | `10` / `2` | C | Endpoint circles (`LINE_8`) | V |
| `FONT_SCALE` / `FONT_THICKNESS` `:26-27` | `1.2` / `3` | C | All result-image text (`FONT_HERSHEY_SIMPLEX`, `LINE_AA`) | V |
| vertical label offset `:268,270` | `(x - 150, y + 40)` | L | `Y1`/`Y2` label position | V |
| horizontal label offsets `:297-303` | `(x2 - 20, y1 - 30)`, `(x1 + 20, y1 - 30)` | L | `Y2` / `Y1` label positions | V |
| result text position `:326` | `(100, 100)` | L | `Dist = <n>px + t` | V |

### Colors (`random_color.py`)

| Name / location | Value | Kind | Controls | Effect |
|---|---|---|---|---|
| `MIN_CHANNEL_VALUE` / `MAX_CHANNEL_VALUE` `:6-7` | `120` / `255` | C | Per-channel range for `random.randint`; unseeded, so colors change every run | V |

### Diagnostic plot (`plot.py`)

The output grid is `3 × 380 + 4 × 6 = 1164` px wide and `40 + 2 × (28 + 300) + 3 × 6 = 714` px tall.

| Name / location | Value | Kind | Controls | Effect |
|---|---|---|---|---|
| `GRID_ROWS` / `GRID_COLS` `:16-17` | `2` / `3` | C | Grid shape (exactly 6 panels are passed) | V |
| `CELL_CONTENT_WIDTH` / `_HEIGHT` `:18-19` | `380` / `300` | C | Letterbox area per panel | V, P |
| `CELL_TITLE_HEIGHT` `:20` | `28` | C | Panel title bar | V |
| `SUPTITLE_HEIGHT` `:21` | `40` | C | Image-name header | V |
| `MARGIN` `:22` | `6` | C | Gutters | V |
| `BACKGROUND_COLOR` `:24` | `(245, 245, 245)` | C | Grid background | V |
| `PANEL_BACKGROUND_COLOR` `:25` | `(255, 255, 255)` | C | Behind each letterboxed image | V |
| `IMAGE_BORDER_COLOR` / `_THICKNESS` `:26-27` | `(0, 0, 0)` / `1` | C | Frame around each panel image | V |
| `TITLE_FONT`, `TITLE_FONT_SCALE`, `TITLE_FONT_THICKNESS`, `TITLE_COLOR` `:29-32` | `FONT_HERSHEY_SIMPLEX`, `0.6`, `1`, `(0, 0, 0)` | C | Panel titles | V |
| `SUPTITLE_FONT_SCALE` / `_THICKNESS` `:34-35` | `0.9` / `2` | C | Header text | V |
| panel resize `:57` | `cv2.INTER_AREA` | L | Downscaling into cells | V |
| title / header text origin `:87`, `:136` | `(4, CELL_TITLE_HEIGHT - 8)`, `(MARGIN, SUPTITLE_HEIGHT - 12)` | L | Baseline of the text | V |
| panel titles `:118-123` | `"Original"`, `"OTSU BINARY"`, `"MORPH CLOSING: 4x4"`, `"DILATION: 3x3"`, `"CANNY"`, `"HOUGH LINES"` | L | Labels. The kernel sizes in two of them are literal text, not read from the constants | V |
| output format `:151` | `<stem>.png` | L | Plot file name | IO |

### I/O and logging

| Name / location | Value | Kind | Controls | Effect |
|---|---|---|---|---|
| `PROJECT_ROOT` `folder_loop.py:15` | `src/..` (resolved) | C | Base for all paths | IO |
| `INPUT_DATASET_FOLDER` `folder_loop.py:16` | `<root>/Input/Complete_Dataset` | C | Where frames are read | IO |
| `OUTPUT_HOUGH_RESULTS_FOLDER` `folder_loop.py:17` | `<root>/Output/folder_hough_results` | C | Annotated results (`<name>.bmp`), status `ok` only | IO |
| `OUTPUT_PLOT_RESULTS_FOLDER` `folder_loop.py:18` | `<root>/Output/folder_plot_results` | C | Plots | IO |
| `OUTPUT_RESULTS_CSV` `folder_loop.py:20` | `<root>/Output/results.csv` | C | Results table, one row per processed `.bmp`, rewritten (mode `"w"`, UTF-8) every run | IO |
| `RESULTS_CSV_HEADER` `folder_loop.py:22-28` | `image`, `status`, `horizontal_y_px`, `vertical_y_px`, `contact_length_px` | C | CSV header; the row values come from `Measurement` (`measurement.py`) in the same order | IO |
| `MeasurementStatus` values `measurement.py:7-22` | `ok`, `suspect`, `no_hough_lines`, `no_horizontal_line`, `no_vertical_line`, `opencv_error`, `unreadable`, `error` | C | The CSV `status` strings; their enum order is also the order of the `Results by status` log line | IO |
| extension filter `folder_loop.py:87` | `image_path.suffix != ".bmp"` → skip | L | Which files are processed (case-sensitive) | IO |
| hidden-file prefix `folder_loop.py:83` | `"."` | L | Skipped quietly | IO |
| `LOG_DIR` `logging_config.py:9` | `<root>/Logs` | C | Log folder | IO |
| `LOG_FORMAT` `logging_config.py:11` | `%(asctime)s - %(name)s - %(levelname)s - %(message)s` | C | Log line format | IO |
| `LOG_MAX_BYTES` / `LOG_BACKUP_COUNT` `logging_config.py:12-13` | `10 MiB` / `5` | C | Rotation | IO |
| log file name `logging_config.py:25-26` | `TCCL_process_%Y-%m-%d_%H-%M-%S.log` | L | One file per run | IO |
| root level `logging_config.py:39` | `logging.INFO` | L | Verbosity | IO |

## Gotchas / conventions

- **All M values were tuned by hand** against the single dataset in `Input/Complete_Dataset/` (404 BMP frames: D1/D2/D4 at 768 × 648 and D3 at 1024 × 496). Nothing is derived from the image content. A different setup would likely need most of them re-tuned, not just `RESIZE_WIDTH`. See [known_gaps.md](known_gaps.md).
- **Coupled values:** the px thresholds (`MIN_CONTOUR_ARC_LENGTH`, Hough length and gap, the classification dx/dy, label offsets) are in resized-image pixels. Changing `RESIZE_WIDTH` rescales the image under them. Changing the crop changes `half_width` in the vertical filter. Changing the dilation iterations moves the outline outward, which shifts both detected edges.
- **Result units follow `RESIZE_WIDTH`:** reported lengths are in 1080-px-wide-image pixels. Any comparison with older runs or conversion to mm must use the same width. The native-pixel scale also differs between series (D3 frames are wider natively).
- **Hough output shape:** `detect_hough_lines` reshapes `HoughLinesP`'s output to `(N, 4)`, so the Hough parameters can be used and validated with either OpenCV 4 (`(N, 1, 4)`) or OpenCV 5 (`(N, 4)`). Note which OpenCV version a result count came from (see the 314 vs 307 counts under Validation; 307 = 302 `ok` + 5 `suspect`).
- **Stale plot titles:** `MORPH CLOSING: 4x4` / `DILATION: 3x3` (`plot.py:120-121`) do not update when the kernel constants change.
- **Validation:** unit tests do not pin any M value to real-data results. After changing one, rerun the full dataset with `./run.sh` and compare the `Results by status` log line and `Output/results.csv` with a previous run's (a full run with OpenCV 5.1.0 gives `ok` = 302, `suspect` = 5, `no_vertical_line` = 94, `no_horizontal_line` = 3: 302 result images, 404 plots, 404 CSV rows; the `clean_lines` NOTE, `hough_lines.py:172-179`, cites 314 successful measurements, measured earlier with both lines found). Also compare per-series values, not just counts, since an `ok` can be wrong (see the D3 gap in [known_gaps.md](known_gaps.md)), and spot-check the plots.
- Tests override some constants with `monkeypatch.setattr(process_image, "MORPH_CLOSE_KERNEL_SIZE", …)` (`tests/test_process_image_steps.py:70-71`). This works because they are read at call time.
- Convention: new tunables go at the top of their module as named `UPPER_CASE` constants, not inline literals. The literals listed above are existing exceptions.
