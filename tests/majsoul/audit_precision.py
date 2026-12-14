"""Compare raw competing peaks independently of acceptance and hot timings."""

import cv2
from audit_bank import Bank
from audit_replay import SPEC, LiveWorker, frame, inventory, original, rec, run, save


def main():
    cv2.setNumThreads(1)
    paths = inventory()
    worker = LiveWorker(SPEC)
    rows = []
    try:
        bank = Bank(worker)

        def check(img, templates):
            a = original(img, templates)
            b = bank(img, templates)
            other = dict(b)
            row["scores"] += len(a)
            row["top2_changes"] += int([i[0] for i in a[:2]] != [i[0] for i in b[:2]])
            row["max_abs"] = max(row["max_abs"], max(abs(v - other[k]) for k, v in a))
            row["matrix"] += int(tuple(map(id, templates.values())) in bank.groups)
            return a

        rec.screen = check
        for name, path in paths.items():
            row = dict(sample=name, scores=0, top2_changes=0, max_abs=0, matrix=0)
            if hasattr(worker, "fast"):
                worker.fast.cache.clear()
            run(worker, frame(path), name)
            rows.append(row)
    finally:
        rec.screen = original
        save("precision.json", dict(rows=rows, close=worker.close()))


if __name__ == "__main__":
    main()
