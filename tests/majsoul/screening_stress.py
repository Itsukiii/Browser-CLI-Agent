"""Serial runner for real worker ownership, debug publication and numeric probes."""

import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from types import MappingProxyType

import audit_replay as replay
import cv2
import numpy as np
from audit_replay import PANEL, PROCESS, SPEC, LiveWorker, clock, frame, run, signature
from majsoul.candidate_screen import ScreeningBank, screen
from majsoul.debug_web import Dashboard
from screening_probe import OUT, counts


def contention(paths):
    dashboard = Dashboard(max_history=1)
    w = LiveWorker(SPEC)
    reports = []
    rows = []
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            full = pool.submit(LiveWorker, SPEC).result()
            try:
                for i in range(6):
                    for name in ["01-0129", "02-0041"]:
                        ref = None
                        for busy, debug in [
                            (False, False),
                            (True, False),
                            (False, True),
                            (True, True),
                        ]:
                            f = frame(paths[name])
                            if hasattr(w, "fast"):
                                w.fast.cache.clear()
                            before = counts(w.recognizer)
                            other = (
                                pool.submit(full.scan, frame(paths[name]), False) if busy else None
                            )
                            state, row = run(w, f, str(len(rows)))
                            if ref is None:
                                ref = signature(state)
                            start = clock()
                            if debug:
                                assert dashboard.publish(
                                    dict(scan_seq=len(rows), state=state), f.data
                                )
                            row.update(
                                ms_publish=(clock() - start) * 1000,
                                full=busy,
                                debug=debug,
                                sample=name,
                                i=i,
                                equal=ref == signature(state),
                                rss_after=PROCESS.memory_info().rss,
                                counts=counts(w.recognizer) - before,
                            )
                            if other:
                                row["slow"] = other.result()[2]
                            rows.append(row)
            finally:
                reports.append(pool.submit(full.close).result())
    finally:
        reports.append(w.close())
        dashboard.close()
        replay.save(
            "pressure.json",
            dict(rows=rows, close=reports, backend=w.recognizer.banks["hand"].backend),
        )
    assert all(row["equal"] for row in rows)
    assert len({r["worker_thread"] for r in reports}) == 2


def precision(paths):
    rows = []

    class Checked(ScreeningBank):
        def rank(self, image, *args):
            a = screen(image, self.fixed)
            b = super().rank(image, *args)
            shift = max(abs(score - dict(b)[c]) for c, score in a)
            row["max_abs"] = max(row["max_abs"], shift)
            row["n"] += len(a)
            row["order_changes"] += int([k for k, _ in a[:2]] != [k for k, _ in b[:2]])
            return b

    w = LiveWorker(SPEC)
    try:
        w.recognizer.banks = MappingProxyType(
            {g: Checked("audit", g, b.templates, "matrix") for g, b in w.recognizer.banks.items()}
        )
        for name, f in paths.items():
            if hasattr(w, "fast"):
                w.fast.cache.clear()
            row = dict(sample=name, max_abs=0, n=0, order_changes=0)
            run(w, frame(f), name)
            rows.append(row)
    finally:
        replay.save("precision.json", dict(rows=rows, close=w.close()))
    assert max(r["max_abs"] for r in rows) < 1e-4


def threads(paths, cpus=None):
    import threadpoolctl

    if cpus:
        PROCESS.cpu_affinity(PROCESS.cpu_affinity()[:cpus])
    from majsoul.fast import FastRecognizer
    from majsoul.recognition import Recognizer

    w = LiveWorker(SPEC)
    rows = []
    try:
        engines = [
            FastRecognizer(Recognizer(SPEC.bundle, w.vision, backend=k))
            for k in ("cached", "matrix")
        ]
        for i in range(6):
            for name in PANEL[2:4]:
                data = frame(paths[name])
                results = []
                for engine in engines:
                    w.fast = engine
                    engine.cache.clear()
                    s, m = run(w, data, str(i) + name)
                    results.append((signature(s), m))
                rows.append(
                    dict(
                        i=i,
                        sample=name,
                        equal=results[0][0] == results[1][0],
                        cached=results[0][1],
                        matrix=results[1][1],
                    )
                )
    finally:
        label = os.getenv("OPENBLAS_NUM_THREADS", "default")
        replay.save(
            f"threads-{label}{f'--cpu{cpus}' if cpus else ''}.json",
            dict(
                rows=rows,
                close=w.close(),
                requested=label,
                logical_cpus=len(PROCESS.cpu_affinity()),
                numpy=np.__version__,
                blas=[
                    {
                        k: item.get(k)
                        for k in ("internal_api", "num_threads", "version", "architecture")
                    }
                    for item in threadpoolctl.threadpool_info()
                    if item["user_api"] == "blas"
                ],
            ),
        )
    assert all(row["equal"] for row in rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    modes = {"pressure": contention, "precision": precision, "threads": threads}
    parser.add_argument("mode", choices=modes)
    parser.add_argument("--cpus", type=int, choices=(1, 4))
    args = parser.parse_args()
    cv2.setNumThreads(1)
    replay.OUT = OUT
    if args.mode == "threads":
        threads(replay.inventory(), args.cpus)
    else:
        modes[args.mode](replay.inventory())
