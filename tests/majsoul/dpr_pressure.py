"""Match worker ownership under worst-case simultaneous Full, and measure a local crop."""

import base64
from concurrent.futures import ThreadPoolExecutor

import audit_replay as ar
import cv2
from audit_replay import SPEC, LiveWorker, clock, signature
from dpr_bench import scan
from dpr_probe import geometry, inputs
from majsoul.debug_web import Dashboard

from bca.core.browser.capture import CapturedRGB, _decode_crop


def main():
    cv2.setNumThreads(1)
    samples = []
    g = geometry(2298, 1227, 1.5)
    for i, f, _, _ in inputs():
        if 29 <= i <= 35:
            enc = base64.b64encode(f.data)
            raw, f.width, f.height, _, rgb = _decode_crop(enc, g, None, True)
            assert f.data == raw
            t = clock()
            cropped = _decode_crop(enc, g, (100, 100, 1300, 650))
            samples.append((CapturedRGB(f, rgb), (clock() - t) * 1000, len(cropped[0])))
    rows = []
    close = []
    refs = []
    debug = Dashboard(max_history=1)
    w = LiveWorker(SPEC)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            full = pool.submit(LiveWorker, SPEC).result()
            try:
                for busy in (False, True):
                    for i, (sample, crop, size) in enumerate(samples):
                        other = pool.submit(full.scan, sample, False) if busy else None
                        state, row = scan(w, sample, ("offline", "test", 1, busy))
                        if not busy:
                            refs.append(signature(state))
                        assert refs[i] == signature(state)
                        t = clock()
                        assert debug.publish(
                            dict(scan_seq=len(rows), state=state), sample.frame.data
                        )
                        row.update(
                            publish=(clock() - t) * 1000,
                            busy=busy,
                            seq=29 + i,
                            crop=crop,
                            size=size,
                        )
                        if other:
                            full_state, _, timing, _ = other.result()
                            assert full_state["source"]["id"] == sample.frame.frame_id
                            row["full"] = timing
                        rows.append(row)
            finally:
                close.append(pool.submit(full.close).result())
    finally:
        close.append(w.close())
        debug.close()
        ar.save("pressure.json", dict(rows=rows, close=close))
    assert all(r["released"] for r in close) and len({r["worker_thread"] for r in close}) == 2


if __name__ == "__main__":
    main()
