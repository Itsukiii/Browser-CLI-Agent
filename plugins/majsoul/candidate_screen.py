"""All-class image screening before bounded Maa verification.

Scores are OpenCV correlation peaks, not Maa results or accepted tile classes.
The caller retains every rival when applying its existing color and margin rules.
"""

from collections import Counter
from collections.abc import Mapping
from types import MappingProxyType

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
    return _rank(pixels, templates, validate=True)


def _rank(pixels, templates, *, validate):
    scores = []
    for code, template in templates.items():
        if not isinstance(code, str) or not code:
            raise ValueError("template codes must be nonempty strings")
        candidate = _pixels(template, f"template {code}") if validate else template
        if candidate.shape[0] > pixels.shape[0] or candidate.shape[1] > pixels.shape[1]:
            raise ValueError(f"template {code} exceeds image dimensions")
        if validate and not np.any(np.ptp(candidate, axis=(0, 1))):
            raise ValueError(f"template {code} has no spatial variation")
        response = cv2.matchTemplate(pixels, candidate, cv2.TM_CCOEFF_NORMED)
        if not np.isfinite(response).all():
            raise ValueError(f"template {code} produced nonfinite correlation")
        scores.append((code, float(response.max())))
    return sorted(scores, key=lambda item: (-item[1], item[0]))


CODES = frozenset(f"{n}{suit}" for suit in "mps" for n in range(10)) | {
    f"{n}z" for n in range(1, 8)
}


def red_ratio(pixels):
    f = pixels.astype(float)
    ink = np.min(f, axis=2) < 125
    return float(
        ((f[:, :, 0] > f[:, :, 1] * 1.3) & (f[:, :, 0] > f[:, :, 2] * 1.3) & ink).sum()
        / max(1, ink.sum())
    )


class ScreeningBank:
    """One immutable resource group per Recognizer. Dynamic variants never enter this bank."""

    def __init__(self, version, group, glyphs, backend="cached"):
        if (
            not isinstance(version, str)
            or not version.strip()
            or group not in ("hand", "table_face")
        ):
            raise ValueError("invalid template identity")
        if set(glyphs) != CODES or backend not in ("cached", "legacy"):
            raise ValueError("invalid template roster or screening backend")
        self.backend = backend
        self.counts = Counter()
        fixed = {}
        for code, glyph in glyphs.items():
            pixels = _pixels(glyph, code)
            if pixels.shape != (72, 48, 3):
                raise ValueError(f"invalid glyph size: {code}")
            if code != "5z" and not np.ptp(pixels, axis=(0, 1)).any():
                raise ValueError(f"flat glyph: {code}")
            fixed[code] = np.frombuffer(pixels.tobytes(), dtype=np.uint8).reshape(pixels.shape)
        self.templates = MappingProxyType(fixed)
        self.fixed = MappingProxyType({c: t for c, t in fixed.items() if c != "5z"})
        self.keys = tuple((version, group, c, "original") for c in self.fixed)
        self.colors = MappingProxyType({c: red_ratio(t) for c, t in self.fixed.items()})

    def rank(self, image):
        pixels = _pixels(image, "image")
        if self.backend == "legacy" or pixels.shape != (80, 56, 3):
            self.counts["legacy"] += 1
            return screen(pixels, self.fixed)
        self.counts["cached"] += 1
        return _rank(pixels, self.fixed, validate=False)
