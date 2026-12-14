"""Simulate a lost source with a memory-only read controller."""

from dataclasses import asdict

import numpy as np
from audit_maa import Replay
from audit_replay import SPEC, clock, save
from maa.define import LoggingLevelEnum
from maa.tasker import Tasker

from bca.lite._native_vision import NativeVision
from bca.lite.vision_types import VisionError


def main():
    Tasker.set_stdout_level(LoggingLevelEnum.Off)
    results = []
    for _ in range(6):
        b = Replay()
        b.last_error = "offline source unavailable"
        b.image = np.zeros((0, 0, 3), np.uint8)
        n = NativeVision(b, SPEC, True)
        sample = {}
        try:
            n.start()
            start = clock()
            try:
                n.capture()
            except VisionError:
                sample["rejected"] = True
            else:
                sample["rejected"] = False
            sample.update(ms=(clock() - start) * 1000, calls=b.calls)
        finally:
            start = clock()
            sample["close"] = asdict(n.close())
            sample["close_ms"] = (clock() - start) * 1000
            results.append(sample)
            save("capture_failure.json", results)


if __name__ == "__main__":
    main()
