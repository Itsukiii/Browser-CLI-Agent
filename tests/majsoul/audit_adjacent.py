"""Observe actual differences, no cross-frame classification reuse."""

import cv2
import numpy as np
from audit_bank import Bank
from audit_replay import SPEC, LiveWorker, fields, frame, inventory, original, rec, run, save
from majsoul.fast import DOMAINS
from majsoul.geometry import rectify, symbol


def inspect_pair(prev, cur):
    a, old = prev
    b, new = cur
    diff = (a != b).any(axis=2)
    out = {}
    for (name, (x, y, w, h)), f, g in zip(
        new["boxes"].items(), old["fields"], new["fields"], strict=True
    ):
        mask = np.zeros(diff.shape, np.uint8)
        for tile in f + g:
            cv2.fillConvexPoly(mask, np.int32(tile["local_quad"]), 1)
        sl = np.s_[y : y + h, x : x + w]
        body = mask[sl] > 0
        d = diff[sl]
        same = exact = symbols = 0
        for left, right in zip(f, g, strict=False):
            if (
                left["local_quad"] != right["local_quad"]
                or left["orientation"] != right["orientation"]
            ):
                continue
            same += 1
            u, v = [
                rectify(image, left["local_quad"], left["orientation"], name == "hand")
                for image in (a, b)
            ]
            exact += int(np.array_equal(u, v))
            symbols += int(np.array_equal(symbol(u)[0], symbol(v)[0]))
        out[name] = dict(
            n=len(g),
            same_predictions=[t["value"] for t in f] == [t["value"] for t in g],
            same_geometry=same,
            exact_crop=exact,
            exact_symbol=symbols,
            changed=int(d.sum()),
            body_changed=int((body & d).sum()),
            background_changed=int((~body & d).sum()),
        )
    return out


def main():
    cv2.setNumThreads(1)
    paths = inventory()
    w = LiveWorker(SPEC)
    rows = []
    try:
        rec.screen = Bank(w)
        prev = None
        prior, rect = "", None
        for name, path in paths.items():
            if not name.startswith(("01-", "02-")):
                continue
            state, row = run(w, frame(path), name)
            layout = w.recognizer.layout
            x, y, width, h = w.recognizer.boxes["round"]
            cur = (
                layout.image,
                dict(
                    fields=[f["value"] for f in fields(state)],
                    boxes={n: w.recognizer.boxes[n] for n in DOMAINS},
                ),
            )
            if prev and name[:2] == prior[:2] and rect == layout.rect:
                domains = inspect_pair(prev, cur)
                guard = np.s_[y : y + h, x : x + width]
                rows.append(
                    dict(
                        sample=name,
                        guard_same=np.array_equal(prev[0][guard], cur[0][guard]),
                        reclassified=row["changed"],
                        domains=domains,
                    )
                )
            prev, prior, rect = cur, name, layout.rect
    finally:
        rec.screen = original
        save("adjacent.json", dict(rows=rows, close=w.close()))


if __name__ == "__main__":
    main()
