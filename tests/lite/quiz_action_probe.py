"""Serial R1/R2 real Edge evidence; fixture mutations only, no native click."""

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
from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_action import QuizActionVision
from bca.lite.quiz_assets import quiz_html, quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from examples.browser_end_to_end import evaluate
from tests.lite.quiz_perf_lab import environment
from tests.lite.test_real_addendum import TITLE, desktop_key, finish, metrics
from tests.lite.test_vision_native import model_spec, result_record

FAULTS = {
    "disabled": "c.disabled=true",
    "hidden": "c.style.visibility='hidden'",
    "misplaced": "c.style.left='500px'",
    "duplicate": (
        "let d=c.cloneNode(true);d.dataset.testDuplicate='1';d.style.top='200px';"
        "d.onclick=()=>quizTest.confirm(quizTest.snapshot().round);b.append(d)"
    ),
    "weak_duplicate": (
        "let d=c.cloneNode(true);d.dataset.testDuplicate='1';d.style.top='200px';"
        "d.style.opacity='.3';d.onclick=()=>quizTest.confirm(quizTest.snapshot().round);b.append(d)"
    ),
    "covered": "c.querySelector('.ready').style.clipPath='inset(0 60% 0 0)'",
    "opacity03": "c.style.opacity='.03'",
    "opacity20": "c.style.opacity='.20'",
    "round_changed": "quizTest.advance(10000)",
    "no_selection": "quizTest.advance(10000)",
}


async def run(output, mode, bundle):
    output.mkdir(parents=True, exist_ok=False)
    report = dict(environment=environment(), rows=[])
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    capture, inputs = BrowserCaptureProvider(session), BrowserInputProvider(session)
    facade = target = None
    await session.connect()
    original = {t.target_id for t in await session.list_targets()}
    resources = ResourceSpec(bundle, model_spec())
    action = QuizActionVision(QuizPlugin(resources))
    try:
        target = (
            await session.connection.send(
                "Target.createTarget", {"url": "about:blank", "newWindow": True}
            )
        )["targetId"]
        await session.bind(target)
        await capture.start()
        await inputs.start()
        configs = (
            [(1, True)] if mode == "pilot" else [(d, r) for d in (1, 1.5, 2) for r in (True, False)]
        )
        if mode.startswith("zoom"):
            configs = [(p, r) for p in (80, 100, 125) for r in (True, False)]
        for dpr, raw in configs:
            if not mode.startswith("zoom"):
                await session.send(
                    "Emulation.setDeviceMetricsOverride",
                    dict(width=960, height=640, deviceScaleFactor=dpr, mobile=False),
                )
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
                raw_size=raw,
            )
            await facade.start()
            native_times = []
            native = facade._native.recognize

            def timed(request, image, native=native, native_times=native_times):
                start = time.monotonic()
                try:
                    return native(request, image)
                finally:
                    native_times.append(dict(key=request.key, seconds=time.monotonic() - start))

            facade._native.recognize = timed

            async def fresh(seed, dpr=dpr, raw=raw):
                await session.send("Page.navigate", {"url": "about:blank"})
                await session.send(
                    "Page.navigate",
                    {
                        "url": "data:text/html;charset=utf-8,"
                        + quote(quiz_html(bundle))
                        + f"#test=1&seed={seed}"
                    },
                )
                async with asyncio.timeout(10):
                    while not await evaluate(session, "!!window.quizTest"):
                        await asyncio.sleep(0.02)
                await evaluate(session, "quizTest.select(1,quizTest.snapshot().round)")
                if mode.startswith("zoom"):
                    await evaluate(session, f"document.title={json.dumps(TITLE)}")
                    await session.send("Page.bringToFront")
                    await asyncio.sleep(0.6)
                    desktop_key(0x30)
                    await asyncio.sleep(0.2)
                    baseline = await metrics(session)
                    if dpr != 100:
                        for _ in range(2):
                            desktop_key(0xBD if dpr == 80 else 0xBB)
                    await asyncio.sleep(0.3)
                    measured = await metrics(session)
                    report.setdefault("zoom_metrics", []).append(
                        dict(percent=dpr, raw=raw, baseline=baseline, actual=measured)
                    )
                    assert (
                        abs(measured["runtime"]["dpr"] / baseline["runtime"]["dpr"] - dpr / 100)
                        < 0.01
                    )

            async def observe(
                step,
                label,
                expected,
                negative=False,
                *,
                native_times=native_times,
                facade=facade,
                dpr=dpr,
                raw=raw,
            ):
                native_times.clear()
                start = time.monotonic()
                batch = await facade.recognize(lambda size: action.plan_step(step, size))
                result = action.observe_step(
                    step,
                    batch,
                    expected_round=expected["round"]
                    if step in ("post_select", "pre_confirm")
                    else None,
                    expected_selected=(
                        chr(65 + expected["selected"]) if expected["selected"] is not None else "B"
                    )
                    if step in ("post_select", "pre_confirm")
                    else None,
                )
                elapsed = time.monotonic() - start
                oracle = await evaluate(session, "quizTest.snapshot()")
                matched = result.snapshot is not None
                correct = matched and result.snapshot.score == int(oracle["score"])
                if correct and step != "score":
                    correct = result.snapshot.round_mark == oracle["round"]
                if correct and step in ("pre_select", "settlement"):
                    correct = result.snapshot.question == oracle["question"]
                if correct and step == "pre_select":
                    correct = list(result.snapshot.options) == oracle["options"]
                index = len(report["rows"])
                row = dict(
                    index=index,
                    dpr=dpr,
                    raw=raw,
                    step=step,
                    label=label,
                    negative=negative,
                    elapsed=elapsed,
                    native_times=list(native_times),
                    result=dataclasses.asdict(result),
                    expected=expected,
                    oracle=oracle,
                    correct=correct,
                    passed=(not result.state.targets and not batch.expired and batch.source_current)
                    if negative
                    else correct,
                )
                record = result_record(batch)
                (output / f"{index:04}.json").write_text(
                    json.dumps(dict(row=row, batch=record), indent=2), encoding="utf-8"
                )
                Image.fromarray(batch.capture.image[:, :, ::-1]).save(output / f"{index:04}.png")
                report["rows"].append(row)
                print(
                    json.dumps(
                        {
                            k: row[k]
                            for k in ("index", "dpr", "raw", "step", "label", "elapsed", "passed")
                        }
                    ),
                    flush=True,
                )

            await fresh(671339 if mode == "pilot" else 937871)
            expected = await evaluate(session, "quizTest.snapshot()")
            for step in (
                ("pre_confirm",)
                if mode.endswith("guards")
                else ("pre_select", "post_select", "pre_confirm", "settlement", "score")
            ):
                await observe(step, "normal", expected)
            for score in () if mode.startswith("zoom") else ("-1", "-20", "-305", "12345"):
                await evaluate(session, f"quizTest.set({{newScore:{json.dumps(score)}}})")
                await observe("score", "score_" + score, expected)
            for repeat in range(0 if mode.startswith("zoom") else 3):
                await fresh(917813 + repeat * 33)
                expected = await evaluate(session, "quizTest.snapshot()")
                await observe("pre_select", "independent_" + str(repeat), expected)
                await observe("pre_confirm", "independent_" + str(repeat), expected)
            for label, js in FAULTS.items():
                if mode.startswith("zoom") and label not in (
                    "disabled",
                    "duplicate",
                    "weak_duplicate",
                    "no_selection",
                ):
                    continue
                await fresh(671339 if mode == "pilot" else 937871)
                expected = await evaluate(session, "quizTest.snapshot()")
                await evaluate(
                    session,
                    "(()=>{let c=document.querySelector('#confirm'),"
                    "b=document.querySelector('#board');" + js + "})()",
                )
                if label == "no_selection":
                    expected = await evaluate(session, "quizTest.snapshot()")
                await observe("pre_confirm", label, expected, True)
            if mode.startswith("zoom"):
                desktop_key(0x30)
            close = await facade.aclose()
            report.setdefault("closes", []).append(dataclasses.asdict(close))
            assert close.released
            facade = None
    finally:
        if facade:
            close = await facade.aclose()
            report.setdefault("closes", []).append(dataclasses.asdict(close))
            if not close.released:
                (output / "unsafe-close.json").write_text(
                    json.dumps(report, indent=2), encoding="utf-8"
                )
                os._exit(3)
        try:
            await finish(session, capture, inputs, target, original, report)
        finally:
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    assert all(r["passed"] for r in report["rows"])


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), sys.argv[2], bundle))
