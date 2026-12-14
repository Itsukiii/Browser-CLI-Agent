"""Interleaved baseline and production replay. Diff flags only, no labels."""

import json
import time
from datetime import datetime

import audit_replay as replay
import cv2
from audit_replay import PROCESS, SPEC, LiveWorker, fields, frame, signature
from dense_probe import inputs, original
from majsoul.fast import FastRecognizer
from majsoul.recognition import Recognizer


def measure(w, f, binding):
    cpu = time.process_time()
    start = time.perf_counter()
    state, _, timing, _ = w.fast_scan(f, binding)
    row = dict(
        ms=round((time.perf_counter() - start) * 1000, 3),
        cpu=round((time.process_time() - cpu) * 1000, 3),
        rss=PROCESS.memory_info().rss,
        decode=round(timing["decode_ms"], 3),
    )
    ds = list(state["domains"].values())
    row["jobs"] = sum(d["jobs"] for d in ds)
    row["domains"] = [
        [
            d.get(k, 0)
            for k in (
                "detected",
                "unknown",
                "jobs",
                "reused_tiles",
                "newly_classified_tiles",
                "appended_tiles",
                "revoked_tail_tiles",
                "native_jobs_saved",
            )
        ]
        + [round(d.get("append_ms", 0), 3), d.get("resync_reason")]
        for d in ds
    ]
    return state, row


def bench(rounds=5):
    rows = []
    splits = []
    old = original("recognition")
    fast = original("fast")
    paths = replay.inventory()
    w = LiveWorker(SPEC)
    try:
        for n in range(rounds):
            engines = dict(
                old=fast.FastRecognizer(old.Recognizer(SPEC.bundle, w.vision)),
                new=FastRecognizer(Recognizer(SPEC.bundle, w.vision)),
                fresh=fast.FastRecognizer(Recognizer(SPEC.bundle, w.vision)),
            )
            seen = {}

            def pair(i, f, group, n=n, engines=engines, seen=seen):
                data = {}
                row = dict(i=i, n=n)
                modes = ["new", "old"] if (n + len(rows)) % 2 else ["old", "new"]
                if n == 0:
                    modes.append("fresh")
                for mode in modes:
                    w.fast = engines[mode]
                    if mode != "new":
                        w.fast.cache.clear()
                    data[mode], row[mode] = measure(w, f, (group, "offline", 1))
                for field in fields(data["new"]):
                    for t in field["value"]:
                        assert t["capture_frame_id"] == f.frame_id
                        key = (
                            group,
                            t["classification_source_frame_id"],
                            field["region"],
                            t["visible_index"],
                        )
                        v = (t["classified_at"], t["value"], t["orientation"], t["status"])
                        if t["classification_source_frame_id"] == f.frame_id:
                            seen[key] = v
                        assert seen[key] == v
                if not n:
                    row["delta"] = replay.compare(signature(data["old"]), signature(data["new"]))
                    row["cache"] = replay.compare(signature(data["fresh"]), signature(data["new"]))
                    if isinstance(i, int):
                        for seat in (2, 4):
                            prior, current = [
                                fields(data[k])[seat]["value"] for k in ("old", "new")
                            ]
                            old_boxes = {tuple(t["local_box"]): t for t in prior}
                            new_boxes = {tuple(t["local_box"]): t for t in current}
                            for box in old_boxes.keys() & new_boxes.keys():
                                assert old_boxes[box]["value"] == new_boxes[box]["value"]
                            removed = [
                                j
                                for j, t in enumerate(prior)
                                if tuple(t["local_box"]) not in new_boxes
                            ]
                            added = [
                                j
                                for j, t in enumerate(current)
                                if tuple(t["local_box"]) not in old_boxes
                            ]
                            if removed or added:
                                assert all(prior[j]["value"] is None for j in removed)
                                splits.append(
                                    [
                                        i,
                                        ("right" if seat == 2 else "left"),
                                        removed,
                                        added,
                                        sum(current[j]["value"] is not None for j in added),
                                    ]
                                )
                rows.append(row)

            for i, f, _ in inputs():
                pair(i, f, "live")
            print(n, len(rows), flush=True)
            if n == 0:
                for name, p in paths.items():
                    f = frame(p)
                    if not name.startswith("pc"):
                        m = json.loads(p.with_suffix(".json").read_text())
                        f.captured_at = datetime.fromisoformat(m["captured_at"])
                        f.frame_id = m["frame_id"]
                    pair(name, f, name if name.startswith("pc") else name.split("-")[0])
    finally:
        replay.save("paired.json", dict(close=w.close(), rows=rows))
    replay.save("splits.json", splits)
    assert len(rows) == rounds * 62 + 84
    assert all(d[1] >= 0 and d[2] == [6] for r in rows for d in r.get("cache", []))


if __name__ == "__main__":
    cv2.setNumThreads(1)
    bench()
