# Pipeline steps 1-8 and 10

Read when: you change reading, resizing, cropping, thresholding, morphology, contours or the diagnostic plot.
Last verified: 2026-12-25, 35d6374

> The example images below are screenshots from the original write-up (`Documentation/Images/`). They illustrate each stage but are not files the current code writes. In particular, no "cleaned lines" image is produced.

### 1. Read

`_read_image(image_path)` loads the file with `cv2.imread(str(image_path))` as 8-bit BGR. `cv2.imread` doesn't raise on failure; it returns `None` for a missing, corrupt or unsupported file. `process_image` checks that case explicitly and logs `"Could not read image (missing, corrupt, or unsupported format): <name>"` at ERROR, then returns `Measurement(MeasurementStatus.UNREADABLE)`. No result image or plot is produced.

### 2. Resize

`_resize_to_fixed_width` resizes to a fixed width of `RESIZE_WIDTH = 1080` px, with height `int(h * 1080 / w)` and `cv2.INTER_LINEAR`. All later pixel thresholds and kernel sizes assume this scale, whatever the camera's native resolution.

| Original |
|---|
| ![Original](../../Documentation/Images/Original.png) |

### 3. Crop (right half)

*In plain terms: throw away the left half of the photo. The cutting action always happens on the right side of the frame, so there's no point analyzing the rest.*

`_crop_right_half` keeps columns `shape[1] // 2` onward. In this camera setup the tool-chip interface is always on the right, so cropping removes irrelevant background and halves the pixels to process. The crop is returned as a real copy (`.copy()`), not a NumPy view. Step 9 draws its annotations onto this image, and they must not leak into the resized image shown in the diagnostic plot's `Original` panel.

| Cropped (half) |
|---|
| ![Half](../../Documentation/Images/Half.png) |

### 4. Grayscale

`_convert_to_grayscale` applies `cv2.cvtColor(..., COLOR_BGR2GRAY)` to produce the single-channel image that thresholding expects.

### 5. Otsu threshold

*In plain terms: turn the gray photo into pure black and white, letting the computer pick the best cutoff point automatically instead of guessing a fixed brightness value.*

`_apply_otsu_threshold` calls `cv2.threshold(image, 0, OTSU_MAX_VALUE, THRESH_BINARY | THRESH_OTSU)`. Otsu's method picks a global threshold from the histogram (the `0` passed in is ignored), and pixels above it become `OTSU_MAX_VALUE` (255), the rest 0. This separates the bright tool/chip material from the dark background.

| Binary |
|---|
| ![Binary](../../Documentation/Images/Binary.png) |

### 6. Morphological closing

*In plain terms: patch up tiny holes or speckles inside the white shape so it's one solid blob instead of a shape full of little dark dots.*

`_apply_morphological_closing` runs `cv2.morphologyEx(MORPH_CLOSE)` with a 4×4 all-ones kernel (`MORPH_CLOSE_KERNEL_SIZE`) for 10 iterations (`MORPH_CLOSE_ITERATIONS`). This fills small dark holes inside the bright regions, producing solid shapes for the tool and chip.

| Noise reduction (closing) |
|---|
| ![Noise_Reduction](../../Documentation/Images/Noise_Reduction.png) |

### 7. Dilation

*In plain terms: fatten up the white shape a bit more, so any remaining thin gaps along its edge get sealed shut before we try to trace that edge.*

`_apply_dilation` runs `cv2.dilate` with a 3×3 all-ones kernel (`DILATION_KERNEL_SIZE`) for 8 iterations (`DILATION_ITERATIONS`). It grows the white regions further, sealing remaining gaps along the contact zone so the edge traced next is continuous.

| Dilation |
|---|
| ![Dilation](../../Documentation/Images/Dilation.png) |

### 8. Contours / Canny edges (`contours.py`)

*In plain terms: trace the outline of the solid white blob as a clean line, and throw away any tiny stray outlines that are just leftover noise.*

`get_contours(dilated_image, CANNY_THRESHOLD_1, CANNY_THRESHOLD_2, CANNY_APERTURE_SIZE)` raises `ValueError("No valid Dilation Image provided.")` if given `None`, which `_run_step` turns into a `Contours` step failure. Otherwise:
1. Gaussian blur, `CONTOUR_BLUR_KERNEL_SIZE = (9, 9)`, sigma `CONTOUR_BLUR_SIGMA = 1`, smooths the mask boundary.
2. `cv2.Canny(blurred, 100, 200, apertureSize=3)` extracts edges. The aperture must be passed by keyword, because Canny's 4th positional parameter is the `edges` output buffer. Passed positionally, `CANNY_APERTURE_SIZE` would be silently ignored.
3. `cv2.findContours(canny, RETR_EXTERNAL, CHAIN_APPROX_NONE)` finds the outermost contours.
4. Only contours with closed arc length `> MIN_CONTOUR_ARC_LENGTH` (500 px) are drawn, white (255) and 2 px thick, onto a black **single-channel** image the size of the mask. Short noise contours are discarded. It logs `"Contours detected: <n>"`, where n counts all contours found, not just the kept ones.

If the blur or Canny call raises `cv2.error`, it is logged at ERROR and the (still blank) contour image is returned. The pipeline continues and the Hough step then finds no lines. A failure in `findContours`/`drawContours` is *not* caught here and becomes a `Contours` step failure.

| Canny / contours |
|---|
| ![Canny](../../Documentation/Images/Canny.png) |

### 10. Diagnostic plot (`plot.py`)

`save_entire_process_plot(resized_image, otsu_thresholded_image, morph_closed_image, dilated_image, contour_image, hough_image_plot, image_name)` assembles a 2×3 grid with these panels:

| Column 1 | Column 2 | Column 3 |
|---|---|---|
| `Original` (the resized **full** frame, not the crop, so no annotations) | `OTSU BINARY` | `MORPH CLOSING: 4x4` |
| `DILATION: 3x3` | `CANNY` (actually the filtered contour image) | `HOUGH LINES` (raw segments in red) |

The image name is the grid's title. Each panel is a 28 px title bar over a 380×300 cell. Grayscale images are converted to BGR, scaled to fit with the aspect ratio preserved (`INTER_AREA`), centered on white (letterboxed), and framed with a 1 px black border. Panels are tiled with 6 px gutters on a light-gray background, giving a 1164×714 px canvas. The panel titles are hardcoded strings, so `4x4`/`3x3` won't follow kernel changes. The grid is saved as `Output/folder_plot_results/<image_stem>.png`. A `cv2.error` or `False` from `imwrite` is logged at ERROR, not raised.

The grid is composited with OpenCV (resize + tile + `cv2.putText`) rather than Matplotlib, which is no longer a dependency. Per the function's docstring, profiling showed Matplotlib's `savefig()` alone took ~94% of total per-image processing time, and the OpenCV version produces the same grid in roughly a quarter of the time. That figure comes from the docstring; no benchmark is checked in.

After a successful plot step, `process_image` logs `"Finished processing image [<name>]"` and a `--------------------` separator, then returns the measurement. If the plot step fails, it returns the same measurement without those two lines, so a plot failure never changes the CSV row.

Helpers: `_to_bgr` (gray to BGR), `_resize_to_fit` (keeps the aspect ratio, `INTER_AREA`, centred on white, 1 px border drawn *inside* the image edge), `_make_panel` (title bar + cell). Canvas width is `GRID_COLS * panel_width + (GRID_COLS + 1) * MARGIN`.
