"""All-class image screening before bounded Maa verification.

Scores are OpenCV correlation peaks, not Maa results or accepted tile classes.
The caller retains every rival when applying its existing color and margin rules.
"""

from collections.abc import Mapping

import cv2
import numpy as np
from numpy.typing import NDArray


def _pixels(value: NDArray[np.uint8], name: str) -> NDArray[np.uint8]:
    if not isinstance(value, np.ndarray) or value.dtype != np.uint8:
        raise ValueError(f"{name} must be a uint8 image")
    if value.ndim != 3 or value.shape[2] != 3 or not value.size:
        raise ValueError(f"{name} must be a nonempty three-channel image")
    return np.ascontiguousarray(value)


def screen(
    image: NDArray[np.uint8], templates: Mapping[str, NDArray[np.uint8]]
) -> list[tuple[str, float]]:
    """Rank all templates by their maximum TM_CCOEFF_NORMED score.

    Inputs use the same channel order (RGB in this plugin). Supply the already
    padded symbol image and the same symbol templates used for Maa verification;
    this function performs no resizing, color filtering, thresholding or top-k
    truncation. Negative scores remain visible. Equal scores sort by class code.

    Exclude the blank 5z template: white-dragon recognition remains the caller's
    physical-face/occupancy path. Constant templates have undefined correlation
    and are rejected instead of accepting OpenCV's synthetic perfect score.

    Invalid inputs fail the whole screen, never silently remove a competitor.
    Maa agreement must be established separately on actual image samples; these
    scores alone do not prove native hit, uniqueness, or input authorization.
    """
    pixels = _pixels(image, "image")
    if not templates:
        raise ValueError("at least one template is required")
    scores = []
    for code, template in templates.items():
        if not isinstance(code, str) or not code:
            raise ValueError("template codes must be nonempty strings")
        candidate = _pixels(template, f"template {code}")
        if candidate.shape[0] > pixels.shape[0] or candidate.shape[1] > pixels.shape[1]:
            raise ValueError(f"template {code} exceeds image dimensions")
        if not np.any(np.ptp(candidate, axis=(0, 1))):
            raise ValueError(f"template {code} has no spatial variation")
        response = cv2.matchTemplate(pixels, candidate, cv2.TM_CCOEFF_NORMED)
        if not np.isfinite(response).all():
            raise ValueError(f"template {code} produced nonfinite correlation")
        scores.append((code, float(response.max())))
    return sorted(scores, key=lambda item: (-item[1], item[0]))
