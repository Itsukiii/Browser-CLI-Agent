"""Synchronous image worker using the audited Maa lifetime and result adapter."""

import time

import cv2
import numpy as np
from maa.pipeline import JTemplateMatch

from bca.lite._native_vision import NativeVision, normalize
from bca.lite.vision_types import OCRRequest, TemplateRequest, VisionError


class ImageVision:
    def __init__(self, spec):
        self.native = NativeVision(None, spec, True)
        self.match_seconds = 0.0
        self.ocr_seconds = 0.0
        self.jobs = 0
        self.close_report = None

    def __enter__(self):
        try:
            self.native.start()
        except BaseException:
            self.close()
            raise
        return self

    def close(self):
        self.close_report = self.native.close()
        if not self.close_report.released:
            raise VisionError(f"native resources retained: {self.close_report}")

    def __exit__(self, *args):
        self.close()

    def match(self, image, template, key, *, green_mask=False):
        start = time.perf_counter()
        self.native._check_thread()
        resource, tasker = self.native.resource, self.native.tasker
        if not resource.override_image(
            "offline.png", np.ascontiguousarray(cv2.cvtColor(template, cv2.COLOR_RGB2BGR))
        ):
            raise VisionError("native image override failed")
        job = tasker.post_recognition(
            "TemplateMatch",
            JTemplateMatch(
                template=["offline.png"], threshold=[0.0], method=5, green_mask=green_mask
            ),
            np.ascontiguousarray(cv2.cvtColor(image, cv2.COLOR_RGB2BGR)),
        ).wait()
        result = normalize(
            job, TemplateRequest(key, "offline.png", threshold=0.0), image.shape[1], image.shape[0]
        )
        self.jobs += 1
        self.match_seconds += time.perf_counter() - start
        return result

    def ocr(self, image, key, only_rec=False):
        start = time.perf_counter()
        # Supplied images are RGB throughout the plugin; Maa expects BGR.
        result = self.native.recognize(
            OCRRequest(key, threshold=0.3, unique=False, only_rec=only_rec),
            np.ascontiguousarray(cv2.cvtColor(image, cv2.COLOR_RGB2BGR)),
        )
        self.jobs += 1
        self.ocr_seconds += time.perf_counter() - start
        return result
