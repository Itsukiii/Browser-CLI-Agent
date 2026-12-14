"""Local-only real-frame replay. Never serialize state or candidate names to evidence."""

import cProfile
import hashlib
import json
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from types import ModuleType

import audit_replay as replay
import cv2
from audit_replay import PRIVATE, SPEC, LiveWorker, fields, frame
from PIL import Image

BASE = "fd67993b80803c90ecb60bc57ca86eec9d5b3b72"
OUT = Path("docs/evidence/LITE-05/live-p1-dense")
LIVE = PRIVATE / "live-p1"
OUT.mkdir(parents=True, exist_ok=True)
replay.OUT = OUT


def original(name):
    path = f"plugins/majsoul/{name}.py"
    mod = ModuleType("majsoul.base_" + name)
    exec(
        compile(subprocess.check_output(["git", "show", BASE + ":" + path]), path, "exec"),
        mod.__dict__,
    )
    return mod


def inputs():
    seen = set()
    for m in map(json.loads, (LIVE / "index.jsonl").read_text().splitlines()):
        p = LIVE / m["file"]
        s = json.loads(p.with_suffix(".json").read_text())["snapshot"]
        assert s["source"]["frame_id"] == m["frame_id"] not in seen
        seen.add(m["frame_id"])
        assert (
            s["captured_at"] == m["captured_at"]
            and s["source"]["viewport"]["device_scale_factor"] == 1
        )
        assert hashlib.sha256(p.read_bytes()).hexdigest() == m["sha256"]
        with Image.open(p) as img:
            assert img.size == (1368, 714)
            img.verify()
        f = frame(p)
        f.captured_at = datetime.fromisoformat(m["captured_at"])
        f.frame_id = m["frame_id"]
        yield m["seq"], f, s
    assert len(seen) == 62


def diagnose():
    w = LiveWorker(SPEC)
    times = Counter()
    rec = original("recognition")
    w.fast = original("fast").FastRecognizer(rec.Recognizer(SPEC.bundle, w.vision))
    match = w.vision.match
    rows = []

    def trace(image, template, key):
        c = sys._getframe(1)
        t = c.f_back
        while t.f_code.co_name != "tiles":
            t = t.f_back
        a, b = c.f_locals, t.f_locals
        phase = (
            "fallback"
            if a["exhaustive"]
            else "blur"
            if "blurred" in a
            else "rotation"
            if b["horizontal"]
            else "initial"
        )
        start = time.perf_counter()
        r = match(image, template, key)
        ms = (time.perf_counter() - start) * 1000
        obj = (b["region"], tuple(b["d"]["box"]))
        calls.setdefault(obj, []).append([phase, b["direction"], r.status, round(ms, 4)])
        return r

    w.vision.match = trace
    try:
        for i, f, s in inputs():
            calls = {}
            prof = cProfile.Profile()
            prof.enable()
            state, _, timing, _ = w.fast_scan(f, ("target", "s", 1))
            prof.disable()
            inclusive = Counter()
            for e in prof.getstats():
                code = e.code
                if hasattr(code, "co_name"):
                    name = Path(code.co_filename).stem + "." + code.co_name
                    times[name] += round(e.inlinetime * 1000, 2)
                    if name in {
                        "geometry.symbol",
                        "geometry.order_tiles",
                        "geometry.rectify",
                        "geometry.tile_faces",
                        "geometry.locate",
                        "candidate_screen.rank",
                        "recognition.classify",
                        "recognition.tiles",
                        "native.match",
                        "resource.override_image",
                        "tasker.post_recognition",
                        "tasker._task_wait",
                        "_native_vision.normalize",
                        "fast.recognize",
                        "copy.deepcopy",
                        "candidate_screen.red_ratio",
                    }:
                        inclusive[name] += round(e.totaltime * 1000, 3)
            obs = []
            for field in fields(state):
                for t in field["value"]:
                    jobs = calls.get((t["region"], tuple(t["local_box"])), [])
                    candidates = t["candidates"]
                    if t["value"] is not None:
                        cause = "accepted"
                    elif not candidates:
                        cause = "blank_or_unavailable"
                    elif candidates[0]["color_delta"] > 0.23:
                        cause = "color"
                    elif candidates[0]["score"] < 0.68:
                        cause = "below_threshold"
                    else:
                        cause = "orientation_or_margin"
                    obs.append(
                        [
                            t["region"],
                            t["visible_index"],
                            int(t["value"] is None),
                            t["horizontal"],
                            t["local_box"][2:],
                            cause,
                            jobs,
                        ]
                    )
            live = list(s["state"]["domains"].values())
            rows.append(
                dict(
                    seq=i,
                    sha=hashlib.sha256(f.data).hexdigest(),
                    live=[
                        {
                            k: d[k]
                            for k in (
                                "detected",
                                "unknown",
                                "jobs",
                                "native_ms",
                                "rotations",
                                "retries",
                                "check_ms",
                            )
                        }
                        for d in live
                    ],
                    timing=s["timing"],
                    objects=obs,
                    inclusive_ms=inclusive,
                    replay_decode=round(timing["decode_ms"], 3),
                )
            )
            assert sum(len(o[-1]) for o in obs) == sum(d["jobs"] for d in live), i
    finally:
        close = w.close()
        replay.save(
            "profile.json", dict(close=close, exclusive_ms=times.most_common(90), rows=rows)
        )
    print(len(rows), close)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    diagnose()
