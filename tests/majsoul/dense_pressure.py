"""Separate Fast and Full owners. Debug publish only, no disk or HTTP client."""

import time
from concurrent.futures import ThreadPoolExecutor

import audit_replay as replay
import cv2
from audit_replay import SPEC, LiveWorker, signature
from dense_bench import measure
from dense_probe import inputs
from majsoul.debug_web import Dashboard


def main():
    cv2.setNumThreads(1)
    samples = [f for i, f, _ in inputs() if 291 <= i <= 297]
    w = LiveWorker(SPEC)
    dashboard = Dashboard(max_history=1)
    rows = []
    refs = []
    close = []
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            full = pool.submit(LiveWorker, SPEC).result()
            try:
                for busy, debug in [(False, False), (True, True), (True, False), (False, True)]:
                    for i, f in enumerate(samples):
                        other = pool.submit(full.scan, f, False) if busy else None
                        state, row = measure(w, f, ("local", "test", 1, busy, debug))
                        if not busy and not debug:
                            refs.append(signature(state))
                        assert refs[i] == signature(state)
                        t = time.perf_counter()
                        if debug:
                            assert dashboard.publish(dict(scan_seq=len(rows), state=state), f.data)
                        row.update(
                            debug=debug, busy=busy, i=i, publish=(time.perf_counter() - t) * 1000
                        )
                        if other:
                            row["full_ms"] = other.result()[2]["recognition_ms"]
                        rows.append(row)
            finally:
                close.append(pool.submit(full.close).result())
    finally:
        close.append(w.close())
        dashboard.close()
        replay.save("pressure.json", dict(rows=rows, close=close))
    assert all(r["released"] for r in close)
    assert len({r["worker_thread"] for r in close}) == 2


if __name__ == "__main__":
    main()
