"""Offline replay only. Never publish pixels, labels, account data or original frames."""

import hashlib
import json
import os
import platform
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import psutil
from majsoul import recognition as rec
from majsoul.live_worker import LiveWorker
from PIL import Image

from bca.lite.vision_resources import OCRModelSpec, ResourceSpec

OUT = Path("docs/evidence/LITE-05/maa-audit")
PRIVATE = Path(".test-artifacts/majsoul-private")
PUBLIC = Path("tests/majsoul/data/pc")
SPEC = ResourceSpec(
    Path("plugins/majsoul/res").resolve(),
    OCRModelSpec(
        Path(".maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn"),
        Path("docs/lite/models/ppocr-v3-zh.json"),
    ),
)
PROCESS = psutil.Process()
clock = time.perf_counter
original = rec.screen
PANEL = ["02-0022", "02-0023", "01-0129", "01-0130", "02-0041", "02-0042", "02-0015", "02-0016"]


def save(name, data):
    (OUT / name).write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")


def inventory():
    result = {}
    hashes = set()
    for code, folder, n in [
        ("01", "rounds-01", 20),
        ("02", "rounds-02", 55),
        ("end", "final-points", 3),
    ]:
        files = sorted((PRIVATE / folder).glob("*.png"))
        assert len(files) == n
        idx = (
            {}
            if code == "end"
            else {
                i["file"]: i
                for i in map(json.loads, (PRIVATE / f"index-{code}.jsonl").read_text().splitlines())
            }
        )
        assert code == "end" or len(idx) == n
        for f in files:
            digest = hashlib.sha256(f.read_bytes()).hexdigest()
            m = json.loads(f.with_suffix(".json").read_text())
            assert digest == m["sha256"] and digest not in hashes
            if idx:
                assert idx[f.name]["sha256"] == digest and idx[f.name]["frame"] == m["frame_id"]
            hashes.add(digest)
            with Image.open(f) as img:
                assert img.format == "PNG" and img.size == (2054, 1071)
                img.verify()
            result[code + "-" + f.stem] = f
    save(
        "inventory.json",
        dict(
            n=len(result),
            unique=len(hashes),
            bytes=sum(f.stat().st_size for f in result.values()),
            size=[2054, 1071],
            python=platform.python_version(),
            numpy=np.__version__,
            opencv=cv2.__version__,
            cv_threads=cv2.getNumThreads(),
            blas=os.environ.get("OPENBLAS_NUM_THREADS"),
        ),
    )
    result.update({"pc-" + f.stem: f for f in sorted(PUBLIC.glob("*.png"))})
    assert len(result) == 84
    return result


def frame(f):
    return SimpleNamespace(
        page_id="offline",
        session_id="replay",
        data=f.read_bytes(),
        frame_id="offline-" + f.stem,
        captured_at=datetime.now(UTC),
    )


def fields(s):
    return [s["self"]["hand"]] + [p["discards"] for p in s["players"].values()]


def signature(s):
    return [
        (
            f["status"],
            [
                (
                    t["value"],
                    t["status"],
                    t["local_box"],
                    t["local_quad"],
                    t["orientation"],
                    t["horizontal"],
                    t["confidence"],
                    t.get("separated"),
                )
                for t in f["value"]
            ],
        )
        for f in fields(s)
    ]


def compare(a, b):
    delta = []
    for seat, ((status, x), (other, y)) in enumerate(zip(a, b, strict=True)):
        if status != other or len(x) != len(y):
            delta.append([seat, -1, len(x), len(y)])
        for i, (u, v) in enumerate(zip(x, y, strict=False)):
            if u != v:
                delta.append(
                    [
                        seat,
                        i,
                        [j for j in range(len(u)) if u[j] != v[j]],
                        round((u[6] or 0) - (v[6] or 0), 7),
                    ]
                )
    return delta


class Cached:
    """Validate immutable symbol templates once. New Gaussian buffers must revalidate."""

    def __init__(self, worker):
        self.fixed = {}
        for group in worker.recognizer.templates.values():
            for k, t in group.items():
                if k == "5z":
                    continue
                assert (
                    t.dtype == np.uint8 and t.shape == (72, 48, 3) and np.ptp(t, axis=(0, 1)).any()
                )
                t.flags.writeable = False
                self.fixed[id(t)] = np.ascontiguousarray(t)

    def __call__(self, image, templates):
        if any(id(t) not in self.fixed for t in templates.values()):
            return original(image, templates)
        a = np.ascontiguousarray(image)
        scores = []
        for k, t in templates.items():
            response = cv2.matchTemplate(a, self.fixed[id(t)], cv2.TM_CCOEFF_NORMED)
            if not np.isfinite(response).all():
                raise ValueError("nonfinite")
            scores.append((k, float(response.max())))
        return sorted(scores, key=lambda z: (-z[1], z[0]))


def run(w, f, name):
    f.frame_id = "replay-" + name
    before = w.vision.jobs
    cpu = time.process_time()
    start = clock()
    state, _, timing, _ = w.fast_scan(f, ("offline", "sample", 1))
    row = dict(
        ms=(clock() - start) * 1000,
        cpu=(time.process_time() - cpu) * 1000,
        rss=PROCESS.memory_info().rss,
        jobs=w.vision.jobs - before,
        **timing,
    )
    ds = list(state["domains"].values())
    for k in ["unknown", "detected", "rotations", "retries", "native_ms"]:
        row[k] = sum(d[k] for d in ds)
    row["changed"] = sum(d["changed"] for d in ds)
    return state, row


def main():
    cv2.setNumThreads(1)
    OUT.mkdir(exist_ok=True, parents=True)
    images = inventory()
    print("verified", len(images), flush=True)
    start = clock()
    worker = LiveWorker(SPEC)
    startup = (clock() - start) * 1000
    rows = []
    try:
        cached = Cached(worker)
        for i in range(6):
            for name in images if not i else PANEL:
                f = frame(images[name])
                pair = {}
                for route in ["base", "cached"] if i % 2 == 0 else ["cached", "base"]:
                    rec.screen = original if route == "base" else cached
                    # Paired cold-layout proof once per image; hot panel always forces
                    # the same classification work, never credits replay as a cache hit.
                    if hasattr(worker, "fast"):
                        worker.fast.cache.clear()
                    if i == 0:
                        worker.recognizer.layout = None
                    s, row = run(worker, f, f"{name}-{i}-{route}")
                    pair[route] = (signature(s), row)
                a, b = pair["base"], pair["cached"]
                rows.append(
                    dict(
                        sample=name, iteration=i, base=a[1], cached=b[1], delta=compare(a[0], b[0])
                    )
                )
                if len(rows) % 10 == 0:
                    print(len(rows), name, round(a[1]["ms"]), round(b[1]["ms"]), flush=True)
                save("replay.json", dict(start_ms=startup, rows=rows))
    finally:
        rec.screen = original
        t = clock()
        close = worker.close()
        save(
            "replay.json",
            dict(start_ms=startup, rows=rows, close=close, close_ms=(clock() - t) * 1000),
        )


if __name__ == "__main__":
    main()
