"""Exact verification of unmasked RGB tile glyphs only."""

from time import perf_counter

import cv2
import numpy as np


def exact(image, template):
    """Return evidence in padded glyph pixels. Invalid comparisons fail closed."""
    start = perf_counter()
    for a, shape in ((image, (80, 56, 3)), (template, (72, 48, 3))):
        if not isinstance(a, np.ndarray) or a.dtype != np.uint8 or a.shape != shape:
            return None
    if not np.any(template != template[0, 0]):
        return None
    try:
        # Use the same channel order as the Maa adapter, even for rounding at ties.
        scores = cv2.matchTemplate(
            cv2.cvtColor(image, cv2.COLOR_RGB2BGR),
            cv2.cvtColor(template, cv2.COLOR_RGB2BGR),
            cv2.TM_CCOEFF_NORMED,
        )
        if scores.shape != (9, 9) or not np.isfinite(scores).all():
            return None
        low, peak, _, (x, y) = cv2.minMaxLoc(scores)
    except cv2.error:
        return None
    if low < -1 or peak > 1:
        return None
    return dict(
        status="MATCHED" if peak >= 0 else "NOT_FOUND",
        score=max(0.0, peak),
        peak_box=[x, y, 48, 72] if peak >= 0 else None,
        coordinate_space="padded_rectified_glyph",
        job_id=None,
        backend="opencv",
        valid=True,
        elapsed_ms=(perf_counter() - start) * 1000,
    )
