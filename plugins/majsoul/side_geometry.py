"""Experimental PC side-river edge refinement, normalized 1600 x 900 pixels."""

import cv2
import numpy as np


def gradients(image, box):
    x, y, w, h = box
    gray = cv2.cvtColor(image[y : y + h, x : x + w], cv2.COLOR_RGB2GRAY)
    return tuple(cv2.Scharr(gray, cv2.CV_32F, dx, 1 - dx, scale=1 / 32) for dx in (1, 0))


def _edges(gx, gy, x, y, width, height, slope):
    # Search inside narrow strips around a perspective-aware trapezoid.
    # Each line uses the middle 76% only, avoiding rounded corners.
    t = np.linspace(-0.38, 0.38, 19, dtype=np.float32)
    dx = np.arange(-4, 5, dtype=np.float32)[:, None]
    u = np.rint(x + width * t).astype(int)
    v = np.rint(y + height * t).astype(int)
    h, w = gx.shape
    if min(u) < 0 or max(u) >= w or min(v) < 0 or max(v) >= h:
        return None
    lines = []
    for j, (a, b, d, sign) in enumerate(
        (
            (y - height / 2, 0, u, 1),
            (x + width / 2, slope + 0.035, v, -1),
            (y + height / 2, 0, u, -1),
            (x - width / 2, slope - 0.035, v, 1),
        )
    ):
        vertical = j % 2
        p = np.rint(a + b * (d - (y if vertical else x)) + dx).astype(int)
        if p.min() < 0 or p.max() >= (w if vertical else h):
            return None
        response = (gx[d, p] if vertical else gy[p, d]) * sign
        # Select the coherent offset before fitting individual edge samples.
        score = np.sort(response, axis=1)[:, 5] - np.abs(dx[:, 0]) * 2
        if j == 2:
            # A second dark stroke can be the next glyph, below the seam.
            score[dx[:, 0] > 1] = -1
        k = int(score.argmax())
        if score[k] < 5:
            return None
        local = response.copy()
        local[np.abs(np.arange(9) - k) > 1] = -1
        ix = local.argmax(axis=0)
        valid = local.max(axis=0) > 6
        pts = np.column_stack((d, p[ix, np.arange(len(d))]))[valid].astype(np.float32)
        if len(pts) < 11:
            return None
        if vertical:
            pts = pts[:, ::-1].copy()
        vx, vy, px, py = cv2.fitLine(pts, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        if (vertical and abs(vx - slope * vy) > 0.15) or (not vertical and abs(vy) > 0.10):
            return None
        lines.append((vy, -vx, vx * py - vy * px))
    q = np.cross(np.roll(lines, 1, axis=0), lines)
    if np.min(np.abs(q[:, 2])) < 0.7:
        return None
    q = q[:, :2] / q[:, 2:]
    if not cv2.isContourConvex(q) or not 0.78 < cv2.contourArea(q) / (width * height) < 1.23:
        return None
    if np.any(q < 0) or np.any(q >= [w, h]):
        return None
    return np.round(q * 2) / 2


def refine(image, box, seat, detections):
    """Keep the original detection on weak edges. Never synthesize missing slots."""
    gx, gy = gradients(image, box)
    ox, oy, _, _ = box
    out = []
    for body in detections:
        x, y, w, h = body["box"]
        # Turned tiles are narrower. A pair needs two faces plus a supported seam.
        count = 2 if 56 <= w <= 74 and 56 <= h <= 74 else 1
        if not (51 <= w <= 74 and (25 <= h <= 45 or count == 2)):
            out.append(body)
            continue
        pitch = 31 + (y - 242) * 0.025
        slope = np.clip((x + w / 2 - 800) / 1850, -0.18, 0.18)
        if (seat == "left") != (slope < 0):
            out.append(body)
            continue
        candidates = []
        for i in range(count):
            cy = y - 1 + pitch * (i + 0.5)
            cx = x + (w - 1) / 2 + slope * pitch * (i - (count - 1) / 2)
            width = 58 + (cy - 255) * 0.032
            q = _edges(gx, gy, cx - ox, cy - oy, width, pitch - 1.5, slope)
            if q is None:
                break
            q += np.array([ox, oy], np.float32)
            # Sample one pixel inside the face to exclude the dark rim.
            q += np.array([[1, 1], [-1, 1], [-1, -1], [1, -1]], np.float32)
            candidates.append(dict(body, quad=q.tolist(), box=list(cv2.boundingRect(q))))
        if len(candidates) != count:
            out.append(body)
        elif (
            count == 2
            and np.max(
                np.abs(
                    np.array(candidates[0]["quad"])[[3, 2], 1]
                    - np.array(candidates[1]["quad"])[:2, 1]
                )
            )
            > 7
        ):
            out.append(body)
        else:
            out.extend(candidates)
    return out
