"""Serial pair comparisons. No screenshot or per-tile business data in saved results."""

import base64
import json
import time
from datetime import datetime
from io import BytesIO

import audit_replay as ar
import cv2
import dense_probe
from audit_replay import PROCESS, SPEC, LiveWorker, clock, frame, signature
from dpr_probe import OUT, geometry, inputs, old
from majsoul.fast import FastRecognizer
from majsoul.recognition import Recognizer
from PIL import Image

from bca.core.browser.capture import CapturedRGB, _decode_crop

ar.OUT = OUT


def samples(history):
    for i, f, _, _ in inputs():
        yield i, f, "high", 1.5
    if not history:
        return
    for i, f, _ in dense_probe.inputs():
        yield "low-" + str(i), f, "low", 1
    for name, p in ar.inventory().items():
        f = frame(p)
        if not name.startswith("pc"):
            m = json.loads(p.with_suffix(".json").read_text())
            f.captured_at = datetime.fromisoformat(m["captured_at"])
            f.frame_id = m["frame_id"]
        yield name, f, name if name.startswith("pc") else name.split("-")[0], 1.5


def scan(w, source, binding):
    state, _, t, _ = w.fast_scan(source, binding)
    ds = list(state["domains"].values())
    return state, dict(
        decode=t["decode_ms"],
        fast=t["recognition_ms"],
        domains=[
            [
                d.get(k, 0)
                for k in (
                    "detected",
                    "unknown",
                    "jobs",
                    "reused_tiles",
                    "check_ms",
                    "native_ms",
                    "rotations",
                )
            ]
            for d in ds
        ],
        jobs=sum(d["jobs"] for d in ds),
    )


def bench(rounds=5):
    cv2.setNumThreads(1)
    fast, rec, cap = old("fast"), old("recognition"), old("capture")
    w = LiveWorker(SPEC)
    rows = []
    try:
        for n in range(rounds):
            engines = dict(
                old=fast.FastRecognizer(rec.Recognizer(SPEC.bundle, w.vision)),
                new=FastRecognizer(Recognizer(SPEC.bundle, w.vision)),
                angle=fast.FastRecognizer(Recognizer(SPEC.bundle, w.vision)),
            )
            seen = {}
            for i, f, group, dpr in samples(n == 0):
                row = dict(i=i, n=n)
                enc = base64.b64encode(f.data)
                with Image.open(BytesIO(f.data)) as im:
                    f.width, f.height = im.size
                g = geometry(f.width, f.height, dpr)
                states = {}
                for mode in ["new", "old"] if (len(rows) + n) % 2 else ["old", "new"]:
                    w.fast = engines[mode]
                    cpu = time.process_time()
                    start = clock()
                    if mode == "old":
                        raw = cap._decode_crop(enc, g, None)
                        source = f
                    else:
                        raw = _decode_crop(enc, g, None, True)
                        source = CapturedRGB(f, raw[4])
                    after = clock()
                    state, metric = scan(w, source, (group, "s", 1))
                    metric.update(
                        total=(clock() - start) * 1000,
                        post=(after - start) * 1000,
                        cpu=(time.process_time() - cpu) * 1000,
                        rss=PROCESS.memory_info().rss,
                    )
                    row[mode] = metric
                    states[mode] = state
                    assert raw[0] == f.data
                    if mode == "new":
                        for field in ar.fields(state):
                            for t in field["value"]:
                                assert (
                                    t["capture_frame_id"] == f.frame_id
                                    and t["classification_source_frame_id"] == t["source_id"]
                                )
                                k = (group, t["source_id"], t["region"], t["visible_index"])
                                value = (
                                    t["classified_at"],
                                    t["value"],
                                    t["orientation"],
                                    t["status"],
                                )
                                if t["source_id"] == f.frame_id:
                                    seen[k] = value
                                assert seen[k] == value
                if not n:
                    with Image.open(BytesIO(f.data)) as im:
                        assert im.convert("RGB").tobytes() == _decode_crop(enc, g, None, True)[4]
                    w.fast = engines["angle"]
                    angle, row["angle"] = scan(w, f, (group, "s", 1))
                    row["cache"] = ar.compare(signature(angle), signature(states["new"]))
                    row["diff"] = ar.compare(signature(states["old"]), signature(states["new"]))
                    row["rect"] = states["new"]["game_rect"][2]
                    row["size"] = [f.width, f.height]
                    row["boxes"] = [
                        [t["local_box"][2:] for t in field["value"]]
                        for field in ar.fields(state)[::4]
                    ]
                rows.append(row)
                if len(rows) % 50 == 0:
                    print(len(rows), flush=True)
    finally:
        ar.save(
            "paired.json", dict(rows=rows, close=w.close(), peak=PROCESS.memory_info().peak_wset)
        )
    assert len(rows) == rounds * 56 + 146
    assert not any(r.get("cache") for r in rows)


if __name__ == "__main__":
    bench()
