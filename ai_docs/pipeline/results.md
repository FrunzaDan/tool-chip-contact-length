# Batch loop and results table

Read when: you change which files are processed or what `Output/results.csv` holds, or you compare a run with the known results.
Last verified: 2026-12-25, 35d6374

`folder_loop.process_folder()`:

1. Lists and sorts `INPUT_DATASET_FOLDER.iterdir()` **before** opening the CSV. A missing input folder therefore raises `FileNotFoundError` (exit code 1) without overwriting the previous `Output/results.csv`.
2. Opens `OUTPUT_RESULTS_CSV` (`Output/results.csv`) with mode `"w"`, `newline=""`, UTF-8, and writes the header `RESULTS_CSV_HEADER`: `image,status,horizontal_y_px,vertical_y_px,contact_length_px`.
3. For each entry, applies the skip rules (see [Cross-platform notes](#which-files-are-skipped)), then calls `_measure_image(path)`, which runs `process_image.process_image` and turns any exception escaping it into `logger.exception("Exception during image processing")` plus `Measurement(ERROR)`.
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

A full run with OpenCV 5.1.0 on all 404 frames: exit 0, 302 result images, 404 plots, 404 CSV rows. Statuses: `ok` = 302, `suspect` = 5 (D1_P092, P093, P096, P097, P099: -39 to -306 px), `no_vertical_line` = 94, `no_horizontal_line` = 3.

| Series | `ok` | mean | min | max (px) | other statuses |
|---|---|---|---|---|---|
| D1 | 73 | 376 | 12 | 409 | 20 `no_vertical_line`, 3 `no_horizontal_line`, 5 `suspect` |
| D2 | 101 | 243 | 203 | 274 | none |
| D3 | 48 | 138 | 3 | 220 | 53 `no_vertical_line` |
| D4 | 80 | 241 | 131 | 301 | 21 `no_vertical_line` |

The D3 minimums (3–11 px on several frames) are not real contact lengths; see "Series D3 measurements are unreliable" in [known-gaps](../decisions/known-gaps.md).

## Which files are skipped

- File-skipping rules in `process_folder`, checked in this order for each entry of the sorted `iterdir()`:
  1. Directories: skipped, INFO `"Skipping directory"`. A hidden directory also lands here.
  2. Any name starting with `.` (e.g. macOS's `.DS_Store`): skipped, INFO `"Skipping hidden/system file"`.
  3. `image_path.suffix != ".bmp"` (case-sensitive): skipped with a WARNING `"Skipping non-BMP image"`, which includes `*.BMP`. Everything left is processed. `run.sh`'s summary counts inputs case-insensitively, so the two can disagree.
- Skipped entries get no CSV row. The logged image counter (`The nr. <n> current image is: ...`) counts only `.bmp` files, so it matches the CSV's row count.
