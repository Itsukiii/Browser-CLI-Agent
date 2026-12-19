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
        candidate = template
        if validate:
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


EPS = 1e-4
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
        if set(glyphs) != CODES or backend not in ("cached", "legacy", "matrix"):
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

        if backend == "matrix":
            x = (
                np.stack(list(self.fixed.values()))
                .astype(np.float32)
                .reshape(len(self.fixed), -1, 3)
            )
            x -= x.mean(axis=1, keepdims=True)
            x = x.reshape(len(x), -1)
            weights = (x / np.linalg.norm(x, axis=1, keepdims=True)).T.copy()
            # Precompute the small residual sums left by float32 centering.
            self._channel_sums = weights.reshape(-1, 3, len(x)).sum(axis=0, dtype=np.float64)
            self._matrix = weights.reshape(81, 128, len(x))
            self._matrix.flags.writeable = False
            self._patches = np.empty((9, 9, 72, 48, 3), np.float32)
            self._products = np.empty((81, 81, len(x)), np.float32)

    def _peaks(self, pixels):
        # Sum squared deviations using window moments. Float64 avoids
        # cancellation on nearly uniform patches. Only the 81 valid origins
        # are used, so the OpenCV border policy does not enter the calculation.
        means = cv2.boxFilter(pixels, cv2.CV_64F, (48, 72), anchor=(0, 0))[:9, :9]
        second = cv2.sqrBoxFilter(pixels, cv2.CV_64F, (48, 72), anchor=(0, 0))[:9, :9]
        variance = (second - means**2).sum(axis=2).ravel()
        if variance.min() < 3:
            return None
        norms = np.sqrt(variance * 72 * 48)
        view = np.lib.stride_tricks.sliding_window_view(pixels, (72, 48), axis=(0, 1))
        np.copyto(self._patches, view.transpose(0, 1, 3, 4, 2))
        # Split 10,368 features into 81 blocks of 128 to avoid a large
        # threaded BLAS launch for every tile. No global thread settings.
        blocks = self._patches.reshape(81, 81, 128).transpose(1, 0, 2)
        np.matmul(blocks, self._matrix, out=self._products)
        # (x-mean) @ W == x @ W - mean @ channel_sums(W)
        centered = (
            self._products.sum(axis=0, dtype=np.float64) - means.reshape(81, 3) @ self._channel_sums
        )
        return (centered / norms[:, None]).max(axis=0)

    def _risk(self, ranked, red, threshold, margin):
        # Check the same color partition as native verification. The guard
        # band is for choosing an implementation only, never accepting a tile.
        compatible = [s for c, s in ranked if abs(red - self.colors[c]) <= 0.23]
        if not compatible or compatible[0] <= EPS:
            return "weak"
        best = compatible[0]
        gap = best - max(0.0, compatible[1] if len(compatible) > 1 else 0.0)
        if gap <= EPS or (len(compatible) > 2 and compatible[1] - compatible[2] <= EPS):
            return "tie"
        if abs(best - threshold) <= EPS or abs(best - 0.50) <= EPS:
            return "threshold"
        if abs(gap - margin) <= EPS or abs(gap - 0.15) <= EPS:
            return "margin"
        return None

    def rank(self, image, red=0.0, threshold=0.68, margin=0.055):
        pixels = _pixels(image, "image")
        if self.backend == "legacy" or pixels.shape != (80, 56, 3):
            self.counts["legacy"] += 1
            return screen(pixels, self.fixed)
        if self.backend == "matrix":
            peaks = self._peaks(pixels)
            if peaks is None:
                reason = "flat"
            elif not np.isfinite(peaks).all() or np.any(np.abs(peaks) > 1 + EPS):
                reason = "numeric"
            else:
                scores = dict(zip(self.fixed, peaks.tolist(), strict=True))
                # Never rely on the sign of approximated non-positive peaks.
                negative = {c: self.fixed[c] for c, v in scores.items() if v <= EPS}
                if negative:
                    self.counts["exact_classes"] += len(negative)
                    scores.update(_rank(pixels, negative, validate=False))
                ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
                reason = self._risk(ranked, red, threshold, margin)
                if not reason:
                    self.counts["matrix"] += 1
                    return ranked
            self.counts[reason] += 1
        self.counts["cached"] += 1
        return _rank(pixels, self.fixed, validate=False)

    def disagrees(self, image, candidates):
        for c in candidates:
            if not c.get("valid", c["job_id"] is not None):
                continue
            delta = abs(c["score"] - max(0.0, c["screen_score"]))
            if self.backend == "matrix" and abs(delta - 0.003) <= EPS:
                self.counts["native_boundary"] += 1
                code = c["code"]
                exact = _rank(image, {code: self.fixed[code]}, validate=False)[0][1]
                c["screen_score"] = exact
                delta = abs(c["score"] - max(0.0, exact))
            if delta > 0.003:
                return True
        return False
