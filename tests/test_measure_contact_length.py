import logging

import numpy as np

import hough_lines
from measurement import Measurement, MeasurementStatus


def _patch_pipeline(monkeypatch, *, horizontal_y, vertical_y):
    """Stub out everything measure_contact_length calls internally, so the
    contact-length arithmetic, the returned Measurement and the logging can be
    tested in isolation from real Hough-line detection. A y of None means that
    line wasn't found."""
    monkeypatch.setattr(
        hough_lines, "detect_hough_lines", lambda *a, **k: np.array([[0, 0, 1, 1]])
    )
    monkeypatch.setattr(hough_lines, "clean_lines", lambda lines: lines)
    monkeypatch.setattr(
        hough_lines,
        "get_horizontal_line_y_index",
        lambda cleaned_lines, image: (
            None if horizontal_y is None else (horizontal_y, image)
        ),
    )
    monkeypatch.setattr(
        hough_lines,
        "get_vertical_line_y_index",
        lambda cleaned_lines, contour_image, image: (
            None if vertical_y is None else (vertical_y, image)
        ),
    )

    saved = {}
    monkeypatch.setattr(
        hough_lines,
        "save_result_image",
        lambda name, image, contact_length: saved.update(contact_length=contact_length),
    )
    return saved


def _run(monkeypatch, caplog, *, horizontal_y, vertical_y):
    saved = _patch_pipeline(
        monkeypatch, horizontal_y=horizontal_y, vertical_y=vertical_y
    )
    contour_image = np.zeros((20, 20), dtype=np.uint8)
    original_image = np.zeros((20, 20, 3), dtype=np.uint8)

    with caplog.at_level(logging.INFO, logger="hough_lines"):
        _, measurement = hough_lines.measure_contact_length(
            contour_image, original_image, 1, 1, 1, "image.bmp"
        )

    return saved, measurement


def test_positive_contact_length_is_saved_and_returned_as_ok(monkeypatch, caplog):
    saved, measurement = _run(monkeypatch, caplog, horizontal_y=90, vertical_y=10)

    assert saved["contact_length"] == 80
    assert measurement == Measurement(MeasurementStatus.OK, 90, 10, 80)
    assert not any("non-positive" in record.message for record in caplog.records)
    assert any("contact length = 80px" in record.message for record in caplog.records)


def test_negative_contact_length_is_suspect_and_not_saved(monkeypatch, caplog):
    saved, measurement = _run(monkeypatch, caplog, horizontal_y=10, vertical_y=50)

    assert saved == {}
    assert measurement == Measurement(MeasurementStatus.SUSPECT, 10, 50, -40)
    assert any("non-positive" in record.message for record in caplog.records)


def test_zero_contact_length_is_suspect(monkeypatch, caplog):
    saved, measurement = _run(monkeypatch, caplog, horizontal_y=30, vertical_y=30)

    assert saved == {}
    assert measurement.status == MeasurementStatus.SUSPECT


def test_missing_horizontal_line_keeps_the_vertical_y(monkeypatch, caplog):
    saved, measurement = _run(monkeypatch, caplog, horizontal_y=None, vertical_y=50)

    assert saved == {}
    assert measurement == Measurement(MeasurementStatus.NO_HORIZONTAL_LINE, None, 50)


def test_missing_vertical_line_keeps_the_horizontal_y(monkeypatch, caplog):
    saved, measurement = _run(monkeypatch, caplog, horizontal_y=90, vertical_y=None)

    assert saved == {}
    assert measurement == Measurement(MeasurementStatus.NO_VERTICAL_LINE, 90, None)


def test_no_hough_lines_detected_skips_contact_length_calculation(monkeypatch, caplog):
    monkeypatch.setattr(hough_lines, "detect_hough_lines", lambda *a, **k: None)
    contour_image = np.zeros((20, 20), dtype=np.uint8)
    original_image = np.zeros((20, 20, 3), dtype=np.uint8)

    with caplog.at_level(logging.WARNING, logger="hough_lines"):
        hough_image_plot, measurement = hough_lines.measure_contact_length(
            contour_image, original_image, 1, 1, 1, "image.bmp"
        )

    assert hough_image_plot.shape == (20, 20, 3)
    assert measurement == Measurement(MeasurementStatus.NO_HOUGH_LINES)
    assert any("No Hough lines detected" in record.message for record in caplog.records)
