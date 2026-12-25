# Overview

Read when: you are new to the project, or need the module layout, the call order or the import rules.
Last verified: 2026-12-25, 35d6374

## In plain English

When a lathe or milling tool cuts metal, the chip it peels off stays in contact with the tool's face for a short distance before curling away. That distance is the **tool-chip contact length**. A high-speed camera photographs the cutting zone, and this program measures that distance automatically, in pixels, from each photo.

It works the way you might do it by hand with tracing paper. It turns the photo black-and-white so the tool and chip stand out from the background, then cleans up the shape so its edge is one smooth line instead of a noisy, jagged one. It finds the two straight edges that matter (the flat edge of the workpiece/chip, and the edge of the tool) and measures the vertical gap between them. The steps, with pictures, are in [steps](../pipeline/steps.md). Unfamiliar terms are defined in [glossary](glossary.md).

## Overview

This application measures the **tool-chip contact length** in metal-cutting frames taken by a high-speed camera. It uses classic computer vision (OpenCV, no machine learning) to isolate the cutting tool and the chip in each frame, detect two straight edges (a near-horizontal chip/workpiece edge and a near-vertical tool edge), and report the vertical pixel distance between them.

The program is a batch pipeline. It loops over every `.bmp` in one input folder, runs each through the same pipeline, and writes up to two files per image plus one row of a results table:

- An annotated result image with the two detected lines, their reference points and the text `Dist = <n>px + t`. It is written only when both lines were found and the length is positive.
- A 6-panel diagnostic plot of the intermediate stages, for visual checking and debugging. It is written whenever the pipeline reaches its last step, including frames where the measurement failed.
- One row in `Output/results.csv` for every processed `.bmp`: its status (`ok`, `suspect`, `no_vertical_line`, ...), the two reference points' y and the contact length, with empty cells for values that weren't measured. The CSV is rewritten on every run.

Measurements are in pixels of the **resized, 1080 px-wide** frame. The dataset has 4 series of 101 frames (`D1_*`–`D4_*`): D1, D2 and D4 are 768×648 natively and D3 is 1024×496. One pixel therefore maps to a different native size per series (×768/1080 vs ×1024/1080). No pixel-to-mm calibration is applied. The values are collected in `Output/results.csv` (see [step 9](../pipeline/line-detection.md) and [Batch loop and results table](../pipeline/results.md)), and each positive length is also logged at INFO as `<image>: contact length = <n>px + t`. A status of `ok` means only that both lines were found and the length is positive, not that the length is right: series D3 in particular gives implausibly small values on some frames (see [known-gaps](../decisions/known-gaps.md)). See [`Documentation/Diagrams/TCCL_General_Flow.jpeg`](../../Documentation/Diagrams/TCCL_General_Flow.jpeg) for the original flow diagram.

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

Module imports: `main` → `folder_loop`, `logging_config`; `folder_loop` → `process_image`, `measurement`; `process_image` → `contours`, `hough_lines`, `plot`, `measurement`; `hough_lines` → `folder_loop` (for the output path), `random_color`, `measurement`; `plot` → `folder_loop`. `measurement` imports nothing from the project, so it adds no edge to the cycle. The `hough_lines`/`plot` → `folder_loop` back-edge is an import cycle. It works only because the constants are read at call time, not import time (see [known-gaps](../decisions/known-gaps.md)).

There is no shared state between images. The only aggregate output is `Output/results.csv`, written by `folder_loop` from the `Measurement` each frame returns, plus the per-status counts in the log. Each frame produces at most one annotated image, one plot, one CSV row, and its log lines.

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
