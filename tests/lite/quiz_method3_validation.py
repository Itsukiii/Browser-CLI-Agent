"""Frozen confirm method3: calibration or independent complete-business Edge checks."""

import asyncio
import dataclasses
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote

from PIL import Image

from bca.core.browser import BrowserCaptureProvider, BrowserInputProvider, BrowserSession
from bca.lite.bridge import CDPBridge
from bca.lite.quiz_assets import quiz_html, quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from examples.browser_end_to_end import evaluate
from tests.lite import quiz_source_replay
from tests.lite.quiz_edge_validation import equivalent
from tests.lite.quiz_method3 import Method3Quiz
from tests.lite.test_real_addendum import TITLE, desktop_key, finish, metrics
from tests.lite.test_vision_native import model_spec, result_record

SEEDS = (735193, 846217, 951481)
FAULTS = {
    "normal": "",
    "hidden": "img.style.visibility='hidden'",
    "duplicate-near": "clone.style.right='48px'; button.appendChild(clone)",
    "duplicate-far": (
        "clone.style.right='160px'; clone.style.bottom='40px';button.appendChild(clone)"
    ),
    "duplicate-weak": (
        "clone.style.right='90px'; clone.style.opacity='.3';button.appendChild(clone)"
    ),
    "opacity-03": "img.style.opacity='.03'",
    "opacity-20": "img.style.opacity='.20'",
    "occluded": "img.style.clipPath='inset(0 40% 0 0)'",
    "blur": "img.style.filter='blur(1px)'",
    "selected": "quizTest.select(2,quizTest.snapshot().round)",
    "hover": "",  # Real pointer placement below; normal visible anchor expected.
}
POSITIVES = {"normal", "selected", "hover"}


async def run(output, bundle, mode):
    output.mkdir(parents=True, exist_ok=False)
    report = dict(seeds=SEEDS, frozen="confirm method3 threshold .9; original assets/ROI", rows=[])
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    capture, inputs = BrowserCaptureProvider(session), BrowserInputProvider(session)
    facade = target = None
    await session.connect()
    original = {t.target_id for t in await session.list_targets()}
    report["browser"] = await session.connection.send("Browser.getVersion")
    try:
        target = (
            await session.connection.send(
                "Target.createTarget", {"url": "about:blank", "newWindow": True}
            )
        )["targetId"]
        await session.bind(target)
        await capture.start()
        await inputs.start()
        configurations = [(960, 640, d, raw) for d in (1, 1.5, 2) for raw in (True, False)]
        configurations += [(924, 1041, 1.5, raw) for raw in (True, False)]
        if mode == "zoom":
            configurations = [(0, 0, percent, True) for percent in (80, 100, 125)]
        for width, height, dpr, raw in configurations:
            if width:
                await session.send(
                    "Emulation.setDeviceMetricsOverride",
                    dict(width=width, height=height, deviceScaleFactor=dpr, mobile=False),
                )
            plugin = Method3Quiz(ResourceSpec(bundle, model_spec()))
            facade = MaaVisionFacade(
                CDPBridge(
                    loop=asyncio.get_running_loop(),
                    session=session,
                    capture=capture,
                    input_provider=inputs,
                    require_authorization=True,
                    max_frame_age=2,
                ),
                plugin.resources,
                raw_size=raw,
            )
            try:
                await facade.start()
                for seed in SEEDS:
                    await session.send(
                        "Page.navigate",
                        {
                            "url": "data:text/html;charset=utf-8,"
                            + quote(quiz_html(bundle))
                            + f"#seed={seed}&test=1"
                        },
                    )
                    async with asyncio.timeout(10):
                        while not await evaluate(session, "typeof quizTest==='object'"):
                            await asyncio.sleep(0.02)
                    await evaluate(session, f"document.title={json.dumps(TITLE)}")
                    await session.send("Page.bringToFront")
                    if mode == "zoom":
                        await asyncio.sleep(0.6)  # Native window caption updates after DOM title.
                        desktop_key(0x30)
                        await asyncio.sleep(0.3)
                        baseline = await metrics(session)
                        for key in {80: [0xBD, 0xBD], 100: [], 125: [0xBB, 0xBB]}[dpr]:
                            desktop_key(key)
                        await asyncio.sleep(0.3)
                        measured = await metrics(session)
                        assert (
                            abs(measured["runtime"]["dpr"] / baseline["runtime"]["dpr"] - dpr / 100)
                            < 0.02
                        )
                    measured = await metrics(session)
                    for fault, script in FAULTS.items():
                        if fault not in {"normal", "hidden", "duplicate-far", "opacity-03"}:
                            if mode == "zoom" or (width, height, dpr, raw) != (960, 640, 1, True):
                                continue
                        await evaluate(
                            session,
                            """{document.querySelector('#extra-anchor')?.remove();
                            const img=document.querySelector('#confirm .anchor');
                            img.removeAttribute('style');quizTest.advance(10000)}""",
                        )
                        await evaluate(
                            session,
                            """{const button=document.querySelector('#confirm');
                            const img=button.querySelector('.anchor');const clone=img.cloneNode();
                            clone.id='extra-anchor';"""
                            + script
                            + "}",
                        )
                        await session.send(
                            "Input.dispatchMouseEvent",
                            dict(
                                type="mouseMoved",
                                x=700 if fault == "hover" else 1,
                                y=550 if fault == "hover" else 1,
                            ),
                        )
                        oracle = await evaluate(session, "quizTest.snapshot()")
                        button = await evaluate(
                            session,
                            """(()=>{const b=document.querySelector('#confirm');
                            const r=b.getBoundingClientRect();
                            return {x:r.x,y:r.y,w:r.width,h:r.height,
                            disabled:b.disabled}})()""",
                        )
                        start = time.monotonic()
                        batch = await facade.recognize(plugin.plan)
                        state = plugin.observe(batch)
                        matched = state.status == "MATCHED"
                        correct = equivalent(state, oracle) if matched else None
                        row = dict(
                            configuration=[width, height, dpr, raw],
                            seed=seed,
                            fault=fault,
                            positive=fault in POSITIVES,
                            oracle=oracle,
                            button=button,
                            metrics=measured,
                            seconds=time.monotonic() - start,
                            correct=correct,
                            state=dataclasses.asdict(state),
                            **result_record(batch),
                        )
                        index = len(report["rows"])
                        (output / f"source-{index}.png").write_bytes(
                            batch.capture.source_ref.frame.data
                        )
                        Image.fromarray(batch.capture.image[:, :, ::-1]).save(
                            output / f"maa-{index}.png"
                        )
                        report["rows"].append(row)
            finally:
                close = await facade.aclose()
                report.setdefault("closes", []).append(dataclasses.asdict(close))
                if not close.released:
                    (output / "report.json").write_text(json.dumps(report, indent=2))
                    os._exit(3)
                facade = None
        if mode == "zoom":
            desktop_key(0x30)
    finally:
        try:
            await finish(session, capture, inputs, target, original, report)
        finally:
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    positives = [r for r in report["rows"] if r["positive"]]
    negatives = [r for r in report["rows"] if not r["positive"]]
    assert all(not r["state"]["targets"] and r["state"]["status"] != "MATCHED" for r in negatives)
    assert (
        sum(r["correct"] is True and r["source_current"] and not r["expired"] for r in positives)
        / len(positives)
        >= 0.95
    )


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        if sys.argv[2] == "calibration":
            quiz_source_replay.QuizPlugin = Method3Quiz
            asyncio.run(quiz_source_replay.run(Path(sys.argv[1]), Path(sys.argv[3]), bundle))
        else:
            asyncio.run(run(Path(sys.argv[1]), bundle, sys.argv[2]))
