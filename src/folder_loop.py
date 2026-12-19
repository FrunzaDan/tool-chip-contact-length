"""Batch loop over the input dataset folder, and the input/output folder paths."""

import csv
import logging
from collections import Counter
from pathlib import Path

import process_image
from measurement import Measurement, MeasurementStatus

logger = logging.getLogger(__name__)

# Folder paths, relative to this file so they work from any working directory.
# pathlib builds them with the right separator on Windows, Linux, and macOS.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_DATASET_FOLDER = PROJECT_ROOT / "Input" / "Complete_Dataset"
OUTPUT_HOUGH_RESULTS_FOLDER = PROJECT_ROOT / "Output" / "folder_hough_results"
OUTPUT_PLOT_RESULTS_FOLDER = PROJECT_ROOT / "Output" / "folder_plot_results"
# One row per processed frame, rewritten from scratch on every run.
OUTPUT_RESULTS_CSV = PROJECT_ROOT / "Output" / "results.csv"

RESULTS_CSV_HEADER = (
    "image",
    "status",
    "horizontal_y_px",
    "vertical_y_px",
    "contact_length_px",
)

# Ensure the output folders exist regardless of platform, so a fresh checkout
# (or one where they were deleted) doesn't fail on the first save.
OUTPUT_HOUGH_RESULTS_FOLDER.mkdir(parents=True, exist_ok=True)
OUTPUT_PLOT_RESULTS_FOLDER.mkdir(parents=True, exist_ok=True)


def _results_csv_row(image_name: str, measurement: Measurement) -> list[str]:
    """Format one results CSV row; values that weren't measured are left empty."""
    values = (
        measurement.horizontal_y,
        measurement.vertical_y,
        measurement.contact_length_px,
    )
    return [
        image_name,
        str(measurement.status),
        *("" if value is None else str(value) for value in values),
    ]


def _measure_image(image_path: Path) -> Measurement:
    """Run the pipeline on one image; an exception escaping it becomes ERROR."""
    try:
        return process_image.process_image(image_path)
    except Exception:
        logger.exception("Exception during image processing")
        return Measurement(MeasurementStatus.ERROR)


def process_folder() -> None:
    """Process each BMP image in the input folder and write the results CSV."""
    logger.info("The input dataset folder is: %s", INPUT_DATASET_FOLDER)

    # Listed before the CSV is opened, so a missing input folder fails the run
    # without overwriting the previous results.
    entries = sorted(INPUT_DATASET_FOLDER.iterdir())
    status_counts: Counter[MeasurementStatus] = Counter()

    with OUTPUT_RESULTS_CSV.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(RESULTS_CSV_HEADER)

        image_number = 1
        for image_path in entries:
            image_name = image_path.name

            # Skip directories and non-BMP files
            if image_path.is_dir():
                logger.info("Skipping directory: %s", image_name)
                continue

            # Skip hidden/system files such as macOS's .DS_Store, without logging
            # them as an unexpected/warning-worthy non-BMP file.
            if image_name.startswith("."):
                logger.info("Skipping hidden/system file: %s", image_name)
                continue

            if image_path.suffix != ".bmp":
                logger.warning("Skipping non-BMP image: %s", image_name)
                continue

            logger.info("The nr. %d current image is: %s", image_number, image_path)
            measurement = _measure_image(image_path)
            writer.writerow(_results_csv_row(image_name, measurement))
            # Flushed per row, so an interrupted run keeps the rows written so far.
            csv_file.flush()
            status_counts[measurement.status] += 1
            image_number += 1

    logger.info("Saved results table: %s", OUTPUT_RESULTS_CSV)
    logger.info(
        "Results by status: %s",
        ", ".join(
            f"{status}={status_counts[status]}"
            for status in MeasurementStatus
            if status_counts[status]
        )
        or "no images processed",
    )
