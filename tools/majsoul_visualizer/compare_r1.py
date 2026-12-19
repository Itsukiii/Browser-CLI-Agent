"""Interleaved offline R0/R1 comparison. Run from a disposable directory."""

import argparse
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import cv2
import psutil
from majsoul.live_worker import LiveWorker

from bca.lite.vision_resources import OCRModelSpec, ResourceSpec

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "plugins/majsoul/res"


def signature(state):
    fields = [state["self"]["hand"]] + [p["discards"] for p in state["players"].values()]
    tiles = [t for f in fields for t in f["value"]]
    values = [
        (
            f["region"],
            f["status"],
            [
                (
                    t["value"],
                    t["status"],
                    t["orientation"],
                    t["horizontal"],
                    t["quad"],
                    t.get("classification_source_frame_id"),
                )
                for t in f["value"]
            ],
        )
        for f in fields
    ]
    return dict(
        signature=hashlib.sha256(json.dumps(values).encode()).hexdigest(),
        tiles=len(tiles),
        unknown=sum(t["value"] is None for t in tiles),
        scores=[t["confidence"] for t in tiles],
        top2=[[c["code"] for c in t["candidates"][:2]] for t in tiles],
    )


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ocr", type=Path)
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    proc = psutil.Process()
    spec = ResourceSpec(RES, OCRModelSpec(args.ocr, ROOT / "docs/lite/models/ppocr-v3-zh.json"))
    frames = [
        SimpleNamespace(
            frame_id=p.stem,
            captured_at=datetime.now(UTC),
            page_id="pc",
            session_id="pc",
            data=p.read_bytes(),
        )
        for p in sorted((ROOT / "tests/majsoul/data/pc").glob("*.png"))
    ]
    modes = ["maa", "opencv"]
    seen = {}
    for r in range(args.rounds):
        for backend in modes[:: 1 if r % 2 == 0 else -1]:
            w = LiveWorker(spec, tile_backend=backend)
            try:
                rec = w.recognizer
                temp = rec.templates["hand"]["1s"]
                padded = cv2.copyMakeBorder(temp, 4, 4, 4, 4, cv2.BORDER_REPLICATE)
                for mode in ["micro", "tile", "fast", "full"]:
                    samples = frames if mode in ("fast", "full") else range(20)
                    for i, frame in enumerate(samples):
                        jobs = w.vision.jobs
                        cpu = time.process_time()
                        start = time.perf_counter()
                        if mode == "micro":
                            out = rec._candidate(padded, temp, "1s", {"1s"}, {})
                        elif mode == "tile":
                            out = rec.classify(temp, "hand")
                        elif mode == "fast":
                            out = w.fast_scan(frame, ("pc", "pc", 1, 0, 0))[0]
                        else:
                            out = w.scan(frame, False)[0]
                        ms = (time.perf_counter() - start) * 1000
                        used = (time.process_time() - cpu) * 1000
                        if mode == "micro":
                            info = dict(signature=out["status"], scores=[out["score"]])
                        elif mode == "tile":
                            info = dict(signature=out[0], scores=[out[1]])
                        else:
                            info = signature(out)
                        key = (r, mode, i)
                        ref = seen.setdefault(key, info)
                        same = ref["signature"] == info["signature"]
                        delta = (
                            max(
                                (
                                    abs(a - b)
                                    for a, b in zip(ref["scores"], info["scores"], strict=True)
                                ),
                                default=0,
                            )
                            if same
                            else None
                        )
                        print(
                            json.dumps(
                                dict(
                                    round=r,
                                    backend=backend,
                                    mode=mode,
                                    index=i,
                                    ms=ms,
                                    cpu_ms=used,
                                    rss_mib=proc.memory_info().rss / 2**20,
                                    jobs=w.vision.jobs - jobs,
                                    same=same,
                                    delta=delta,
                                    top2_same=ref.get("top2") == info.get("top2"),
                                    tiles=info.get("tiles"),
                                    unknown=info.get("unknown"),
                                )
                            ),
                            flush=True,
                        )
                        if not w.vision.native.tasker.clear_cache():
                            raise RuntimeError("cache clear failed")
            finally:
                if not w.close()["released"]:
                    raise RuntimeError("native release failed")


if __name__ == "__main__":
    run()
