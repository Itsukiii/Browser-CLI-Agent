"""Interleave R0/R1 with geometry off/on. Forward ranking is a separate offline probe."""

import argparse
import json
import time
from datetime import UTC, datetime
from types import SimpleNamespace

import cv2
import numpy as np
import psutil
from compare_r1 import RES, ROOT
from majsoul.live_worker import LiveWorker
from side_reference import CODES, QUADS_13

from bca.lite.vision_resources import ResourceSpec


def projected_rank(image, quad, angle, templates):
    """Project standard faces into a measured local quad. No production decisions."""
    q = np.roll(np.asarray(quad, np.float32), -(angle // 90), axis=0)
    x, y, w, h = cv2.boundingRect(q)
    src = np.float32([[0, 0], [51, 0], [51, 71], [0, 71]])
    H = cv2.getPerspectiveTransform(src, q - np.float32([x, y]))
    patch = image[y : y + h, x : x + w]
    mask = np.zeros((h, w), np.uint8)
    cv2.fillConvexPoly(mask, np.rint(q - [x, y]).astype(np.int32), 255)
    mask = cv2.erode(mask, np.ones((3, 3), np.uint8), borderValue=0) > 0

    def norm(rgb):
        a = rgb[mask].astype(np.float32)
        a -= a.mean(axis=0)
        return a.ravel() / max(float(np.linalg.norm(a)), 1.0e-6)

    query = norm(patch)
    scores = {
        code: float(query @ norm(cv2.warpPerspective(t, H, (w, h))))
        for code, t in templates.items()
    }
    return sorted(scores, key=scores.get, reverse=True)


def compare(state, sid):
    metrics = dict(correct=0, wrong=0, unknown=0, missing=0, extra=0, exact=0)
    corners = []
    for seat, ref in zip(("left", "right"), CODES[sid], strict=True):
        ts = state["players"][seat]["discards"]["value"]
        expected = ref.split()
        metrics["exact"] += int([t["value"] for t in ts] == expected)
        metrics["extra"] += max(0, len(ts) - len(expected))
        metrics["missing"] += max(0, len(expected) - len(ts))
        for i, (t, code) in enumerate(zip(ts, expected, strict=False)):
            label = t["value"]
            metrics["correct" if label == code else "unknown" if label is None else "wrong"] += 1
            if sid == "13":
                p = np.float32(t["local_quad"])
                q = np.float32(QUADS_13[seat][i])
                area = cv2.intersectConvexConvex(p, q)[0]
                iou = area / (cv2.contourArea(p) + cv2.contourArea(q) - area)
                corners.append([np.linalg.norm(p - q, axis=1).tolist(), iou])
    return metrics, corners


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    proc = psutil.Process()
    frames = [
        SimpleNamespace(
            frame_id=sid,
            captured_at=datetime.now(UTC),
            page_id="pc",
            session_id="pc",
            data=(ROOT / f"tests/majsoul/data/pc/{sid}.png").read_bytes(),
        )
        for sid in CODES
    ]
    modes = [("maa", False), ("opencv", False), ("opencv", True), ("maa", True)]
    for r in range(args.rounds):
        for backend, edges in modes[r % 4 :] + modes[: r % 4]:
            worker = LiveWorker(ResourceSpec(RES), tile_backend=backend, refine_sides=edges)
            try:
                templates = {
                    t["code"]: cv2.cvtColor(cv2.imread(str(RES / t["path"])), cv2.COLOR_BGR2RGB)
                    for t in worker.recognizer.manifest["tiles"]
                    if t["set"] == "table_face" and t["code"] != "5z"
                }
                for f in frames:
                    cpu = time.process_time()
                    start = time.perf_counter()
                    state = worker.fast_scan(f, ("pc", "pc", 1, 0, 0))[0]
                    ms = (time.perf_counter() - start) * 1000
                    used = (time.process_time() - cpu) * 1000
                    sid = f.frame_id
                    metrics, corners = compare(state, sid)
                    forward = []
                    if r == 0 and backend == "opencv":
                        for seat, ref in zip(("left", "right"), CODES[sid], strict=True):
                            ts = state["players"][seat]["discards"]["value"]
                            for t, code in zip(ts, ref.split(), strict=True):
                                if code == "5z":
                                    continue
                                start = time.perf_counter()
                                ranked = projected_rank(
                                    worker.recognizer.layout.image,
                                    t["local_quad"],
                                    t["orientation"],
                                    templates,
                                )
                                forward.append(
                                    [ranked.index(code) + 1, (time.perf_counter() - start) * 1000]
                                )
                    print(
                        json.dumps(
                            dict(
                                round=r,
                                backend=backend,
                                edges=edges,
                                sid=sid,
                                ms=ms,
                                cpu=used,
                                rss=proc.memory_info().rss / 2**20,
                                corners=corners,
                                forward=forward,
                                **metrics,
                            )
                        ),
                        flush=True,
                    )
                    if not worker.vision.native.tasker.clear_cache():
                        raise RuntimeError("cache clear failed")
            finally:
                if not worker.close()["released"]:
                    raise RuntimeError("release failed")


if __name__ == "__main__":
    main()
