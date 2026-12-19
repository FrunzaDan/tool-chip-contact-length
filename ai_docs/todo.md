# Documentation TODO

Tracks which concepts have their own doc in `ai_docs/` and which are still undocumented. Per [learning_approach.md](learning_approach.md), when a Pending item gets a doc, move it to Documented and link it from [index.md](index.md).

## Documented

| Concept | Doc | Notes |
|---|---|---|
| Pipeline overview, steps 1–10 with images, the batch loop and `Output/results.csv`, measurement statuses, logging, error handling, test suite, file-skipping rules | [index.md](index.md) | Entry point for every session |
| Hough detection, `clean_lines`, line classification, contact-length calculation, the returned `Measurement` | [line_detection_and_measurement.md](line_detection_and_measurement.md) | |
| Every tunable constant, and whether it affects the measurement | [pipeline_parameters.md](pipeline_parameters.md) | |
| `run.sh`, `build.sh`, `pyproject.toml` tool config, VS Code tasks/launch/settings | [dev_environment.md](dev_environment.md) | |
| Known bugs, empirically tuned code, missing features | [known_gaps.md](known_gaps.md) | The OpenCV 5.x shape bug, the missing results table and the saved non-positive lengths are in its Resolved list. New high-impact gap: unreliable D3 measurements |
| Domain and CV terminology | [glossary.md](glossary.md) | |
| How this knowledge base is maintained | [learning_approach.md](learning_approach.md) | |

## Pending

Areas present in the code (or repo) without a dedicated doc. Some are summarized in `index.md` but would benefit from a deeper page.

- **`plot.py` compositing internals.** `_to_bgr` (gray → BGR), `_resize_to_fit` (aspect-preserving `INTER_AREA` scale, centered on a white canvas, 1 px border drawn *inside* the image edge), `_make_panel` (28 px title bar + 380×300 cell), and the grid math (`GRID_COLS * panel_width + (GRID_COLS + 1) * MARGIN` → 1164×714 px). Also the history: the Matplotlib → OpenCV switch and the "~94% of time in `savefig()`" profiling claim, for which no benchmark is checked in.
- **Logging in depth.** `configure_logging()` details are in `index.md` → Logging. Missing: the full catalogue of log messages per module and level (useful for grepping a run's log), how `RotatingFileHandler` behaves with a new timestamped file per run (rotation only kicks in within one run past 10 MiB), and the correlation between `run.sh`'s run log and the app's process log.
- **Test suite conventions.** Per-file coverage is in `index.md` → Test suite. Missing: conventions for new tests (synthetic arrays, `monkeypatch` of module constants and functions, `caplog` on a named logger), and a plan for an end-to-end test on a small fixture frame.
- **Batch loop and run lifecycle** (`folder_loop.py`, `main.py`). The CSV writing and status summary are now in `index.md` → Batch loop and results table. Still spread across `index.md` and `known_gaps.md`: the order of the skip rules, image numbering, the module-level `mkdir`, exit-code semantics, and the `folder_loop` ↔ `hough_lines`/`plot` import cycle.
- **Result-image annotation layout** (`_draw_point_label`, `save_result_image`). Inline label offsets (`-150, +40` for vertical; `±20, -30` for horizontal), which endpoint gets labeled when `y1 == y2`, and the random per-annotation colors.
- **Dataset.** The four series D1–D4 (101 frames each; native sizes 768×648 and 1024×496 for D3), what each series represents (cutting conditions are unknown, ask the user), and the frame naming `D<n>_P<frame>.bmp`. The per-series results of a full run (counts, mean/min/max, failures) are in `index.md` and `known_gaps.md`; why D3 behaves so differently (its geometry after dilation) deserves its own page, with example plots.
- **Documentation assets.** What `Documentation/PDF/TCCL.pages` (the original write-up) and `Documentation/Diagrams/TCCL_General_Flow.jpeg` contain, and whether the example images in `Documentation/Images/` still match the current output (they are screenshots, not generated files).
- **Pixel-to-physical calibration.** Not implemented. It would need each series' scale (mm/px in native resolution) and the resize factor, plus the cutting depth `t`.
