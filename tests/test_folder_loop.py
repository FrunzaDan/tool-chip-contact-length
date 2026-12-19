import csv
import logging

import pytest

import folder_loop
import process_image
from measurement import Measurement, MeasurementStatus

_STUB_RESULTS = {
    "a.bmp": Measurement(MeasurementStatus.OK, 90, 10, 80),
    "b.bmp": Measurement(MeasurementStatus.SUSPECT, 10, 50, -40),
    "c.bmp": Measurement(MeasurementStatus.NO_VERTICAL_LINE, 90, None),
}


def _stub_process_image(image_path):
    if image_path.name == "boom.bmp":
        raise RuntimeError("boom")
    return _STUB_RESULTS[image_path.name]


@pytest.fixture
def batch(tmp_path, monkeypatch):
    """Point the batch loop at a temporary input folder and results CSV."""
    input_folder = tmp_path / "input"
    input_folder.mkdir()
    results_csv = tmp_path / "results.csv"
    monkeypatch.setattr(folder_loop, "INPUT_DATASET_FOLDER", input_folder)
    monkeypatch.setattr(folder_loop, "OUTPUT_RESULTS_CSV", results_csv)
    monkeypatch.setattr(process_image, "process_image", _stub_process_image)
    return input_folder, results_csv


def _read_rows(results_csv):
    with results_csv.open(newline="", encoding="utf-8") as csv_file:
        return list(csv.reader(csv_file))


def test_writes_one_row_per_bmp_in_sorted_order(batch, caplog):
    input_folder, results_csv = batch
    for name in ["c.bmp", "a.bmp", "boom.bmp", "b.bmp", ".DS_Store", "x.BMP"]:
        (input_folder / name).touch()
    (input_folder / "subdir").mkdir()

    with caplog.at_level(logging.INFO, logger="folder_loop"):
        folder_loop.process_folder()

    assert _read_rows(results_csv) == [
        list(folder_loop.RESULTS_CSV_HEADER),
        ["a.bmp", "ok", "90", "10", "80"],
        ["b.bmp", "suspect", "10", "50", "-40"],
        ["boom.bmp", "error", "", "", ""],
        ["c.bmp", "no_vertical_line", "90", "", ""],
    ]
    assert any(
        "ok=1, suspect=1, no_vertical_line=1, error=1" in record.message
        for record in caplog.records
    )


def test_missing_input_folder_raises_and_keeps_previous_csv(batch):
    input_folder, results_csv = batch
    input_folder.rmdir()
    results_csv.write_text("previous results\n", encoding="utf-8")

    with pytest.raises(FileNotFoundError):
        folder_loop.process_folder()

    assert results_csv.read_text(encoding="utf-8") == "previous results\n"
