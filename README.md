# Tool-Chip Contact Length

Tool-Chip Contact Length (TCCL) is a Python tool that measures the tool-chip contact length in photos of metal cutting. When a cutting tool removes metal, the chip it peels off stays in contact with the tool's face for a short distance before curling away, and that distance is the contact length. A high-speed camera captures the cutting zone frame by frame, and this tool measures that distance on every frame automatically instead of by hand.

It uses classic OpenCV image processing (thresholding, morphology, edge detection and Hough line detection) rather than machine learning, so every step can be inspected. `run.sh` sets up the environment and processes the whole dataset in one command, saving an annotated image and a diagnostic plot for each frame and a CSV table with every frame's measurement.

| Input frame (resized) | Detected edges | Measurement geometry |
|---|---|---|
| ![Input frame](Documentation/Images/Original.png) | ![Detected edges](Documentation/Images/Overlay.png) | ![Measurement geometry](Documentation/Images/Blueprint.png) |

*Illustrations from the original write-up. The real result image also carries circle markers, `Y1`/`Y2` labels and the `Dist = <n>px + t` text; see [Reading the result images](#reading-the-result-images).*

---

## Key Features

- **Batch processing:** Every `.bmp` frame in the input folder goes through the same pipeline, in sorted name order. If one frame fails, the problem is logged and the batch moves on to the next frame.
- **Classic OpenCV pipeline:** Each frame is resized to 1080 px wide, cropped to the right half (where the cutting happens), converted to grayscale and thresholded with Otsu. Morphological closing and dilation then turn the tool and chip into solid shapes, and Canny edges with contour filtering keep only their main outline.
- **Contact length measurement:** Probabilistic Hough line detection finds straight edges in that outline. The lines are de-duplicated by angle and classified into the tool's near-vertical edge and the workpiece's near-horizontal edge, and the contact length is the vertical pixel distance between their lowest points.
- **Annotated results:** For every frame where both edges were found and the length is positive, the cropped frame is saved with the two lines, their marked points and the measured length drawn on it.
- **Results table:** Every processed frame gets one row in `Output/results.csv`, with a status saying whether it was measured (and if not, why), the two edges' Y positions and the contact length.
- **Diagnostic plots:** For each frame that gets through the pipeline, a 6-panel grid (composited with OpenCV itself, no plotting library) shows the intermediate stages side by side, so you can see where a measurement went wrong.
- **One-command run script:** `run.sh` finds a Python 3.11+ interpreter, creates the project's `.venv` if there isn't one, checks the dependencies declared in `pyproject.toml` and installs any that are missing into it. It then runs the pipeline and writes a timestamped log ending in a summary of images found, results produced and how long it took.
- **Code quality checks:** `build.sh` runs Ruff (lint and format check), mypy in strict mode, and 31 pytest unit tests covering Hough line detection (with the real `cv2.HoughLinesP`), line de-duplication, line classification, the measurement and its status, the results CSV, contour filtering and the pipeline helpers.

---

## Tech Stack

- **Frontend:** N/A (command-line batch tool)
- **Backend:** Python 3.11+
- **Database / Storage:** Local files only: `.bmp` input frames, `.bmp`/`.png` outputs, one `.csv` results table, `.log` files
- **Tooling & Other:** OpenCV (`opencv-python`), NumPy, pytest, Ruff (lint and format), mypy (strict), PEP 621 `pyproject.toml`

---

## Prerequisites

- Python 3.11 or newer, with `pip` and `venv` (3.11 is the minimum because `run.sh` reads `pyproject.toml` with the standard-library `tomllib`)
- Bash, for `run.sh` and `build.sh` (macOS, Linux, or WSL/Git Bash on Windows)
- `unzip` (or any zip tool), to extract the sample dataset
- About 300 MB of free disk space: the zip is about 100 MB and the extracted frames about 200 MB

---

## Local Setup & Running

### 1. Clone the repository

```bash
git clone https://github.com/FrunzaDan/tool-chip-contact-length.git
cd tool-chip-contact-length
```

### 2. Extract the dataset

The input frames go in `Input/Complete_Dataset/`. The repo includes the sample dataset as `Input/Complete_Dataset.zip`, and the zip already contains the `Complete_Dataset/` folder, so extract it from inside `Input/`:

```bash
cd Input
unzip Complete_Dataset.zip
cd ..
```

This gives 404 frames, 8-bit grayscale `.bmp`, in four series of 101 frames each: `D1_P001.bmp` to `D4_P101.bmp`. Series D1, D2 and D4 are 768 x 648 px and D3 is 1024 x 496 px. The zip also contains a macOS `.DS_Store` file, which the program skips. The whole `Input/` folder is git-ignored apart from the zip and the `uncompress_here` placeholder, so the extracted frames never end up in a commit.

To process your own frames instead, put `.bmp` files (lowercase extension) in `Input/Complete_Dataset/`. Keep in mind that the parameters were tuned on this one dataset (see [Limitations](#limitations)).

### 3. Run

```bash
./run.sh
```

The script:

1. Finds `python3` (or `python`) on `PATH` and checks it is 3.11 or newer.
2. Creates `.venv` with it if there isn't one yet.
3. Checks each dependency in `pyproject.toml` (`opencv-python`, `numpy`) and installs any that are missing into `.venv`.
4. Runs `src/main.py`, copying its console output to `Logs/run_<timestamp>.log`.
5. Prints a summary: input images found, annotated results and diagnostic plots created by this run, where the results table is, and how long it took.

The script exits with the app's exit code: `0` when the batch ran, `1` when it could not run at all (for example, `Input/Complete_Dataset/` doesn't exist; the previous `results.csv` is then left as it was). A frame that fails on its own does not change the exit code; check the CSV's `status` column or the `Results by status` line at the end of the log.

To run it by hand instead:

```bash
python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -e .                # installs the dependencies declared in pyproject.toml
python src/main.py
```

All folder paths are resolved relative to the source files, so `main.py` can be started from any working directory. The VS Code launch configuration starts it from inside `src/`.

### 4. Configuration

There are no settings files or command-line options. Everything is a module-level constant:

| What | Where |
|---|---|
| Input and output folders, results CSV path and columns | `src/folder_loop.py` |
| Resize width, Otsu, morphology kernels and iterations, Canny and Hough thresholds | `src/process_image.py` |
| Contour blur kernel and minimum contour length | `src/contours.py` |
| Line de-duplication angle, horizontal/vertical tolerances, annotation style | `src/hough_lines.py` |
| Diagnostic grid layout | `src/plot.py` |
| Log file location, size and rotation | `src/logging_config.py` |

[`ai_docs/pipeline/parameters.md`](ai_docs/pipeline/parameters.md) explains what each one does and which ones change the measurement.

---

## API / App Usage

### Outputs

| Folder | Contents |
|---|---|
| `Output/results.csv` | One row per processed frame, in name order. Rewritten on every run. See [The results table](#the-results-table). |
| `Output/folder_hough_results/` | One annotated `.bmp` per frame with status `ok` (both edges found, positive length), with the same name as the input. It is the cropped right half of the resized frame (for example 540 x 911 px for a 768 x 648 input). |
| `Output/folder_plot_results/` | One `<frame name>.png` diagnostic grid (1164 x 714 px) per frame that got through the pipeline, saved even when no measurement could be made. |
| `Logs/` | `TCCL_process_<timestamp>.log` from the app (rotated at 10 MB, 5 backups) and `run_<timestamp>.log` from `run.sh`. |

Both `Output/` folders are created automatically, and everything they produce, `results.csv` included, is git-ignored. A new run rewrites `results.csv` and overwrites images with the same name, but does not delete older images, so a frame that no longer produces a result image may still have one from an earlier run. Empty the folders first if you want only the current run's images; the CSV always reflects the current run.

### The results table

`Output/results.csv` has one row per processed `.bmp` (skipped files get none), in sorted name order, with this header:

```
image,status,horizontal_y_px,vertical_y_px,contact_length_px
```

| Column | Meaning |
|---|---|
| `image` | File name, e.g. `D1_P001.bmp` |
| `status` | What happened to the frame (table below) |
| `horizontal_y_px` | Y of the lowest point of the horizontal (workpiece) line, if it was found |
| `vertical_y_px` | Y of the lowest point of the vertical (tool) line, if it was found |
| `contact_length_px` | `horizontal_y_px - vertical_y_px`, set only when both lines were found |

A value that wasn't measured is an empty cell. All values are in pixels of the **resized** frame (see below), and `contact_length_px` is the visible part only: the full contact length is `contact_length_px + t`.

| `status` | Meaning | Result image? |
|---|---|---|
| `ok` | Both lines found and the length is positive | yes |
| `suspect` | Both lines found but the length is zero or negative, so the lines were probably misclassified. The values are recorded. | no |
| `no_hough_lines` | No straight lines found at all | no |
| `no_horizontal_line` | No qualifying horizontal line (the vertical line's Y is still filled in if found) | no |
| `no_vertical_line` | No qualifying vertical line (the horizontal line's Y is still filled in) | no |
| `opencv_error` | OpenCV raised an error while picking the lines or saving the image | no |
| `unreadable` | The file couldn't be read | no |
| `error` | A pipeline step failed; the log has the traceback | no |

`ok` means only that both lines were found in the right order, **not** that the length is right. Check the diagnostic plots before trusting a value, especially for series D3 (see [Limitations](#limitations)).

The rows are written as the run goes, so an interrupted run keeps the rows it had already written. The log ends with a count per status, for example `Results by status: ok=302, suspect=5, no_horizontal_line=3, no_vertical_line=94`. Each `ok` frame's length is also logged as `<frame>: contact length = <n>px + t`.

On the full sample dataset (OpenCV 5.1.0), a run gives 302 `ok`, 5 `suspect`, 94 `no_vertical_line` and 3 `no_horizontal_line`: 302 result images, 404 plots and 404 CSV rows.

| Series | `ok` frames | Mean | Min | Max (px) |
|---|---|---|---|---|
| D1 | 73 | 376 | 12 | 409 |
| D2 | 101 | 243 | 203 | 274 |
| D3 | 48 | 138 | 3 | 220 |
| D4 | 80 | 241 | 131 | 301 |

### Reading the result images

Each annotated result image shows:

- the near-horizontal line (the workpiece surface) and the near-vertical line (the tool's edge), each in a random bright colour that changes from run to run;
- a circle on the lowest point of each line, labelled with its Y coordinate (`Y1: 607`, for example);
- the text `Dist = <n>px + t` in the top-left corner.

`<n>` is the Y of the horizontal line's point minus the Y of the vertical line's point. It is the part of the contact length that is visible above the workpiece surface. `t` is the cutting depth, the part of the contact below the surface. It is a constant of the cutting setup that can't be measured from the image, so you add it yourself afterwards. In the geometry drawing above, `c` is the distance the program measures (`a - b`) and `d` is `t`.

Keep in mind that:

- `<n>` is in pixels of the **resized** frame (1080 px wide), not the camera's native pixels. To get native pixels, multiply by the frame's native width divided by 1080 (768/1080 for series D1, D2 and D4, 1024/1080 for D3). Converting to millimetres also needs the camera's scale, which isn't in this repo.
- If `<n>` would be zero or negative, no image is saved: the frame is `suspect` in the CSV and the log warns about it.
- The same value is in the CSV's `contact_length_px` column.

The diagnostic grid shows, in order: `Original` (the resized full frame, not the crop), `OTSU BINARY`, `MORPH CLOSING: 4x4`, `DILATION: 3x3`, `CANNY` (the filtered contour outline) and `HOUGH LINES` (every raw Hough segment, in red, before de-duplication). If a frame has a plot but no result image, its CSV `status` says why (and so does the log): no Hough lines at all, no qualifying horizontal or vertical line, or a suspect length.

### How failures are handled

Every frame is processed on its own. Each pipeline step runs inside a wrapper that catches any exception, logs it with a traceback and the frame's name (`<step> Error at <frame>`), and stops work on that frame only. The frame's CSV row gets status `error`. Expected problems are logged without stopping the batch:

| Situation | What happens |
|---|---|
| File can't be read | Error logged, nothing saved, status `unreadable` |
| No Hough lines found, or no qualifying horizontal/vertical line | Warning logged, no result image, diagnostic plot still saved, status `no_hough_lines` / `no_horizontal_line` / `no_vertical_line` |
| Measured length `<= 0` | Warning logged, no result image, diagnostic plot still saved, status `suspect` |
| Uppercase `.BMP`, other file types | Skipped with a warning, no CSV row |
| Hidden files (e.g. `.DS_Store`), subfolders | Skipped quietly, no CSV row |
| `Input/Complete_Dataset/` missing | Whole run fails, exit code 1, previous `results.csv` kept |

### Development checks

```bash
./build.sh                # Ruff lint + format check, mypy (strict), pytest
./build.sh --skip-tests   # same, without pytest
```

`build.sh` creates `.venv` if needed, installs the project with its `dev` extra (`pip install -e '.[dev]'`) and runs the checks. It doesn't process the dataset. To run the checks by hand:

```bash
source .venv/bin/activate
pip install -e '.[dev]'
ruff check .
ruff format --check .     # drop --check to reformat
mypy
pytest
```

The `.vscode/` folder has matching tasks (a default build task that runs `./build.sh`, plus install, lint and format, type check, tests, clean caches), a debug configuration for `src/main.py`, pytest in the Test Explorer, and Ruff as the format-on-save formatter. The tasks use `.venv/bin/python`, so run `./build.sh` (or the default build task) once first to create it. More detail is in [`ai_docs/workflows/build-and-run.md`](ai_docs/workflows/build-and-run.md).

---

## Documentation

| Document | What's in it |
|---|---|
| [`Documentation/Project_Overview.md`](Documentation/Project_Overview.md) | Longer write-up: the problem, the method step by step, the design decisions |
| [`Documentation/Diagrams/TCCL_General_Flow.jpeg`](Documentation/Diagrams/TCCL_General_Flow.jpeg) | Hand-drawn flow diagram of the whole program |
| [`Documentation/Images/`](Documentation/Images/) | Example image for each pipeline stage |
| `Documentation/PDF/TCCL.pages` | The original write-up (an Apple Pages file) |
| [`ai_docs/pipeline/steps.md`](ai_docs/pipeline/steps.md) | Technical reference: the pipeline step by step with the exact OpenCV calls |
| [`ai_docs/pipeline/line-detection.md`](ai_docs/pipeline/line-detection.md) | How the two lines are chosen and the length computed |
| [`ai_docs/decisions/known-gaps.md`](ai_docs/decisions/known-gaps.md) | Known bugs, empirical workarounds and missing pieces |

---

## Limitations

- **Pixels only.** Results are in resized-frame pixels plus an unknown `t`; there is no conversion to millimetres.
- **Tuned to one dataset.** Every threshold was tuned by hand on the included dataset. A different camera, lens, framing or lighting will probably need re-tuning. The program also assumes the cutting zone is in the right half of the frame.
- **Heuristic line choice.** Each classifier takes the first qualifying line rather than the best one, and the vertical line's position check is empirical. Some frames therefore get no result or a wrong one; check the diagnostic plots.
- **Series D3 is unreliable.** 53 of its 101 frames find no tool edge, and several `ok` values are implausibly small (3–11 px against a D3 mean of 138), because a short piece of the chip outline was taken for the tool edge. Nothing in the code checks whether a positive length is plausible.
- **Exit code.** It stays `0` even if every frame fails; read the CSV or the log's `Results by status` line.
- **OpenCV versions.** `pyproject.toml` requires `opencv-python>=5.1.0.95`, but the line detection works with both OpenCV 4 and 5: `src/hough_lines.py` normalizes the different output shapes of `cv2.HoughLinesP` (OpenCV 4: `(N, 1, 4)`; OpenCV 5: `(N, 4)`). A test runs the real `HoughLinesP` to guard this.

The full list is in [`ai_docs/decisions/known-gaps.md`](ai_docs/decisions/known-gaps.md).

---

## License & Notes

Personal project with no license file.
