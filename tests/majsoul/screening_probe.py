"""Read-only offline comparison against the exact approved pre-refactor recognizer."""

import argparse
import os
import subprocess
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory

import audit_replay as replay
import cv2
from audit_replay import PANEL, PROCESS, SPEC, LiveWorker, clock, compare, frame, run, signature
from majsoul.fast import FastRecognizer
from majsoul.recognition import Recognizer

OUT = Path("docs/evidence/LITE-05/screening-refactor")
BASE = "1ef565faadf5deea7a62c1137086137acba58270"


def old_recognizer():
    # Use git objects so the baseline cannot silently inherit the new class.
    with TemporaryDirectory() as td:
        src = Path(td) / "recognition.py"
        src.write_bytes(
            subprocess.check_output(["git", "show", BASE + ":plugins/majsoul/recognition.py"])
        )
        spec = spec_from_file_location("majsoul.original_recognition", src)
        mod = module_from_spec(spec)
        spec.loader.exec_module(mod)

        class Old(mod.Recognizer):
            exhaustive = 0

            def classify(self, *args, **kwargs):
                self.exhaustive += int(kwargs.get("exhaustive", False))
                return super().classify(*args, **kwargs)

        return Old


def counts(rec):
    if not hasattr(rec, "banks"):
        return Counter(exhaustive=rec.exhaustive)
    return sum((b.counts for b in rec.banks.values()), Counter())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["p0", "p1"])
    args = parser.parse_args()
    cv2.setNumThreads(1)
    OUT.mkdir(exist_ok=True, parents=True)
    replay.OUT = OUT
    paths = replay.inventory()
    old = old_recognizer()
    modes = ["old", "cached"] if args.stage == "p0" else ["old", "cached", "matrix"]
    rows = []
    data = dict(blas=os.getenv("OPENBLAS_NUM_THREADS", "default"), init={}, rows=rows)
    start = clock()
    worker = LiveWorker(SPEC)
    data["worker_ms"] = (clock() - start) * 1000
    try:
        engines = {}
        for mode in modes:
            rss = PROCESS.memory_info().rss
            start = clock()
            r = (
                old(SPEC.bundle, worker.vision)
                if mode == "old"
                else Recognizer(SPEC.bundle, worker.vision, backend=mode)
            )
            engines[mode] = FastRecognizer(r)
            data["init"][mode] = dict(
                ms=(clock() - start) * 1000, rss_delta=PROCESS.memory_info().rss - rss
            )
        for i in range(6):
            for j, name in enumerate(paths if not i else PANEL):
                f = frame(paths[name])
                shift = (i + j) % len(modes)
                row = dict(sample=name, i=i, first=modes[shift])
                results = {}
                for mode in modes[shift:] + modes[:shift]:
                    fast = worker.fast = engines[mode]
                    fast.cache.clear()
                    if not i:
                        fast.rec.layout = None
                    prior = counts(fast.rec)
                    s, metrics = run(worker, f, f"{i}-{name}-{mode}")
                    metrics["counts"] = counts(fast.rec) - prior
                    row[mode] = metrics
                    results[mode] = signature(s)
                row["delta"] = {k: compare(results["old"], results[k]) for k in modes[1:]}
                rows.append(row)
                if len(rows) % 20 == 0:
                    print(len(rows), flush=True)
    finally:
        data["close"] = worker.close()
        replay.save(args.stage + ".json", data)
    assert len(rows) == 124 and data["close"]["released"]
    for row in rows:
        for k in modes[1:]:
            assert not row["delta"][k], row["sample"]
            assert row[k]["jobs"] == row["old"]["jobs"], row["sample"]
            assert row[k]["counts"].get("exhaustive", 0) == row["old"]["counts"].get(
                "exhaustive", 0
            ), row["sample"]


if __name__ == "__main__":
    main()
