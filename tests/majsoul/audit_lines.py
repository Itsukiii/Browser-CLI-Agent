"""Separate fine-grained line trace pinned to df73cc6; excluded from throughput."""

import sys
from collections import Counter

import cv2
from audit_replay import PANEL, SPEC, LiveWorker, clock, frame, inventory, run, save
from majsoul.fast import FastRecognizer
from majsoul.recognition import Recognizer


def main():
    cv2.setNumThreads(1)
    paths = inventory()
    w = LiveWorker(SPEC)
    fast = FastRecognizer.recognize.__code__
    classify = Recognizer.classify.__code__
    rows = []

    def trace(fr, event, arg):
        if fr.f_code not in (fast, classify):
            return None
        prev = clock()
        line = 0

        def step(fr, event, arg):
            nonlocal prev, line
            now = clock()
            if fr.f_code is fast:
                key = (
                    "edge_reuse"
                    if 29 <= line <= 51
                    else "layout_read"
                    if 54 <= line <= 57
                    else "guard"
                    if 58 <= line <= 68
                    else "roi_prior_compare"
                    if 71 <= line <= 75
                    else None
                )
            else:
                key = (
                    "blank_path"
                    if 57 <= line <= 60
                    else "color"
                    if 61 <= line <= 76
                    else "sort1"
                    if 80 <= line <= 87
                    else "sort2"
                    if line == 103
                    else None
                )
            if key:
                totals[key] += (now - prev) * 1000
            line = fr.f_lineno
            prev = clock()
            return step

        return step

    try:
        assert fast.co_firstlineno == 23 and classify.co_firstlineno == 53
        for i in range(6):
            for name in PANEL:
                totals = Counter()
                f = frame(paths[name])
                sys.settrace(trace)
                try:
                    _, row = run(w, f, name + str(i))
                finally:
                    sys.settrace(None)
                rows.append(dict(sample=name, i=i, ms=row["ms"], lines=totals))
    finally:
        save("lines.json", dict(rows=rows, close=w.close()))


if __name__ == "__main__":
    main()
