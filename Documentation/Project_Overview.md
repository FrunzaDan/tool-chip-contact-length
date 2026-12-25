# Tool-Chip Contact Length: Project Overview

## What is it?

Tool-Chip Contact Length (TCCL) is a small Python program that **measures a distance in photos of metal being cut**.

When a cutting tool (on a lathe, for example) removes metal, the strip of metal it peels off, the **chip**, slides along the face of the tool for a short distance before curling away. That distance is called the **tool-chip contact length**. It matters in machining research because it affects heat, tool wear and cutting forces.

A high-speed camera films the cutting zone, producing hundreds of still frames. Measuring the contact length on each frame by hand would take hours. This program does it automatically: it reads every frame, finds the edge of the tool and the surface of the workpiece, measures the distance between them in pixels, and collects every frame's result in one CSV table.

It uses **classic image processing** (OpenCV) rather than machine learning, so every step can be seen and checked.

## Why it exists

The goal is to replace a slow, manual measurement on hundreds of frames with an automatic one. It was also a good way to learn practical computer vision: thresholding, morphology, edge detection and line detection, and how to tune them so they work reliably on real, noisy photos.

The original write-up is in `Documentation/PDF/TCCL.pages` (an Apple Pages file). The overall flow is sketched in [`Diagrams/TCCL_General_Flow.jpeg`](Diagrams/TCCL_General_Flow.jpeg), a hand-drawn diagram that matches the code's structure: `main` → folder loop → per-image processing → Canny contours → Hough lines → contact length → save the result and the plot.

---

## The big picture

```
Input/Complete_Dataset/*.bmp          (high-speed camera frames)
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│  For each frame, in name order:                                 │
│                                                                 │
│   read → resize → keep right half → grayscale → black & white   │
│        → fill holes → thicken → trace outline                   │
│        → find straight lines → pick tool edge + workpiece edge  │
│        → measure the distance                                   │
└─────────────────────────────────────────────────────────────────┘
          │                                 │                              │
          ▼                                 ▼                              ▼
Output/folder_hough_results/        Output/folder_plot_results/     Output/results.csv
  annotated frame with the            6-panel diagnostic image        one row per frame:
  lines and the measurement           showing the stages              status + values

                     + Logs/ (what happened, frame by frame)
```

There is no web page, server or database. It's a command-line batch job: files in, files out.

---

## The data

The repo includes the dataset used to develop and tune the program, as `Input/Complete_Dataset.zip` (about 100 MB, about 200 MB once extracted). It holds 404 frames, named `D1_P001.bmp` to `D4_P101.bmp`: four series (D1 to D4) of 101 frames each. They are 8-bit grayscale bitmaps, 768 x 648 px for series D1, D2 and D4 and 1024 x 496 px for D3.

In every frame the camera looks at the cutting zone from the side. The workpiece is the bright, grainy area at the bottom, the tool is the bright block on the right, and the chip is the jagged bright strip along the tool's left face, with dark background above the workpiece.

![A frame from the dataset, after resizing](Images/Original.png)

---

## The building blocks

All the code is in `src/`:

| File | Main function | What it does |
|---|---|---|
| `main.py` | `main()` | The starting point. Sets up logging, processes the whole folder, and returns exit code 0, or 1 if the batch couldn't run. |
| `folder_loop.py` | `process_folder()` | Goes through every `.bmp` in the input folder, in sorted order, hands each one to the pipeline, and writes each frame's result as a row of `Output/results.csv`. Holds the folder paths and creates the output folders. |
| `measurement.py` | `Measurement` | The record of one frame's result: a status (`ok`, `suspect`, `no_vertical_line`, ...) and the measured values. One `Measurement` is one CSV row. |
| `process_image.py` | `process_image()` | The per-frame pipeline: read, resize, crop, grayscale, threshold, closing, dilation, then the contour, line and plot steps. Each step is wrapped so a failure stops only that frame. Returns the frame's `Measurement`. Holds most of the tuning numbers. |
| `contours.py` | `get_contours()` | Blurs the shape, finds its edges with Canny, and keeps only the long outlines (dropping small specks). |
| `hough_lines.py` | `measure_contact_length()` | Finds straight lines, removes duplicates, picks the tool edge and the workpiece edge, measures the distance, and saves the annotated result. Returns the plot image and the `Measurement`. |
| `plot.py` | `save_entire_process_plot()` | Builds the 6-panel diagnostic image for each frame. |
| `logging_config.py` | `configure_logging()` | Sends log messages to the console and to a rotating log file. |
| `random_color.py` | `random_line_color()` | Picks a bright random colour for the annotations. |

The 31 unit tests (in 8 files) live in `tests/`.

---

## How a frame is processed

Each step below has an example image in `Documentation/Images/`. The numbers are the values used in the code.

| # | Step | In plain words | Example |
|---|---|---|---|
| 1 | **Read** | Load the `.bmp` file. | |
| 2 | **Resize** | Scale it to 1080 px wide, keeping its proportions, so all the later pixel numbers work the same whatever the camera resolution. | [Original](Images/Original.png) |
| 3 | **Crop** | Keep only the right half, where the cutting happens. | [Half](Images/Half.png) |
| 4 | **Grayscale** | Make sure there is a single brightness channel; the next steps need nothing else. | |
| 5 | **Black & white (Otsu)** | Turn the image into pure black and white. Otsu's method picks the best brightness cut-off automatically. | [Binary](Images/Binary.png) |
| 6 | **Fill holes (closing)** | Patch the small dark specks inside the white shapes (4 x 4 kernel, 10 iterations), so each becomes one solid blob. | [Noise reduction](Images/Noise_Reduction.png) |
| 7 | **Thicken (dilation)** | Grow the white shapes a little (3 x 3 kernel, 8 iterations), sealing thin gaps along their edges. | [Dilation](Images/Dilation.png) |
| 8 | **Trace the outline (Canny + contours)** | Blur (9 x 9), find edges with Canny (thresholds 100 and 200), and keep only outlines longer than 500 px, throwing away small noise. | [Canny](Images/Canny.png) |
| 9 | **Find straight lines (Hough)** | Look for straight segments in the outline with the probabilistic Hough transform (90 votes, at least 90 px long, gaps up to 80 px bridged). | [Hough lines](Images/Hough_Lines.png) |
| 10 | **Clean up the lines** | Lines within 4.5° of an already-kept line are treated as duplicates, leaving a handful of distinct lines. | [Cleaned lines](Images/Cleaned_Lines.png) |
| 11 | **Pick the two edges** | The first nearly **horizontal** line (less than 10 px rise) is the workpiece surface. The first nearly **vertical** line (less than 4 px drift) in the right-hand part of the crop is the tool's edge. | |
| 12 | **Measure** | Take the lowest point of each line and subtract their heights. If the result is positive, draw both lines, their points and the result on the cropped frame, and save it. Either way, record the outcome for the results table. | [Overlay](Images/Overlay.png) |
| 13 | **Diagnostic plot** | Put six stages side by side in one image, so a bad measurement is easy to trace back. | |

The example images are illustrations from the original write-up. The real result image (step 12) also draws a circle on each line's lowest point, labelled with its Y coordinate, and draws the lines in random bright colours rather than red.

The position test for the vertical line (step 11) is empirical. It compares coordinates against half the image size in a way that looks mixed up, but the "correct" version was tested and rejected the real tool edge. [`ai_docs/pipeline/line-detection.md`](../ai_docs/pipeline/line-detection.md) explains exactly what it does.

### The measurement itself

```
contact_length = y (lowest point of the horizontal line) − y (lowest point of the vertical line)     in pixels
```

Image Y coordinates grow downwards, so this is positive when the tool edge's lowest point is above the workpiece surface, as it should be.

![Measurement geometry](Images/Blueprint.png)

In the drawing above:

- `a` is the distance from the top of the frame down to the workpiece surface (the horizontal line);
- `b` is the distance from the top of the frame down to the lowest point of the tool's edge (the vertical line);
- `c = a − b` is what the program measures;
- `d` is the part of the contact below the workpiece surface, down to the tool tip.

`d` is the **cutting depth**, `t`, a fixed value from the experiment's setup that can't be measured from the image. The full contact length is therefore `c + t`, and the result is written on the image as `Dist = <c>px + t`; `t` is added afterwards, outside the program.

Two things to keep in mind when using the numbers:

- The pixels are those of the **resized** frame (1080 px wide). One of them is 768/1080 of a native camera pixel for series D1, D2 and D4, and 1024/1080 for D3. Turning pixels into millimetres needs the camera's scale, which comes from the experiment setup and isn't in the repo.
- Every frame's outcome is in `Output/results.csv`: the frame name, a status, the two lines' heights and the length (empty where nothing was measured). Only frames with status `ok` get a result image. Each `ok` length is also written to the log.
- `ok` only means both lines were found in the right order. It doesn't prove the length is right. Series D3 in particular gives some impossibly small values (3 to 11 px, against an average of 138 px for D3), because a short piece of the chip's outline was taken for the tool's edge. The diagnostic plots show when that happened.

On the full dataset, a run gives 302 `ok` frames, 5 `suspect` ones (all in D1), 94 with no tool edge found (`no_vertical_line`) and 3 with no workpiece surface found (`no_horizontal_line`). The average `ok` length is 376 px for D1, 243 px for D2, 138 px for D3 and 241 px for D4.

### When something goes wrong

Every step runs inside a small wrapper that catches any exception, logs it with a traceback and the frame's name, and stops work on that frame only. The batch moves on to the next frame, so one odd frame never stops the run. The cases the program expects are logged as warnings or errors without a traceback:

- **Unreadable file:** logged and skipped; nothing is saved, and its CSV status is `unreadable`.
- **No straight lines found, or only one of the two edges found:** no result image, but the diagnostic plot is still saved, so you can see why. The CSV status says which (`no_hough_lines`, `no_horizontal_line`, `no_vertical_line`), and the height of the edge that was found is still recorded.
- **Length zero or negative:** no result image; a warning in the log, and status `suspect` in the CSV with the values (most likely the wrong lines were picked).
- **A step crashes:** status `error`; the log has the traceback.
- **Hidden files** such as `.DS_Store` and subfolders are skipped quietly; other files, including `.BMP` with an uppercase extension, are skipped with a warning. Skipped files get no CSV row.

At the end, the log counts the frames per status. Only a problem with the batch itself, such as a missing `Input/Complete_Dataset/` folder, makes the program exit with code 1; in that case the previous `results.csv` is left untouched.

---

## Input, output and storage

| | Where | What |
|---|---|---|
| **Input** | `Input/Complete_Dataset/` | `.bmp` frames from the high-speed camera, extracted from `Input/Complete_Dataset.zip`. |
| **Output** | `Output/results.csv` | One row per processed frame: `image,status,horizontal_y_px,vertical_y_px,contact_length_px`. Rewritten on every run, and written row by row, so an interrupted run keeps what it had done. |
| **Output** | `Output/folder_hough_results/` | One annotated `.bmp` per frame with status `ok`, with the same name as the input. It shows the cropped right half of the resized frame. |
| **Output** | `Output/folder_plot_results/` | One 6-panel `.png` (1164 x 714 px) per frame that got through the pipeline, named after the frame. |
| **Logs** | `Logs/` | `TCCL_process_<timestamp>.log` from the program (every step, every warning; rotated at 10 MB) and `run_<timestamp>.log` from `run.sh` (setup, the program's console output, and a summary). |

The output folders are created automatically. A new run rewrites `results.csv` and overwrites images with the same name, but doesn't delete old images. The extracted frames, all outputs (including `results.csv`) and the logs are git-ignored.

The diagnostic plot's six panels are: `Original` (the whole resized frame), `OTSU BINARY`, `MORPH CLOSING: 4x4`, `DILATION: 3x3`, `CANNY` (the filtered outline) and `HOUGH LINES` (every raw line in red, before the duplicates are removed).

---

## Packages and tools, and why they're used

| Package / tool | Why |
|---|---|
| **Python 3.11+** | The language. 3.11 or newer is needed because `run.sh` reads `pyproject.toml` with the built-in `tomllib` module, and `pyproject.toml` declares the same minimum. |
| **`opencv-python`** (OpenCV) | All the image processing: reading and writing images, resizing, thresholding, morphology, Canny edges, contours, Hough lines and drawing. It also builds the diagnostic plots. |
| **`numpy`** | OpenCV images are NumPy arrays; used for the kernels and array maths. |
| **`pytest`** | Unit tests for line detection (with the real `cv2.HoughLinesP`), line cleanup, line classification, the measurement and its status, the results CSV, contour filtering and the pipeline helpers. |
| **`ruff`** | Linting and formatting, with a broad rule set (naming, docstrings, pathlib, logging style, security). |
| **`mypy`** (strict mode) | Type checking of `src/`. |
| **`pyproject.toml`** | One file listing the dependencies (instead of `requirements.txt`) and configuring pytest, Ruff and mypy. |

The diagnostic plots used to be drawn with Matplotlib. Profiling showed that saving the Matplotlib figure took about 94% of the time per image, so they're now assembled with OpenCV directly (resize each stage, tile them, write the titles).

---

## Setting it up (for future me)

### What you need

- Python 3.11 or newer, with `pip`
- Bash (macOS, Linux, or WSL / Git Bash on Windows)
- `unzip`

### First time

```bash
cd Input
unzip Complete_Dataset.zip       # creates Input/Complete_Dataset/
cd ..
```

### Run it

```bash
./run.sh
```

It finds a suitable Python, creates `.venv` if needed, installs any missing dependencies from `pyproject.toml` into it, runs the program and prints a summary at the end: images found, results and plots produced by this run, where the results table is, and how long it took. It exits with the program's exit code.

To run it by hand instead:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .                 # the dependencies from pyproject.toml
python src/main.py               # works from any directory
```

### Check the code

```bash
./build.sh               # Ruff (lint + format check), mypy, pytest; --skip-tests skips pytest
```

It doesn't process the dataset; it only checks the code. The details of `run.sh`, `build.sh` and the VS Code setup are in [`ai_docs/workflows/build-and-run.md`](../ai_docs/workflows/build-and-run.md).

### Where to change things

| To change… | Look in… |
|---|---|
| Input / output folders, results CSV | Constants at the top of `src/folder_loop.py` |
| Resize width, kernel sizes, iterations, Canny and Hough thresholds | Constants at the top of `src/process_image.py` |
| Contour blur and minimum outline length | `src/contours.py` |
| Duplicate-line angle, horizontal / vertical tolerances, annotation style | `src/hough_lines.py` |
| What each tuning number does | [`ai_docs/pipeline/parameters.md`](../ai_docs/pipeline/parameters.md) |

### OpenCV version

`pyproject.toml` requires `opencv-python>=5.1.0.95`, but the program works with both OpenCV 4 and 5. The two versions return `cv2.HoughLinesP`'s lines in different shapes (`(N, 1, 4)` and `(N, 4)`), and `src/hough_lines.py` converts both to the same `(N, 4)` form. A unit test runs the real `HoughLinesP` to make sure this keeps working.

---

## Decisions and why I made them

- **Classic image processing, not machine learning.** It needs no training data, and every step is explainable. With OpenCV each stage produces a picture you can look at, so it's clear why a frame was measured the way it was.
- **Crop to the right half.** In this camera setup the cutting zone is always on the right side, so analysing the left half only adds noise and time.
- **Resize everything to 1080 px wide first.** The kernel sizes and line thresholds are in pixels; a fixed width makes them behave the same on every frame, even across series with different resolutions.
- **Heavy closing and dilation.** Raw frames are noisy and the edges are jagged. Making the shape solid first gives Canny one clean outline to follow instead of hundreds of small fragments.
- **Keep going when a frame fails.** In a batch of hundreds of frames, a few will always be blurry or unusual. Logging and skipping them is more useful than stopping the run.
- **Record every frame, not just the successes.** The results table has a row and a status for every frame, so failures can be counted and filtered instead of inferred from missing images. A suspect (non-positive) length is recorded there but not saved as a result image, so it can't be mistaken for a real one.
- **A diagnostic plot for every frame.** When a number looks wrong, you can see at a glance which stage went off.
- **Line angles keep their direction.** When removing duplicate lines, a line and its reverse count as different angles. Treating them as the same was tested and lost 34 of 314 measurements. (That figure was measured earlier; with OpenCV 5.1.0 the full dataset finds both lines on 307 frames: 302 `ok` and 5 `suspect`.)
- **Leave `t` out.** The cutting depth is a known constant of each experiment, which can't be measured from the image, so the program reports the visible part and labels the rest as `+ t`.
- **Plain scripts, not an installable package.** It's run as `src/main.py`, and `pyproject.toml` only describes dependencies and tool settings.

---

## Limitations

- Results are in pixels of the resized frame, plus an unknown `t`. There is no conversion to millimetres.
- `ok` doesn't mean correct. Series D3 has many frames with no tool edge found and some implausibly small values, and nothing checks whether a positive length is plausible.
- The exit code is 0 even if every frame fails; the CSV and the log's per-status counts show how many did.
- Every threshold was tuned by hand on this one dataset. Another camera, framing or lighting would probably need re-tuning.
- Each edge is the *first* line that qualifies, not the best one, and the duplicate removal looks only at angles, not positions. Some frames get no result or a suspect one, which is why the diagnostic plots exist.
- The full list, with the reasoning behind each item, is in [`ai_docs/decisions/known-gaps.md`](../ai_docs/decisions/known-gaps.md).

---

## Interesting bits

- **The results are visual.** You can flick through `Output/folder_hough_results/` like a flip-book and watch the measured contact length change from frame to frame. For numbers, open `Output/results.csv` in a spreadsheet.
- **Cross-platform.** All paths use `pathlib` and are resolved relative to the source files, so the same code runs on macOS, Linux and Windows from any working directory. Hidden files such as `.DS_Store` are skipped quietly.
- **Thorough logs.** Every step of every frame is logged, including why a frame produced no result, so a run can be checked afterwards without running it again.

## Glossary

| Term | Meaning |
|---|---|
| Chip | The strip of metal removed by the cutting tool. |
| Contact length | How far the chip stays in contact with the tool's face. |
| Frame | One still image from the high-speed camera. |
| Otsu threshold | A method that picks the best brightness cut-off to turn a gray image into black and white. |
| Morphological closing / dilation | Operations that fill small holes and grow white areas in a black-and-white image. |
| Canny | A widely used edge-detection method. |
| Contour | The outline of a white shape, traced as a chain of points. |
| Hough transform | A method for finding straight lines in an image of edges. |
| `t` | The cutting depth, a constant from the experiment, added to the measured pixel distance. |

For the step-by-step technical walkthrough see [`ai_docs/pipeline/steps.md`](../ai_docs/pipeline/steps.md), and for line detection in detail see [`ai_docs/pipeline/line-detection.md`](../ai_docs/pipeline/line-detection.md).
