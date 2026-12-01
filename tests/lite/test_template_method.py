"""Compatibility and real native method propagation through the public request."""

import asyncio
import json
import os
from dataclasses import replace
from pathlib import Path

import pytest

from bca.lite.quiz import QuizPlugin
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from bca.lite.vision_types import TemplateRequest
from tests.lite.quiz_method3 import Method3Quiz
from tests.lite.test_vision_native import result_record
from tests.lite.vision_fixture import bridge_for, bundle_at, scene


def test_experiment_changes_only_confirm(tmp_path):
    spec = ResourceSpec(tmp_path)
    baseline = QuizPlugin(spec).plan((1920, 1280))
    experiment = Method3Quiz(spec).plan((1920, 1280))
    assert len(baseline) == len(experiment) == 67
    for old, new in zip(baseline, experiment, strict=True):
        assert new == (replace(old, method=3) if old.key == "confirm" else old)
        if isinstance(old, TemplateRequest):
            assert old.method == 5


@pytest.mark.parametrize("value", [0, 1, 2, 4, 6, True, False, 3.0, "3", None])
def test_invalid_method(value):
    with pytest.raises(ValueError, match="integer 3 or 5"):
        TemplateRequest("key", "marker.png", method=value)


def test_native_method_forwarding(tmp_path, monkeypatch):
    async def run():
        bridge, _, _, _ = bridge_for(monkeypatch, scene(points=((60, 50),)))
        facade = MaaVisionFacade(bridge, ResourceSpec(bundle_at(tmp_path / "bundle")))
        seen = []
        try:
            await facade.start()
            original = facade._native.tasker.post_recognition

            def post(algorithm, param, image):
                seen.append(param.method)
                return original(algorithm, param, image)

            monkeypatch.setattr(facade._native.tasker, "post_recognition", post)
            batch = await facade.recognize(
                (
                    TemplateRequest("old", "marker.png"),
                    TemplateRequest("new", "marker.png", method=3),
                )
            )
            assert seen == [5, 3]
            output = Path(os.environ.get("BCA_METHOD_EVIDENCE", str(tmp_path)))
            output.mkdir(parents=True, exist_ok=True)
            (output / "native-forwarding.json").write_text(
                json.dumps(dict(methods=seen, **result_record(batch)), indent=2), encoding="utf-8"
            )
            assert all(r.status == "MATCHED" and r.job_status == "succeeded" for r in batch.results)
            assert all(r.candidates[0].box == (60, 50, 36, 28) for r in batch.results)
        finally:
            assert (await facade.aclose()).released

    asyncio.run(run())
