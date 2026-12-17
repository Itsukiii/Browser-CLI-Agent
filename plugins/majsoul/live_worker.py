"""Single-thread-owned persistent offline recognizer adapted to actual Frames."""

import time
from dataclasses import asdict
from datetime import UTC, datetime
from io import BytesIO

import numpy as np
from PIL import Image

from bca.core.browser.capture import CapturedRGB

from .cli import render_outputs
from .native import ImageVision
from .recognition import Recognizer


def _pixels(source):
    if isinstance(source, CapturedRGB):
        f = source.frame
        return f, np.frombuffer(source.rgb, np.uint8).reshape(f.height, f.width, 3)
    with Image.open(BytesIO(source.data)) as image:
        return source, np.array(image.convert("RGB"))


class LiveWorker:
    def __init__(self, resources, *, tile_backend="maa", refine_sides=False):
        from maa.define import LoggingLevelEnum
        from maa.tasker import Tasker

        Tasker.set_stdout_level(LoggingLevelEnum.Off)
        self.vision = ImageVision(resources)
        self.vision.__enter__()
        try:
            self.recognizer = Recognizer(
                resources.bundle, self.vision, tile_backend=tile_backend, refine_sides=refine_sides
            )
        except BaseException:
            self.vision.close()
            raise

    def fast_scan(self, frame, binding):
        from .fast import FastRecognizer

        if not hasattr(self, "fast"):
            self.fast = FastRecognizer(self.recognizer)
        begin = time.perf_counter()
        frame, rgb = _pixels(frame)
        decoded = time.perf_counter()
        state, elapsed = self.fast.recognize(rgb, frame, binding)
        return (
            state,
            None,
            dict(decode_ms=(decoded - begin) * 1000, recognition_ms=elapsed),
            datetime.now(UTC).isoformat(),
        )

    def scan(self, frame, overlay=True):
        start = time.perf_counter()
        frame, rgb = _pixels(frame)
        decoded = time.perf_counter()
        before = self.vision.match_seconds, self.vision.ocr_seconds
        state = self.recognizer.recognize(rgb, frame.frame_id, frame.captured_at.isoformat())
        recognized = time.perf_counter()
        state["source"].update(
            kind="browser_frame",
            input_authority=False,
            page_id=frame.page_id,
            session_id=frame.session_id,
        )
        state["source"]["business_revision"] = None
        state["timing_seconds"]["maa_template"] -= before[0]
        state["timing_seconds"]["maa_ocr"] -= before[1]
        output = BytesIO()
        if overlay:
            annotated, _ = render_outputs(rgb, state)
            annotated.save(output, format="PNG")
        timing = dict(
            decode_ms=(decoded - start) * 1000,
            recognition_ms=(recognized - decoded) * 1000,
            locate_ms=state["timing_seconds"]["locate"] * 1000,
            maa_template_ms=state["timing_seconds"]["maa_template"] * 1000,
            maa_ocr_ms=state["timing_seconds"]["maa_ocr"] * 1000,
            serialize_or_overlay_ms=(time.perf_counter() - recognized) * 1000,
        )
        return state, output.getvalue(), timing, datetime.now(UTC).isoformat()

    def close(self):
        self.vision.close()
        return asdict(self.vision.close_report)
