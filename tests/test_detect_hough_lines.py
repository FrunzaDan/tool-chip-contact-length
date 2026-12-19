"""Runs detect_hough_lines against the real cv2.HoughLinesP.

The other tests build or mock the Hough output, which hid that OpenCV 5
returns (N, 4) where OpenCV 4 returned (N, 1, 4).
"""

import cv2
import numpy as np

from hough_lines import clean_lines, detect_hough_lines


def _edge_image_with_lines() -> np.ndarray:
    image = np.zeros((300, 300), dtype=np.uint8)
    cv2.line(image, (20, 250), (280, 250), 255, 2)  # horizontal
    cv2.line(image, (200, 20), (200, 220), 255, 2)  # vertical
    return image


def test_returns_n_by_4_array_and_draws_lines():
    plot = np.zeros((300, 300, 3), dtype=np.uint8)

    lines = detect_hough_lines(_edge_image_with_lines(), 90, 90, 80, plot)

    assert lines is not None
    assert lines.ndim == 2
    assert lines.shape[1] == 4
    assert lines.shape[0] >= 2
    assert plot.any()


def test_output_feeds_clean_lines():
    plot = np.zeros((300, 300, 3), dtype=np.uint8)
    lines = detect_hough_lines(_edge_image_with_lines(), 90, 90, 80, plot)
    assert lines is not None

    cleaned = clean_lines(lines)

    assert cleaned.ndim == 2
    assert cleaned.shape[1] == 4
    assert len(cleaned) >= 2


def test_blank_image_returns_none():
    plot = np.zeros((300, 300, 3), dtype=np.uint8)

    lines = detect_hough_lines(np.zeros((300, 300), dtype=np.uint8), 90, 90, 80, plot)

    assert lines is None
    assert not plot.any()
