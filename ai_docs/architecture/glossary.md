# Glossary

Read when: a machining or computer-vision term is unclear.
Last verified: 2026-12-25, 35d6374

Domain and computer-vision terms used across `ai_docs/`. Where a term maps to code, the constant or function is given. Values are from `src/` as of 2026-12-19; see [parameters](../pipeline/parameters.md) for all tunables.

## Machining domain

- **Tool-chip contact length**: the distance over which the chip stays in contact with the cutting tool's face before curling away. It affects cutting heat, tool wear and cutting forces. This program measures only its image-visible part, in pixels.
- **Tool**: the cutting tool. In the cropped frame its contact edge is the near-**vertical** line (`get_vertical_line_y_index`).
- **Chip**: the strip of metal peeled off the workpiece by the tool.
- **Workpiece**: the material being cut. Its top surface, along which the chip leaves, is the near-**horizontal** line (`get_horizontal_line_y_index`).
- **Cutting depth `t`**: the depth between the tool and the material. It is a constant of the experimental setup and is not visible as an edge in the image, so the program can't compute it. Results are labeled `Dist = <n>px + t`, and `t` is added outside the program. The `+ t` is intentional, not a bug. It is segment `d` in `Documentation/Images/Blueprint.png`.
- **Contact length (code)**: `contact_length = y_point_of_horizontal - y_point_of_vertical`, the vertical pixel distance from the bottom of the tool edge down to the workpiece line (segment `c` in the blueprint). A value `<= 0` gets status `suspect` and no result image.
- **Frame**: one still image from the high-speed camera; one `.bmp` file in `Input/Complete_Dataset/`.
- **Series (D1–D4)**: the sample dataset's four recordings, 101 frames each, named `D<series>_P<frame>.bmp`. D1, D2 and D4 are 768×648 and D3 is 1024×496, so a pixel in the resized 1080-wide frame corresponds to a different native size per series.

## Image basics

- **Pixel coordinates**: OpenCV/NumPy images are indexed `[y, x]` with the origin at the top-left, and **y grows downward**. "Lowest point" in the code means the endpoint with the *largest* y.
- **`shape`**: a NumPy image's `(height, width)` or `(height, width, channels)`. `shape[0]` is the height and `shape[1]` the width, which matters for the dimensionally odd vertical-line test (see [known-gaps](../decisions/known-gaps.md)).
- **BGR**: OpenCV's channel order (blue, green, red), not RGB. All colors in the code are BGR tuples, e.g. red is `(0, 0, 255)`.
- **Grayscale**: a single-channel 8-bit intensity image (0 = black, 255 = white).
- **Binary image / mask**: an image with only two values, here 0 and 255. White (foreground) is the bright tool/chip material.
- **`INTER_LINEAR` / `INTER_AREA`**: `cv2.resize` interpolation modes. Bilinear is used for the pipeline resize to 1080 px wide; area averaging, which suits shrinking, is used for the plot thumbnails.
- **Letterboxing**: scaling an image to fit a fixed box while keeping its aspect ratio, padding the leftover space (white in `plot.py`).

## Pipeline operations

- **Otsu's threshold (Otsu's method)**: picks the global threshold that best separates an image's histogram into two classes, by minimizing intra-class variance. With `cv2.THRESH_OTSU` the threshold argument (`0`) is ignored. Pixels above the threshold get `OTSU_MAX_VALUE = 255`.
- **Kernel / structuring element**: the small neighborhood shape a morphological operation uses. Here they are all-ones squares (`np.ones((k, k))`).
- **Iterations**: how many times a morphological operation is repeated. More iterations have a larger effect, roughly like a bigger kernel.
- **Dilation**: grows white regions. Each pixel becomes the maximum over its kernel neighborhood (`DILATION_KERNEL_SIZE = (3, 3)`, `DILATION_ITERATIONS = 8`).
- **Erosion**: the opposite of dilation; shrinks white regions using the minimum over the neighborhood. Not used directly, only inside closing.
- **Morphological closing**: dilation followed by erosion. It fills small dark holes and gaps inside white regions without growing them much overall (`MORPH_CLOSE_KERNEL_SIZE = (4, 4)`, `MORPH_CLOSE_ITERATIONS = 10`).
- **Gaussian blur**: smoothing with a Gaussian-weighted kernel, used before Canny (`(9, 9)`, sigma 1) and before Hough (`(3, 3)`, sigma 1) to suppress jagged pixels.
- **Canny edge detector**: finds edges via gradient magnitude, non-maximum suppression and **hysteresis thresholding**. Gradients above the high threshold (`CANNY_THRESHOLD_2 = 200`) are edges. Those between the low (`CANNY_THRESHOLD_1 = 100`) and high thresholds are kept only if connected to a strong edge. **Aperture size** (`CANNY_APERTURE_SIZE = 3`) is the size of the Sobel kernel used for the gradients, and must be passed as `apertureSize=`.
- **Contour**: a curve of connected boundary points, from `cv2.findContours`. `RETR_EXTERNAL` returns only outermost contours, and `CHAIN_APPROX_NONE` keeps every boundary point.
- **Arc length**: a contour's perimeter (`cv2.arcLength(contour, True)`, closed). Contours with arc length `<= MIN_CONTOUR_ARC_LENGTH = 500` px are dropped as noise.
- **Hough transform**: a voting technique for finding lines. Each edge pixel votes for every line (in `rho`, `theta` space) passing through it, and lines with enough votes are detections.
- **Probabilistic Hough transform** (`cv2.HoughLinesP`): a faster variant using a random subset of edge points. It returns finite **line segments** `(x1, y1, x2, y2)` instead of infinite lines. Its parameters:
  - `rho = 1` px and `theta = π/180` (1°): accumulator resolution.
  - `threshold`: minimum votes (`HOUGH_VOTES_THRESHOLD = 90`).
  - `minLineLength`: shortest segment kept (`HOUGH_MIN_LINE_LENGTH = 90`).
  - `maxLineGap`: the largest gap bridged within one segment (`HOUGH_MAX_LINE_GAP = 80`).

  When nothing is found it returns `None` in OpenCV 4 and an empty array in OpenCV 5. The output shape is `(N, 1, 4)` in OpenCV 4 but `(N, 4)` in OpenCV 5. `detect_hough_lines` handles both: it returns `None` for either empty form and otherwise reshapes to `(N, 4)` (see [line-detection](../pipeline/line-detection.md)).

## Line handling

- **Line cleanup / de-duplication** (`clean_lines`): drops segments whose angle is within `ANGLE_SIMILARITY_THRESHOLD_DEGREES = 4.5` of an already-kept segment's angle. The first one seen wins, and position is ignored.
- **Directed angle**: the segment angle `degrees(atan2(x2 - x1, y2 - y1))` over (-180°, 180°]. It depends on endpoint order, so a segment and its reverse differ by 180°. Note the argument order: it is measured from the +y axis, not the usual `atan2(dy, dx)`. An **undirected** angle (mod 180) would treat them as the same, but normalizing was tested and lost 34 of 314 measurements (a figure measured earlier; with OpenCV 5.1.0 the full dataset gives 302 `ok` + 5 `suspect`), so the directed angle is kept on purpose.
- **Line classification**: picking the first near-horizontal line (`|y1 - y2| < HORIZONTAL_LINE_MAX_DY = 10`) and the first near-vertical line (`|x1 - x2| < VERTICAL_LINE_MAX_DX = 4` plus a position test) from the cleaned lines.
- **Reference point**: on each classified line, the endpoint with the largest y. It is circled and labeled `Y1:`/`Y2:` on the result image.

## Outputs and code mechanics

- **Annotated result image**: the cropped frame with both lines, reference points and `Dist = <n>px + t`, saved as `Output/folder_hough_results/<name>.bmp`. It is written only for status `ok` (both lines found, length > 0).
- **Diagnostic plot**: a 2×3 grid of pipeline stages (`Original`, `OTSU BINARY`, `MORPH CLOSING: 4x4`, `DILATION: 3x3`, `CANNY`, `HOUGH LINES`), saved as `Output/folder_plot_results/<stem>.png`.
- **Results table (`Output/results.csv`)**: one row per processed `.bmp`, rewritten on every run by `folder_loop.process_folder`. Columns `image,status,horizontal_y_px,vertical_y_px,contact_length_px`; values are in resized-frame pixels, the length excludes `t`, and a value that wasn't measured is an empty cell.
- **Measurement** (`measurement.py`): the frozen dataclass `Measurement(status, horizontal_y, vertical_y, contact_length_px)` holding one frame's result, i.e. one CSV row. `measure_contact_length` returns it alongside the plot image, and `process_image` returns it to the batch loop.
- **Measurement status** (`MeasurementStatus`, a `StrEnum`): the CSV's `status` column. `ok` (both lines found, length > 0, result image saved), `suspect` (length <= 0, not saved), `no_hough_lines`, `no_horizontal_line`, `no_vertical_line`, `opencv_error` (`cv2.error` while classifying or saving), `unreadable` (`imread` returned `None`) and `error` (a step raised). `ok` does not guarantee a correct length; see the D3 gap in [known-gaps](../decisions/known-gaps.md).
- **Step / `_run_step`**: one stage of `process_image`, run through a wrapper that logs any exception with a traceback and returns `_STEP_FAILED`.
- **Sentinel (`_STEP_FAILED`)**: a unique marker value, the single member of the `_StepFailed` enum. It means "the step raised and was logged", as distinct from a step that legitimately returns `None`.
- **Soft failure**: an expected problem that is logged as a warning or error and handled without raising, e.g. no Hough lines, a line not found, or `imread` returning `None`. Most have their own measurement status.
- **Editable install**: `pip install -e '.[dev]'`, which installs dependencies plus a link back to the source tree rather than a copy.
- **PEP 621**: the standard for declaring project metadata and dependencies in `pyproject.toml`.
- **PEP 668**: the "externally managed environment" rule that makes Homebrew/distro Pythons refuse a global `pip install`, which is why everything goes into `.venv`.
