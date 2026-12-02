"""Isolated wheel import/resources and one real native fresh score read, not action acceptance."""

import asyncio
import dataclasses
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

import bca.lite.quiz_action as action_module
from bca.core.browser import BrowserCaptureProvider, BrowserInputProvider, BrowserSession
from bca.lite.bridge import CDPBridge
from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_assets import quiz_html, quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import OCRModelSpec, ResourceSpec, template_path
from bca.lite.vision_types import TemplateRequest


async def run(bundle, report):
    model = OCRModelSpec(Path(sys.argv[1]), Path(sys.argv[2]))
    report["verified_model"] = str(model.verify())
    resources = ResourceSpec(bundle, model)
    action = action_module.QuizActionVision(QuizPlugin(resources))
    report["templates"] = [
        str(template_path(bundle, r.template))
        for r in action.plan_step("pre_confirm", (960, 640))
        if isinstance(r, TemplateRequest)
    ]
    session = BrowserSession(sys.argv[3])
    capture, inputs = BrowserCaptureProvider(session), BrowserInputProvider(session)
    facade = target = None
    await session.connect()
    original = {t.target_id for t in await session.list_targets()}
    try:
        target = (await session.connection.send("Target.createTarget", dict(url="about:blank")))[
            "targetId"
        ]
        await session.bind(target)
        await session.send(
            "Emulation.setDeviceMetricsOverride",
            dict(width=960, height=640, deviceScaleFactor=1, mobile=False),
        )
        await session.send(
            "Page.navigate",
            dict(
                url="data:text/html;charset=utf-8,"
                + quote(quiz_html(bundle))
                + "#test=1&seed=291701"
            ),
        )

        async def evaluate(script):
            value = await session.send(
                "Runtime.evaluate", dict(expression=script, returnByValue=True)
            )
            return value["result"].get("value")

        async with asyncio.timeout(10):
            while not await evaluate("!!window.quizTest"):
                await asyncio.sleep(0.05)
        await evaluate("quizTest.set({newScore:'-305'})")
        await capture.start()
        await inputs.start()
        facade = MaaVisionFacade(
            CDPBridge(
                loop=asyncio.get_running_loop(),
                session=session,
                capture=capture,
                input_provider=inputs,
                require_authorization=True,
                max_frame_age=2,
            ),
            resources,
        )
        await facade.start()
        batch = await facade.recognize(lambda size: action.plan_step("score", size))
        result = action.observe_step("score", batch)
        report["score"] = dataclasses.asdict(result)
        report["native"] = [dataclasses.asdict(r) for r in batch.results]
        assert result.snapshot and result.snapshot.score == -305 and not result.state.targets
    finally:
        if facade:
            report["close"] = dataclasses.asdict(await facade.aclose())
            if not report["close"]["released"]:
                print(json.dumps(report), flush=True)
                os._exit(3)
        await inputs.close()
        await capture.close()
        if target:
            await session.connection.send("Target.closeTarget", dict(targetId=target))
        assert original.issubset({t.target_id for t in await session.list_targets()})
        await session.close()
        report["cleanup"] = dict(
            pending=session.connection.pending_count, reader=session.connection.reader_running
        )


if __name__ == "__main__":
    report = dict(module=action_module.__file__, cwd=str(Path.cwd()))
    assert "site-packages" in action_module.__file__
    try:
        with quiz_vision_bundle() as bundle:
            asyncio.run(run(bundle, report))
        report["temporary_resources_removed"] = not bundle.exists()
    finally:
        print(json.dumps(report, indent=2))
