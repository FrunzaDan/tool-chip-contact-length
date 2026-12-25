# Error handling, logging and paths

Read when: you add a pipeline step, a failure path or a log line, or a run ends with an unexpected status or exit code.
Last verified: 2026-12-25, 35d6374

## Step wrapper

Each image goes through the same sequence of steps in `process_image.process_image(image_path: Path)`; `image_name` is `image_path.name`.

**Step wrapper.** Every step runs through `_run_step(step_name, image_name, func, *args, **kwargs)`. On success it returns `func`'s result. On *any* exception it logs `"<step_name> Error at <image_name>"` with the traceback (`logger.exception`) and returns the `_STEP_FAILED` sentinel. After each step up to Hough, `if result is _STEP_FAILED: return _STEP_ERROR` stops processing of that image only and returns `Measurement(MeasurementStatus.ERROR)`; the batch continues. A failed Plot step instead returns the measurement already made in step 9. The step names used in logs are `Read`, `Resize`, `Crop`, `Grayscale`, `Otsu`, `Morphological Closing`, `Dilation`, `Contours`, `Hough`, `Plot`.

A sentinel is used instead of `None` because a step may legitimately return `None` (`_read_image` on an unreadable file, and the plot step, which returns nothing). `_STEP_FAILED` is the single member of the private `Enum` `_StepFailed`. `_run_step` is typed with `ParamSpec`/`TypeVar` and returns `R | Literal[_StepFailed.STEP_FAILED]`, so after each identity check mypy narrows `result` to the step's real return type.

## Error handling

Every image is processed independently, at three layers:

1. **`_run_step`** catches any `Exception` from a step, not just `cv2.error`, since real failures often surface as plain Python exceptions. It logs it with the step, image name and traceback, then `process_image` returns `Measurement(ERROR)` for that image (or, for the Plot step, the measurement already made).
2. **`folder_loop._measure_image`** wraps each `process_image` call in `try/except Exception` → `logger.exception("Exception during image processing")`, as a backstop for anything raised outside a step, and records an `error` row. The loop then moves on.
3. **`main()`** catches exceptions escaping `process_folder` itself. Example: a missing `Input/Complete_Dataset/` makes `Path.iterdir()` raise `FileNotFoundError`, which is logged as `"An error occurred"`, and `main()` returns exit code 1; the previous `results.csv` is left untouched, because the folder is listed before the CSV is opened. Otherwise it returns 0, even if individual images failed; the per-status counts in the log and the CSV's `status` column show how many did. `End!` is logged either way.

"Soft" failures are logged rather than raised, and each has its own CSV status: an unreadable file (`unreadable`), no Hough lines (`no_hough_lines`), a horizontal/vertical line not found (`no_horizontal_line`/`no_vertical_line`), `cv2.error` while classifying or saving (`opencv_error`), and a non-positive length (`suspect`, not saved). A blur/Canny `cv2.error` and `imwrite` returning `False` are logged too but get no status of their own: the first usually ends as `no_hough_lines`, the second stays `ok`.

## Logging

- **Setup:** `main()` calls `logging_config.configure_logging()` once. It creates `Logs/` if needed, sets the root logger to INFO, clears any existing root handlers, and attaches a console `StreamHandler` (stderr) plus a `RotatingFileHandler` writing `Logs/TCCL_process_<YYYY-MM-DD_HH-MM-SS>.log` (`maxBytes` 10 MiB, 5 backups). Both use the format `%(asctime)s - %(name)s - %(levelname)s - %(message)s`.
- **Per-module loggers:** every module uses `logging.getLogger(__name__)`, so `%(name)s` is the module name (`folder_loop`, `hough_lines`, ...). It is `__main__` for `main.py`, because that file runs as a script.
- **Lazy formatting:** calls use `%`-style arguments (`logger.info("Saved %s", path)`), not f-strings, which Ruff's `G` rules enforce.
- **No import-time configuration:** importing modules creates no log files.
- **What gets logged per image:** the image number and path, `Contours detected: <n>`, `<name>: contact length = <n>px + t` (INFO, for a positive length), the saved result/plot paths, warnings for each soft failure (including the non-positive "suspect" warning with its value), ERROR with traceback for step failures, and a "Finished processing" line. The preprocessing steps (resize to dilation) log nothing on success.
- **Per run:** `Saved results table: <path>` and `Results by status: ok=.., suspect=.., ...` after the last image. The run is bracketed by `Start!` and `End!`.
- **run.sh's own log:** when launched via `run.sh`, a second file, `Logs/run_<timestamp>.log`, records the environment and dependency checks, a copy of the app's console output, and the run summary.

## Paths

- All paths are `pathlib.Path` objects anchored at `PROJECT_ROOT` (the parent of `src/`), so the app works from any working directory and on Windows, Linux and macOS. They're converted with `str()` only for `cv2.imread`/`cv2.imwrite`.
- `Output/folder_hough_results/` and `Output/folder_plot_results/` are created (`mkdir(parents=True, exist_ok=True)`) at **import** of `folder_loop`. `Output/results.csv` is created (or truncated) by `process_folder`; its parent `Output/` already exists from that import. `Logs/` is created by `configure_logging()`, and also by `run.sh`.
