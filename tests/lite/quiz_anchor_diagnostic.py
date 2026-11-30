"""P3 asset-only resampling experiment on recorded Maa pixels; no matcher code."""

import asyncio
import dataclasses
import hashlib
import json
import os
import sys
from pathlib import Path

import pytest
from PIL import Image

from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_assets import quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from bca.lite.vision_types import TemplateRequest
from tests.lite.test_vision_native import model_spec, result_record
from tests.lite.vision_fixture import bridge_for


async def run(output, source, bundle):
    output.mkdir(parents=True, exist_ok=False)
    with Image.open(source) as src:
        pixels = src.convert("RGB")
    plan = QuizPlugin(ResourceSpec(bundle, model_spec())).plan(pixels.size)
    confirm = next(r for r in plan if r.key == "confirm")
    size = round(32 * min(pixels.width / 960, pixels.height / 640))
    names = []
    assets = {}
    with Image.open(bundle / "image/neutral.png") as original:
        for method in (
            Image.Resampling.BILINEAR,
            Image.Resampling.BICUBIC,
            Image.Resampling.LANCZOS,
        ):
            image = original.resize((size, size), method)
            for dx in (-0.5, 0, 0.5):
                for dy in (-0.5, 0, 0.5):
                    name = f"phase-{method}-{dx}-{dy}.png"
                    shifted = image.transform(
                        (size, size),
                        Image.Transform.AFFINE,
                        (1, 0, dx, 0, 1, dy),
                        Image.Resampling.BICUBIC,
                        fillcolor="white",
                    )
                    shifted.save(bundle / "image" / name)
                    shifted.save(output / name)
                    names.append(name)
                    assets[name] = hashlib.sha256((output / name).read_bytes()).hexdigest()
    requests = (confirm,) + tuple(
        TemplateRequest(name, name, confirm.roi, threshold=0.9) for name in names
    )
    with pytest.MonkeyPatch.context() as patch:
        bridge, _, _, _ = bridge_for(patch, pixels, max_frame_age=2)
        facade = MaaVisionFacade(bridge, ResourceSpec(bundle, model_spec()))
        report = dict(source=str(source), assets=assets)
        try:
            await facade.start()
            batch = await facade.recognize(requests)
            report = dict(
                source=str(source),
                sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                asset_source="original neutral.png; resize and subpixel phase render only",
                assets=assets,
                requests=[dataclasses.asdict(r) for r in requests],
                **result_record(batch),
            )
        finally:
            close = dataclasses.asdict(await facade.aclose())
            report["close"] = close
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            if not close["released"]:
                os._exit(3)
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), Path(sys.argv[2]), bundle))
