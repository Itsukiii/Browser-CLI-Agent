"""P3 native method comparison on saved Edge pixels; no custom similarity algorithm."""

import asyncio
import dataclasses
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import pytest
from maa.pipeline import JTemplateMatch
from PIL import Image

from bca.lite._native_vision import normalize
from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_assets import quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from bca.lite.vision_types import TemplateRequest
from tests.lite.vision_fixture import bridge_for


async def run(output, source, bundle):
    output.mkdir(parents=True, exist_ok=False)
    report = dict(source=str(source), rows=[])
    paths = sorted(source.glob("maa-*.png"), key=lambda p: int(p.stem.split("-")[1]))
    with pytest.MonkeyPatch.context() as patch:
        with Image.open(paths[0]) as image:
            bridge, capture, _, _ = bridge_for(patch, image.convert("RGB"), max_frame_age=2)
        spec = ResourceSpec(bundle)
        facade = MaaVisionFacade(bridge, spec)
        try:
            await facade.start()
            for path in paths:
                with Image.open(path) as image:
                    capture.image = image.convert("RGB")
                batch = await facade.recognize((TemplateRequest("capture_only", "neutral.png"),))
                request = next(
                    r
                    for r in QuizPlugin(spec).plan((batch.capture.width, batch.capture.height))
                    if r.key == "confirm"
                )

                def compare(batch=batch, request=request):
                    rows = []
                    for method in (5, 3):
                        started = time.monotonic()
                        param = JTemplateMatch(
                            template=[request.template],
                            roi=request.roi,
                            threshold=[request.threshold],
                            method=method,
                        )
                        job = facade._native.tasker.post_recognition(
                            "TemplateMatch", param, batch.capture.image
                        ).wait()
                        result = normalize(job, request, batch.capture.width, batch.capture.height)
                        rows.append(
                            dict(
                                method=method,
                                seconds=time.monotonic() - started,
                                parameters=dataclasses.asdict(param),
                                result=dataclasses.asdict(result),
                            )
                        )
                    return rows

                rows = await facade._submit(compare)
                report["rows"].append(
                    dict(
                        source=str(path),
                        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        size=[batch.capture.width, batch.capture.height],
                        frame_id=batch.capture.source_ref.frame.frame_id,
                        modes=rows,
                    )
                )
        finally:
            report["close"] = dataclasses.asdict(await facade.aclose())
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            if not report["close"]["released"]:
                os._exit(3)


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), Path(sys.argv[2]), bundle))
