"""Image-space transforms only; never manufactures browser provenance."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Layout:
    image: np.ndarray
    original_size: tuple[int, int]
    rotated: bool
    rect: tuple[int, int, int, int]
    confidence: float
    profile: str = "android"

    def points(self, points):
        x, y, w, h = self.rect
        result = np.asarray(points, dtype=float).copy()
        result[:, 0] = x + result[:, 0] * w / 1600
        result[:, 1] = y + result[:, 1] * h / 900
        if self.rotated:
            # Coordinates are rectangle boundaries, not pixel-center indices.
            result = np.column_stack((self.original_size[0] - result[:, 1], result[:, 0]))
        return result.round(2).tolist()

    def box(self, box):
        x, y, w, h = box
        return self.points([[x, y], [x + w, y], [x + w, y + h], [x, y + h]])


def locate(rgb):
    h0, w0 = rgb.shape[:2]
    rotated = h0 > w0
    upright = np.rot90(rgb) if rotated else rgb
    h, w = upright.shape[:2]
    if not rotated:
        # Browser chrome is not near-black padding. Find the paired persistent
        # scene boundaries with the game's 16:9 constraint, not a filename/size.
        a = upright.astype(np.float32)
        ex = (np.abs(np.diff(a, axis=1)).mean(axis=2) > 5).mean(axis=0)
        ey = (np.abs(np.diff(a, axis=0)).mean(axis=2) > 5).mean(axis=1)
        xs = np.where(ex > 0.55)[0] + 1
        ys = np.where(ey > 0.80)[0] + 1
        proposals = []
        for left in xs:
            for right in xs:
                if right - left < w * 0.7:
                    continue
                for top in ys:
                    for bottom in ys:
                        if bottom - top < h * 0.6:
                            continue
                        error = abs((right - left) / (bottom - top) - 16 / 9)
                        if error < 0.004:
                            proposals.append((error, int(left), int(top), int(right), int(bottom)))
        if proposals:
            _, x, y, right, bottom = min(proposals)
            return Layout(
                cv2.resize(upright[y:bottom, x:right], (1600, 900)),
                (w0, h0),
                False,
                (x, y, right - x, bottom - y),
                0.9,
                "pc",
            )
    # Remove only full-width/height flat near-black padding first.
    active = np.max(upright, axis=2) > 24
    rows = np.where(active.mean(axis=1) > 0.05)[0]
    cols = np.where(active.mean(axis=0) > 0.05)[0]
    if not len(rows) or not len(cols):
        raise ValueError("game rectangle not found: blank image")
    y, bottom = int(rows[0]), int(rows[-1]) + 1
    x, right = int(cols[0]), int(cols[-1]) + 1
    h, w = bottom - y, right - x
    confidence = 0.5
    if w / h > 1.82:
        width = round(h * 16 / 9)
        pixels = upright[y:bottom, x:right].astype(np.float32)
        # A real straight boundary persists down the image; a phone clock or
        # avatar edge does not. Require both boundaries, not one huge edge.
        edges = (np.abs(np.diff(pixels, axis=1)).mean(axis=2) > 3).mean(axis=0)
        scores = [
            min(edges[max(i - 1, 0)], edges[min(i + width - 1, len(edges) - 1)])
            for i in range(w - width + 1)
        ]
        offset = int(np.argmax(scores))
        confidence = float(scores[offset])
        if confidence < 0.35:
            raise ValueError("game rectangle ambiguous: unsupported borders/layout")
        x += offset
        w = width
    elif not 1.70 < w / h < 1.82:
        raise ValueError("unsupported game aspect ratio; calibration required")
    return Layout(
        cv2.resize(upright[y : y + h, x : x + w], (1600, 900)),
        (w0, h0),
        rotated,
        (x, y, w, h),
        confidence,
    )


def region_box(region):
    x, y, w, h = region
    return tuple(round(v * s) for v, s in zip((x, y, w, h), (1600, 900, 1600, 900), strict=True))


def tile_faces(image, box, brightness=145):
    x, y, w, h = box
    roi = image[y : y + h, x : x + w]
    hsv = cv2.cvtColor(roi, cv2.COLOR_RGB2HSV)
    mask = ((hsv[:, :, 1] < 75) & (hsv[:, :, 2] > brightness)).astype(np.uint8) * 255
    mask = cv2.erode(mask, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    found = []
    for contour in contours:
        xx, yy, ww, hh = cv2.boundingRect(contour)
        area = cv2.contourArea(contour)
        if not (
            160 < area < 19000
            and 0.28 < ww / hh < 3.3
            and cv2.contourArea(cv2.convexHull(contour)) / (ww * hh) > 0.65
        ):
            continue
        hull = cv2.convexHull(contour)
        approx = cv2.approxPolyDP(hull, 0.035 * cv2.arcLength(hull, True), True)
        if len(approx) != 4:
            approx = cv2.approxPolyDP(hull, 0.055 * cv2.arcLength(hull, True), True)
        if len(approx) < 4:
            continue
        corners = (
            approx[:, 0, :].astype(np.float32)
            if len(approx) == 4
            else cv2.boxPoints(cv2.minAreaRect(hull))
        )
        # Top-left, top-right, bottom-right, bottom-left, then seat rotation.
        center = corners.mean(axis=0)
        corners = corners[
            np.argsort(np.arctan2(corners[:, 1] - center[1], corners[:, 0] - center[0]))
        ]
        corners = np.roll(corners, -np.argmin(corners.sum(axis=1)), axis=0)
        corners += [x, y]
        found.append(
            dict(box=[x + xx, y + yy, ww, hh], quad=corners.tolist(), fill=area / (ww * hh))
        )
    return found


def rectify(image, quad, angle, hand=False):
    points = np.asarray(quad, np.float32)
    points = np.roll(points, -(angle // 90), axis=0)
    w, h = (80, 129) if hand else (52, 72)
    dest = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], np.float32)
    return cv2.warpPerspective(image, cv2.getPerspectiveTransform(points, dest), (w, h))


def symbol(image):
    """Remove illumination/background, retain colored glyphs; compare equal-size images."""
    h, w = image.shape[:2]
    a = image[
        max(2, round(h * 0.025)) : h - max(2, round(h * 0.025)),
        max(2, round(w * 0.025)) : w - max(2, round(w * 0.025)),
    ].astype(np.float32)
    bg = np.percentile(a.reshape(-1, 3), 85, axis=0)
    a = np.clip(a + 245 - bg, 0, 255).astype(np.uint8)
    mask = np.min(a, axis=2) < 170
    # Remove isolated JPEG pixels while preserving thin strokes.
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    keep = np.zeros_like(mask)
    for i in range(1, count):
        if stats[i, cv2.CC_STAT_AREA] >= 3:
            keep |= labels == i
    ys, xs = np.where(keep)
    occupancy = float(keep.mean())
    if len(xs) < 5:
        return np.full((72, 48, 3), 245, np.uint8), occupancy
    a = a[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    return cv2.resize(a, (48, 72)), occupancy
