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
        # CDP content can fill the full height with patterned sidebars. Allow
        # raster rounding of 16:9, but require two strong actual scene edges.
        edges = (np.abs(np.diff(a, axis=1)).mean(axis=2) > 3).mean(axis=0)
        borders = np.where(edges > 0.65)[0] + 1
        pairs = [
            (int(left), int(right))
            for left in borders
            for right in borders
            if right > left and abs((right - left) - h * 16 / 9) <= 3
        ]
        if len(pairs) == 1:
            left, right = pairs[0]
            return Layout(
                cv2.resize(upright[:, left:right], (1600, 900)),
                (w0, h0),
                False,
                (left, 0, right - left, h),
                0.85,
                "pc",
            )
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
        "android" if rotated else "pc",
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


def order_tiles(tiles, seat, *, linear=False):
    """Cluster actual row centers before seat-relative visible order.

    An absolute rounded screen bin can split one perspective row in two.
    This is spatial order only: removed/called-away tiles cannot be recovered.
    """
    if linear:
        return sorted(tiles, key=lambda t: t["local_box"][0])
    projected = []
    for tile in tiles:
        x, y, w, h = tile["local_box"]
        cx, cy = x + w / 2, y + h / 2
        row, column, depth = {
            "self": (cy, cx, h),
            "opposite": (-cy, -cx, h),
            "right": (cx, -cy, w),
            "left": (-cx, cy, w),
        }[seat]
        projected.append((row, column, depth, tile))
    rows = []
    for item in sorted(projected, key=lambda v: (v[0], v[1])):
        if not rows or abs(item[0] - np.median([v[0] for v in rows[-1]])) > (
            0.55 * np.median([v[2] for v in rows[-1]])
        ):
            rows.append([])
        rows[-1].append(item)
    return [v[3] for row in rows for v in sorted(row, key=lambda v: v[1])]


def hand_coverage(tiles, raw_detection_count, roi):
    """Evidence for an unobstructed 13/14-face PC row, not hidden hand size.

    Require complete bodies away from ROI edges, a common baseline, regular
    widths/heights and no unexplained interior gap or filtered-out body.
    Other layouts stay unknown rather than borrowing a count from game rules.
    """
    evidence = dict(status="unknown", scope="visible closed-hand row only")
    if len(tiles) not in (13, 14) or raw_detection_count != len(tiles):
        return dict(evidence, reason="not an unfiltered 13/14-face row")
    boxes = [t["local_box"] for t in tiles]
    width = float(np.median([b[2] for b in boxes]))
    height = float(np.median([b[3] for b in boxes]))
    x0, y0, rw, rh = roi
    gaps = [b[0] - a[0] - a[2] for a, b in zip(boxes, boxes[1:], strict=False)]
    bottom = [b[1] + b[3] for b in boxes]
    bounded = all(
        x > x0 + 2 and y > y0 + 2 and x + w < x0 + rw - 2 and y + h < y0 + rh - 2
        for x, y, w, h in boxes
    )
    regular = all(
        abs(w - width) < width * 0.15 and abs(h - height) < height * 0.15 for _, _, w, h in boxes
    )
    contiguous = all(
        0 <= gap <= width * (0.65 if i == len(gaps) - 1 else 0.25) for i, gap in enumerate(gaps)
    )
    valid = bounded and regular and contiguous and max(bottom) - min(bottom) < height * 0.1
    return dict(
        evidence,
        status="valid" if valid else "unknown",
        reason="bounded complete bodies, regular row and no unexplained gap"
        if valid
        else "clipping, irregular geometry or unexplained gap",
        raw_detection_count=raw_detection_count,
        gaps=gaps,
        boundary_clear=bounded,
        regular=regular,
        contiguous=contiguous,
    )
