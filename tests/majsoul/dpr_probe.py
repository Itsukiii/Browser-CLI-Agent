"""Rebuild anonymous live metrics and profile the original observer on private frames."""

import base64
import cProfile
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime
from io import BytesIO
from pathlib import Path
from types import ModuleType

import audit_replay as replay
import cv2
import numpy as np
from audit_replay import PRIVATE, SPEC, LiveWorker, clock, frame
from dense_stats import stats
from majsoul.geometry import rectify
from PIL import Image

from bca.core.browser.geometry import Geometry

BASE = "a8d848a8c33b6afdc7a905f534e1817509534770"
OUT = Path("docs/evidence/LITE-05/high-dpr")
OUT.mkdir(exist_ok=True, parents=True)
ROOT = PRIVATE / "live-river"
replay.OUT = OUT


def old(name):
    path = (
        "src/bca/core/browser/capture.py"
        if name == "capture"
        else "plugins/majsoul/" + name + ".py"
    )
    mod = ModuleType(("bca.core.browser." if name == "capture" else "majsoul.") + "old_" + name)
    exec(
        compile(subprocess.check_output(["git", "show", BASE + ":" + path]), path, "exec"),
        mod.__dict__,
    )
    return mod


def geometry(w, h, dpr):
    size = w / dpr, h / dpr
    return Geometry(*size, 0, 0, dpr, 1, ("offline", 1), size, size, (0, 0), size)


def inputs():
    logs = [
        json.loads(line)
        for line in (ROOT / "log.txt").read_text(encoding="utf-8-sig").splitlines()
        if line.startswith("{")
    ]
    assert len(logs) == 55
    seen = set()
    for i, line in enumerate((ROOT / "index.jsonl").read_text().splitlines(), 1):
        m = json.loads(line)
        p = ROOT / m["file"]
        a = json.loads(p.with_suffix(".json").read_text())
        f = frame(p)
        assert i == m["seq"] == a["seq"]
        assert m["frame_id"] == a["frame_id"] == a["state"]["source"]["id"] not in seen
        assert m["captured_at"] == a["captured_at"] and a["viewport"]["device_scale_factor"] == 1.5
        f.captured_at = datetime.fromisoformat(a["captured_at"])
        f.frame_id = a["frame_id"]
        seen.add(f.frame_id)
        assert hashlib.sha256(f.data).hexdigest() == m["sha256"] == a["sha256"]
        with Image.open(BytesIO(f.data)) as im:
            assert im.size == (2298, 1227) and im.format == "PNG"
            im.verify()
        with Image.open(BytesIO(f.data)) as im:
            im.load()
        log = logs[i - 1] if i <= 55 else None
        assert m["published"] == bool(log)
        if log:
            assert log["scan_seq"] == i and log["frame_id"] == f.frame_id
        yield i, f, a, log
    assert len(seen) == 56


def live():
    rows = []
    for i, f, a, log in inputs():
        ds = []
        for k, d in a["state"]["domains"].items():
            assert d["capture_frame_id"] == f.frame_id and d["captured_at"] == a["captured_at"]
            if log:
                assert log["domains"][k]["checked_at"] == d["checked_at"]
            data = {
                n: v
                for n, v in d.items()
                if isinstance(v, (float, int)) or n in ("check_mode", "resync_reason")
            }
            data["offset"] = (
                datetime.fromisoformat(d["checked_at"]) - f.captured_at
            ).total_seconds()
            ds.append(data)
        if i == 1:
            start = f.captured_at
        rows.append(
            dict(
                seq=i,
                sha=a["sha256"],
                size=len(f.data),
                rss=a["rss"],
                cpu=a["cpu_s"],
                at=(f.captured_at - start).total_seconds(),
                domains=ds,
                timing=log["timing"] if log else None,
            )
        )
    result = {}
    for lo, hi in [(1, 15), (16, 36), (37, 55)]:
        w = rows[lo - 1 : hi]
        span = w[-1]["timing"]["complete_s"] - w[0]["timing"]["complete_s"]
        elapsed = span + w[0]["timing"]["end_to_end_ms"] / 1000
        out = dict(
            span=span,
            hz=[len(w) / elapsed, (len(w) - 1) / span],
            top10=sorted([r["timing"]["end_to_end_ms"], r["seq"]] for r in w)[::-1][:10],
        )
        out["times"] = {
            k: stats(r["timing"][k] for r in w) for k in w[0]["timing"] if k.endswith("_ms")
        }
        out["gap"] = stats(
            1000 * (b["timing"]["complete_s"] - a["timing"]["complete_s"])
            for a, b in zip(w, w[1:], strict=False)
        )
        out["other"] = stats(
            t["end_to_end_ms"] - t["capture_ms"] - t["recognition_ms"] - t["decode_ms"]
            for t in (r["timing"] for r in w)
        )
        out["jobs"] = stats(sum(d["jobs"] for d in r["domains"]) for r in w)
        for j in range(5):
            ds = [r["domains"][j] for r in w]
            times = [r["at"] + d["offset"] for r, d in zip(w, ds, strict=True)]
            out[str(j)] = {
                k: stats(d[k] for d in ds if k in d)
                for k in ds[0]
                if isinstance(ds[0][k], (int, float))
            }
            out[str(j)].update(
                hz=(len(w) - 1) / (times[-1] - times[0]),
                gap=stats(b - a for a, b in zip(times, times[1:], strict=False)),
                modes=Counter(d["check_mode"] for d in ds),
            )
        result[lo] = out
        print(lo, out["hz"], out["jobs"], out["other"])
    replay.save("live.json", dict(rows=rows, windows=result))


def profile_times(prof):
    times = Counter()
    for e in prof.getstats():
        code = e.code
        if hasattr(code, "co_name") and code.co_name in (
            "symbol",
            "rectify",
            "order_tiles",
            "tile_faces",
            "locate",
            "rank",
            "match",
            "classify",
            "recognize",
            "prepare",
            "reuse",
            "deepcopy",
        ):
            times[code.co_name] += round(e.totaltime * 1000, 3)
    return times


def profile():
    w = LiveWorker(SPEC)
    rec = old("recognition").Recognizer(SPEC.bundle, w.vision)
    w.fast = old("fast").FastRecognizer(rec)
    match = w.vision.match
    tiles = rec.tiles

    def measure_tiles(region, *args, **kwargs):
        with cProfile.Profile() as pr:
            result = tiles(region, *args, **kwargs)
        by_domain[region] = profile_times(pr)
        return result

    rec.tiles = measure_tiles

    def trace(*args):
        c = sys._getframe(1)
        parent = c.f_back
        while parent.f_code.co_name != "tiles":
            parent = parent.f_back
        t = parent.f_locals
        a = c.f_locals
        phase = (
            "fallback"
            if a["exhaustive"]
            else "blur"
            if "blurred" in a
            else "extra"
            if t["options"]
            else "pair"
        )
        result = match(*args)
        jobs[t["region"]][phase] += 1
        if result.status != "MATCHED":
            jobs[t["region"]][result.status] += 1
        return result

    rows = []
    try:
        for i, f, a, _log in inputs():
            jobs = {
                k: Counter()
                for k in (
                    "hand",
                    "discards.self",
                    "discards.right",
                    "discards.opposite",
                    "discards.left",
                )
            }
            w.vision.match = trace
            by_domain = {}
            state, _, _, _ = w.fast_scan(f, ("offline", "replay", 1))
            w.vision.match = match
            times = Counter()
            for metrics in by_domain.values():
                times.update(metrics)
            assert all(
                d["jobs"] == sum(j[k] for k in ("pair", "extra", "blur", "fallback"))
                for d, j in zip(a["state"]["domains"].values(), jobs.values(), strict=True)
            ), i
            angles = []
            for k, d in state["domains"].items():
                live_domain = a["state"]["domains"][k]
                assert all(
                    d[m] == live_domain[m] for m in ("jobs", "detected", "unknown", "rotations")
                )
            for t in state["players"]["left"]["discards"]["value"]:
                _, _, u, v = t["local_box"]
                if 40 <= u <= 51 and 35 <= v <= 45:
                    options = [
                        rec.classify(rectify(rec.layout.image, t["local_quad"], ang), "table_face")
                        for ang in (0, 180)
                    ]
                    angles.append(
                        [
                            t["visible_index"],
                            u,
                            v,
                            t["horizontal"],
                            t["confidence"],
                            *[[x[0] is not None, x[1]] for x in options],
                        ]
                    )
            rgb = rec.layout.image
            st = clock()
            with Image.open(BytesIO(f.data)) as im:
                original = np.array(im.convert("RGB"))
            decode = clock()
            x, y, u, v = rec.layout.rect
            assert np.array_equal(cv2.resize(original[y : y + v, x : x + u], (1600, 900)), rgb)
            end = clock()
            enc = base64.b64encode(f.data)
            t = clock()
            data = base64.b64decode(enc, validate=True)
            b = clock()
            with Image.open(BytesIO(data)) as im:
                im.verify()
            c = clock()
            with Image.open(BytesIO(data)) as im:
                im.load()
                d = clock()
                pixels = im.tobytes() if im.mode == "RGB" else im.convert("RGB").tobytes()
                e = clock()
                assert np.array_equal(
                    original, np.frombuffer(pixels, np.uint8).reshape(original.shape)
                )
            rows.append(
                dict(
                    seq=i,
                    jobs=jobs,
                    angles=angles,
                    profile=times,
                    by_domain=by_domain,
                    rect=[x, y, u, v],
                    ms=[
                        round(1000 * (j - k), 3)
                        for j, k in [(decode, st), (end, decode), (b, t), (c, b), (d, c), (e, d)]
                    ],
                )
            )
    finally:
        replay.save("profile.json", dict(rows=rows, close=w.close()))
    print(len(rows))


if __name__ == "__main__":
    cv2.setNumThreads(1)
    live()
    profile()
