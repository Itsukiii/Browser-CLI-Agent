"""Full native Quiz interpretation of saved Edge PNGs; not fresh Edge evidence."""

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
from tests.lite.test_vision_native import model_spec, result_record
from tests.lite.vision_fixture import bridge_for


async def run(output, source, bundle):
    output.mkdir(parents=True, exist_ok=False)
    report = dict(source=str(source), rows=[])
    paths = sorted(source.glob("maa-*.png"), key=lambda p: int(p.stem.split("-")[1]))
    with pytest.MonkeyPatch.context() as patch:
        with Image.open(paths[0]) as image:
            bridge, capture, _, _ = bridge_for(patch, image.convert("RGB"), max_frame_age=2)
        plugin = QuizPlugin(ResourceSpec(bundle, model_spec()))
        facade = MaaVisionFacade(bridge, plugin.resources)
        try:
            await facade.start()
            for path in paths:
                with Image.open(path) as image:
                    capture.image = image.convert("RGB")
                start = time.monotonic()
                batch = await facade.recognize(plugin.plan)
                state = plugin.observe(batch)
                report["rows"].append(
                    dict(
                        source=str(path),
                        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        seconds=time.monotonic() - start,
                        state=dataclasses.asdict(state),
                        **result_record(batch),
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
