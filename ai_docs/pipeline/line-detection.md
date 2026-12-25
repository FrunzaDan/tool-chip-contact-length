# Step 9a: finding the two lines

Read when: you change Hough detection, line cleanup or how the horizontal and vertical line are chosen.
Last verified: 2026-12-25, 35d6374

Code: `src/hough_lines.py`. What happens with the two lines afterwards: [measurement](measurement.md).

   | Hough lines (raw) | Cleaned lines |
   |---|---|
   | ![Hough_Lines](../../Documentation/Images/Hough_Lines.png) | ![Cleaned_Lines](../../Documentation/Images/Cleaned_Lines.png) |

## Hough output shape: OpenCV 4 and 5

`cv2.HoughLinesP` returns different shapes across OpenCV versions: OpenCV 4 returns `(N, 1, 4)` and `None` when nothing is found, while OpenCV 5 (the pinned `opencv-python>=5.1.0.95`) returns `(N, 4)` and an empty array when nothing is found. `detect_hough_lines` hides this difference: it returns `None` for either "nothing found" form and otherwise reshapes to **`(N, 4)`** int32 rows of `(x1, y1, x2, y2)`. Everything downstream (`clean_lines`, the classifiers) works on `(N, 4)` / `(M, 4)` arrays only.

Hand-built Hough arrays in tests don't catch a wrong shape, which is why `tests/test_detect_hough_lines.py` runs the real `HoughLinesP`.

## Input geometry (real dataset)

The dataset has 404 8-bit BMP frames in four series of 101: D1, D2 and D4 are **768 × 648** px, and D3 is **1024 × 496** px. Step 2 resizes to 1080 px wide and step 3 keeps the right half, so `contour_image` and `original_image` are:

| Series | Native | Resized (`int(h * 1080 / w)`) | Crop (rows × cols) | `half_height` / `half_width` | 1 measured px = |
|---|---|---|---|---|---|
| D1, D2, D4 | 768 × 648 | 1080 × 911 | 911 × 540 | 455.5 / 270.0 | 768/1080 ≈ 0.711 native px |
| D3 | 1024 × 496 | 1080 × 523 | 523 × 540 | 261.5 / 270.0 | 1024/1080 ≈ 0.948 native px |

Every coordinate below is in crop space: x grows left→right and y grows **top→bottom**. Because the scale differs between series, D3 lengths are not directly comparable with D1/D2/D4 lengths in native pixels.

## How it works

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

## Gotchas / conventions

- **Directed angle in `clean_lines` is deliberate.** Normalizing to an undirected angle (mod 180) was tested and dropped 34 of 314 successful measurements (figure from the in-code NOTE, measured earlier; with OpenCV 5.1.0 the full dataset currently gives 302 `ok` + 5 `suspect`, which together are the 307 frames where both lines were found). Because dedup ignores position, the directed angle is what lets a second parallel edge survive, often the one the vertical search needs. A real fix needs position-aware dedup. See [known-gaps](../decisions/known-gaps.md).
- **Vertical position thresholds are dimensionally odd on purpose.** Re-validate on the full dataset before touching them. See [known-gaps](../decisions/known-gaps.md).
- **First match, not best match:** both classifiers return the first qualifying line in `cleaned_lines`, whose order is HoughLinesP's output order. It is not sorted by position, length or votes.
