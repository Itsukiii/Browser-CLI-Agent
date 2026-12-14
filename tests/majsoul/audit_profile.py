"""Exclusive wall attribution. Only run in a dedicated single-worker process."""

import copy
import json
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from audit_replay import PANEL, SPEC, LiveWorker, clock, frame, inventory, rec, run, save
from maa.job import TaskJob
from majsoul import fast, native


class Timers:
    def __init__(self):
        self.stack = []
        self.calls = Counter()
        self.ms = Counter()
        self.inclusive = Counter()

    def wrap(self, ctx, obj, attr, key):
        func = getattr(obj, attr)

        def measured(*args, **kwargs):
            label = key
            if key == "classify" and kwargs.get("exhaustive"):
                label = "fallback"
            if key == "screen":
                self.calls["classes"] += len(args[1])
            if key == "cvtColor" and args[1] == cv2.COLOR_RGB2BGR:
                label = "rgb_to_bgr"
            if key == "GaussianBlur" and args[0].shape == (72, 48, 3):
                self.calls["blurred_images"] += 1
            item = [label, 0.0]
            self.stack.append(item)
            start = clock()
            try:
                value = func(*args, **kwargs)
                if key == "tile_faces":
                    self.calls["faces"] += len(value)
                if key == "classify" and value[0] == "5z":
                    self.calls["blank"] += 1
                if key == "normalize" and value.diagnostic:
                    self.calls["errors"] += 1
                if key == "classify":
                    self.calls["unknown_pose"] += int(value[0] is None)
                    if value[0] in ("1s", "8p", "0m", "0p", "0s"):
                        self.calls["special_" + value[0]] += 1
                return value
            finally:
                elapsed = (clock() - start) * 1000
                self.stack.pop()
                if self.stack:
                    self.stack[-1][1] += elapsed
                self.calls[label] += 1
                self.ms[label] += elapsed - item[1]
                self.inclusive[label] += elapsed

        ctx.enter_context(patch.object(obj, attr, measured))

    def install(self, ctx, w):
        for obj, attrs in [
            (rec, "tile_faces rectify symbol screen order_tiles"),
            (fast, "locate region_box"),
            (cv2, "matchTemplate cvtColor resize GaussianBlur"),
            (np, "ptp array_equal"),
            (copy, "deepcopy"),
            (Path, "read_text"),
            (json, "loads"),
            (w.recognizer, "classify tiles"),
            (w.vision, "match"),
            (w.vision.native.resource, "override_image"),
            (w.vision.native.tasker, "post_recognition"),
            (TaskJob, "wait"),
            (native, "normalize"),
        ]:
            for a in attrs.split():
                self.wrap(ctx, obj, a, a)


def main():
    cv2.setNumThreads(1)
    paths = inventory()
    w = LiveWorker(SPEC)
    rows = []
    try:
        for i in range(6):
            for name in paths if i == 0 else PANEL:
                f = frame(paths[name])
                if not i:
                    w.recognizer.layout = None
                t = Timers()
                with ExitStack() as ctx:
                    t.install(ctx, w)
                    _, row = run(w, f, name + str(i))
                t.ms["other"] = row["ms"] - row["decode_ms"] - sum(t.ms.values())
                rows.append(
                    dict(
                        sample=name,
                        iteration=i,
                        calls=t.calls,
                        exclusive=t.ms,
                        fallback_inclusive=t.inclusive["fallback"],
                        **row,
                    )
                )
    finally:
        save("profile.json", dict(rows=rows, close=w.close()))


if __name__ == "__main__":
    main()
