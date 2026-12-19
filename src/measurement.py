"""The per-image measurement record: one row of Output/results.csv."""

import dataclasses
import enum


class MeasurementStatus(enum.StrEnum):
    """Outcome of measuring one frame, as written to the results CSV."""

    OK = "ok"
    # Both lines were found but the length is <= 0: the lines were most likely
    # misclassified. Recorded with its values, but no result image is saved.
    SUSPECT = "suspect"
    NO_HOUGH_LINES = "no_hough_lines"
    NO_HORIZONTAL_LINE = "no_horizontal_line"
    NO_VERTICAL_LINE = "no_vertical_line"
    # cv2.error while classifying the lines or saving the result image.
    OPENCV_ERROR = "opencv_error"
    # cv2.imread returned None (missing, corrupt, or unsupported file).
    UNREADABLE = "unreadable"
    # A pipeline step raised; the log has the step name and traceback.
    ERROR = "error"


@dataclasses.dataclass(frozen=True)
class Measurement:
    """Result of one frame, in pixels of the resized (1080 px wide) frame.

    horizontal_y / vertical_y are the reference points' y coordinates, filled
    in whenever that line was found. contact_length_px is horizontal_y minus
    vertical_y, set only when both were found; the true contact length is
    contact_length_px + t (the cutting depth, not measurable from the image).
    """

    status: MeasurementStatus
    horizontal_y: int | None = None
    vertical_y: int | None = None
    contact_length_px: int | None = None
