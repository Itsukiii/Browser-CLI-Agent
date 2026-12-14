"""Bounded, offline, in-process Full pressure. No HTTP or CDP connections."""

from concurrent.futures import ThreadPoolExecutor

import cv2
from audit_bank import Bank
from audit_replay import (
    PROCESS,
    SPEC,
    LiveWorker,
    clock,
    frame,
    inventory,
    original,
    rec,
    run,
    save,
    signature,
)
from majsoul.debug_web import Dashboard


def main():
    cv2.setNumThreads(1)
    paths = inventory()
    dashboard = Dashboard(max_history=1)
    fast = LiveWorker(SPEC)
    rows = []
    reports = []
    try:
        bank = Bank(fast)
        # Only Fast uses the matrix. Other threads retain their own template buffers.
        import threading

        owner = threading.get_ident()

        def screen(img, templates):
            return (bank if threading.get_ident() == owner else original)(img, templates)

        rec.screen = screen
        with ThreadPoolExecutor(max_workers=1) as pool:
            full = pool.submit(LiveWorker, SPEC).result()
            try:
                for i in range(6):
                    for name in ["01-0129", "02-0041"]:
                        data = frame(paths[name])
                        reference = None
                        for concurrent, debug in [
                            (False, False),
                            (False, True),
                            (True, False),
                            (True, True),
                        ]:
                            data.frame_id = f"full-{len(rows)}"
                            other = (
                                pool.submit(full.scan, frame(paths[name]), False)
                                if concurrent
                                else None
                            )
                            if hasattr(fast, "fast"):
                                fast.fast.cache.clear()
                            s, row = run(fast, data, str(len(rows)))
                            if reference is None:
                                reference = signature(s)
                            start = clock()
                            if debug:
                                assert dashboard.publish(
                                    dict(scan_seq=len(rows), state=s), data.data
                                )
                            publish = (clock() - start) * 1000
                            row.update(
                                sample=name,
                                i=i,
                                full=concurrent,
                                debug=debug,
                                publish=publish,
                                equal=reference == signature(s),
                                rss_after=PROCESS.memory_info().rss,
                            )
                            if other:
                                row["slow"] = other.result()[2]
                            rows.append(row)
            finally:
                reports.append(pool.submit(full.close).result())
    finally:
        rec.screen = original
        reports.append(fast.close())
        dashboard.close()
        save("contention.json", dict(rows=rows, close=reports))


if __name__ == "__main__":
    main()
