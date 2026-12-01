"""Bounded same-pixel OCR crop experiment, no production coordinate or API change."""

import asyncio
import dataclasses
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import pytest
from PIL import Image

from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_assets import quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from bca.lite.vision_types import OCRRequest
from tests.lite.quiz_perf_lab import environment
from tests.lite.test_vision_native import model_spec
from tests.lite.vision_fixture import bridge_for


async def run(output, source, bundle, order):
    output.mkdir(parents=True, exist_ok=False)
    report = dict(
        source=str(source),
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        environment=environment(),
        order=order,
        rows=[],
    )
    with pytest.MonkeyPatch.context() as patch:
        with Image.open(source) as image:
            bridge, _, _, _ = bridge_for(patch, image.convert("RGB"), max_frame_age=2)
        plugin = QuizPlugin(ResourceSpec(bundle, model_spec()))
        facade = MaaVisionFacade(bridge, plugin.resources)
        try:
            await facade.start()
            batch = await facade.recognize(lambda size: (plugin.plan(size)[0],))
            requests = [
                r
                for r in plugin.plan((batch.capture.width, batch.capture.height))
                if isinstance(r, OCRRequest)
            ]
            report["size"] = [batch.capture.width, batch.capture.height]
            for mode in order:
                for request in requests:

                    def recognize(mode=mode, request=request):
                        start = time.monotonic()
                        pixels = batch.capture.image
                        if mode == "crop":
                            x, y, w, h = request.roi
                            pixels = pixels[y : y + h, x : x + w]
                            forwarded = dataclasses.replace(request, roi=None)
                        else:
                            forwarded = request
                        result = facade._native.recognize(forwarded, pixels)
                        return dict(
                            mode=mode,
                            request=dataclasses.asdict(request),
                            seconds=time.monotonic() - start,
                            result=dataclasses.asdict(result),
                        )

                    report["rows"].append(await facade._submit(recognize))
        finally:
            report["close"] = dataclasses.asdict(await facade.aclose())
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            if not report["close"]["released"]:
                os._exit(3)


if __name__ == "__main__":
    order = sys.argv[3:]
    assert order in [["full", "crop", "crop", "full"], ["crop", "full", "full", "crop"]]
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), Path(sys.argv[2]), bundle, order))
