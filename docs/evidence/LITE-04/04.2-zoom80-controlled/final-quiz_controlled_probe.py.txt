"""Bounded, strictly read-only controlled-window feasibility screen."""

import asyncio
import dataclasses
import hashlib
import json
import math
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
from bca.lite.vision_types import VisionError
from examples.browser_end_to_end import evaluate
from tests.lite.quiz_owned_click_guard import evidence_gate
from tests.lite.quiz_perf_lab import environment
from tests.lite.quiz_streamlining_probe import FAULTS
from tests.lite.quiz_zoom80_geometry import settle_zoom80
from tests.lite.test_real_addendum import TITLE, desktop_key, finish, metrics
from tests.lite.test_vision_native import model_spec, result_record

CANDIDATES = {"a": (1240, 1152), "b": (1060, 1152)}
STEPS = ("settlement", "pre_select", "post_select", "pre_confirm")


class ReadOnlyInput(BrowserInputProvider):
    async def execute(self, action):
        raise VisionError("read-only experiment: CDP input forbidden")


def forbid_click(*args, **kwargs):
    raise VisionError("read-only experiment: native click forbidden")


async def set_window(session, target, window_id, size, trace):
    if session.page_id != target or size not in CANDIDATES.values():
        raise VisionError("invalid controlled window request")
    trace["before"] = await session.connection.send(
        "Browser.getWindowForTarget", {"targetId": target}
    )
    if trace["before"]["windowId"] != window_id:
        raise VisionError("window drift before resize")
    trace["requests"] = []
    for bounds in ({"windowState": "normal"}, dict(left=10, top=10, width=size[0], height=size[1])):
        request = dict(windowId=window_id, bounds=bounds)
        trace["requests"].append(request)
        await session.connection.send("Browser.setWindowBounds", request)
    trace["samples"] = []
    previous = None
    async with asyncio.timeout(3):
        for _ in range(20):
            row = dict(
                window=await session.connection.send(
                    "Browser.getWindowForTarget", {"targetId": target}
                ),
                metrics=await metrics(session),
                at=time.monotonic(),
            )
            trace["samples"].append(row)
            if session.page_id != target or row["window"]["windowId"] != window_id:
                raise VisionError("controlled window identity drift")
            bounds = row["window"]["bounds"]
            signature = (bounds, row["metrics"])
            if (
                bounds.get("windowState") == "normal"
                and (bounds["width"], bounds["height"]) == size
                and signature == previous
            ):
                trace["settled"] = row
                return row
            previous = signature
            await asyncio.sleep(0.1)
    raise VisionError("controlled window did not settle")


def step_expectations(step, expected):
    if step in ("post_select", "pre_confirm"):
        return dict(
            expected_round=expected["round"],
            expected_selected="ABCD"[expected["selected"]]
            if expected["selected"] is not None
            else "B",
        )
    return {}


def correct_result(step, parsed, oracle):
    s = parsed.snapshot
    if s is None or parsed.state.status != "MATCHED" or s.round_mark != oracle["round"]:
        return False
    if step in ("settlement", "pre_confirm") and s.score != int(oracle["score"]):
        return False
    if step in ("settlement", "pre_select") and s.question != oracle["question"]:
        return False
    if step == "pre_select" and list(s.options) != oracle["options"]:
        return False
    if step in ("post_select", "pre_confirm") and s.selected != "ABCD"[oracle["selected"]]:
        return False
    return (
        len(parsed.state.targets)
        == {"settlement": 0, "pre_select": 4, "post_select": 0, "pre_confirm": 1}[step]
    )


async def run(output, candidate, bundle, *, matrix=False):
    evidence = evidence_gate(
        Path("docs/evidence/LITE-04/04.2-action-streamlining"),
        os.environ.get("BCA_QUIZ_OWNED_CLICK_EXPERIMENT"),
    )
    if candidate not in CANDIDATES:
        raise VisionError("unknown candidate")
    if matrix:
        baseline = (
            Path("docs/evidence/LITE-04/04.2-zoom80-controlled/candidate-b-corrected/report.json")
            .read_bytes()
            .replace(b"\r\n", b"\n")
        )
        if (
            candidate != "b"
            or hashlib.sha256(baseline).hexdigest()
            != "3298d0c48f826d410db7820790bb2fb31d2343c6ea327e257f872ba266a16032"
            or json.loads(baseline)["eligible"] is not True
        ):
            raise VisionError("screening evidence not admitted")
    output.mkdir(parents=True, exist_ok=False)
    report = dict(
        phase="matrix" if matrix else "screen",
        candidate=candidate,
        requested_size=CANDIDATES[candidate],
        gate=evidence,
        environment=environment(),
        rows=[],
        native_clicks=0,
        cdp_click_confirmations=0,
    )
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    capture, inputs = BrowserCaptureProvider(session), ReadOnlyInput(session)
    target = facade = None
    images = []
    await session.connect()
    original = {t.target_id for t in await session.list_targets()}
    try:
        target = (
            await session.connection.send(
                "Target.createTarget", dict(url="about:blank", newWindow=True)
            )
        )["targetId"]
        await session.bind(target)
        await capture.start()
        await inputs.start()
        url = (
            "data:text/html;charset=utf-8,"
            + quote(quiz_html(bundle))
            + ("#test=1&seed=915283" if matrix else "#test=1&seed=783117")
        )
        await session.send("Page.navigate", dict(url=url))
        async with asyncio.timeout(10):
            while not await evaluate(session, "!!window.quizTest"):
                await asyncio.sleep(0.02)
        await evaluate(session, f"document.title={json.dumps(TITLE)}")
        await session.send("Page.bringToFront")
        await asyncio.sleep(0.6)
        report["focus"] = desktop_key(None)
        report["zoom"] = {}
        await settle_zoom80(session, target, url, report["zoom"])
        report["window"] = {}
        window_id = report["zoom"]["initial"]["window"]["windowId"]
        settled = await set_window(
            session, target, window_id, CANDIDATES[candidate], report["window"]
        )
        layout = await evaluate(
            session,
            "(()=>{let r=document.querySelector('#board').getBoundingClientRect();"
            "return {x:r.x,y:r.y,width:r.width,height:r.height,innerWidth,innerHeight,"
            "visible:r.x>=0&&r.y>=0&&r.right<=innerWidth&&r.bottom<=innerHeight}})()",
        )
        report["layout"] = layout
        if not layout["visible"]:
            raise VisionError("Quiz not fully visible")
        resources = ResourceSpec(bundle, model_spec())
        bridge = CDPBridge(
            loop=asyncio.get_running_loop(),
            session=session,
            capture=capture,
            input_provider=inputs,
            require_authorization=True,
            max_frame_age=2,
        )
        bridge.click = forbid_click
        facade = MaaVisionFacade(bridge, resources, raw_size=False)
        await facade.start()
        facade._native.controller.post_click = forbid_click
        action = QuizActionVision(QuizPlugin(resources))
        times = []
        recognize = facade._native.recognize

        def timed(request, image):
            start = time.monotonic()
            try:
                return recognize(request, image)
            finally:
                times.append(dict(key=request.key, seconds=time.monotonic() - start))

        facade._native.recognize = timed
        frames = set()
        dimensions = None
        cases = [(step, "screen", 1, None) for step in STEPS for _ in range(3)]
        if matrix:
            cases = [
                (step, "normal_" + "ABCD"[selected], selected, None)
                for selected in range(4)
                for step in ("pre_select", "post_select", "pre_confirm")
            ]
            cases += [("pre_confirm", label, 1, js) for label, js in FAULTS.items()]
        for repeat, (step, label, selected, fault) in enumerate(cases):
            if matrix:
                await session.send("Page.navigate", dict(url="about:blank"))
                await session.send("Page.navigate", dict(url=url))
                async with asyncio.timeout(10):
                    while not await evaluate(session, "!!window.quizTest"):
                        await asyncio.sleep(0.02)
                await evaluate(session, f"document.title={json.dumps(TITLE)}")
            await evaluate(
                session,
                f"quizTest.advance(10000);quizTest.select({selected},quizTest.snapshot().round)",
            )
            expected = await evaluate(session, "quizTest.snapshot()")
            negative = fault is not None and label != "off_roi_duplicate"
            if fault:
                await evaluate(
                    session,
                    "(()=>{let c=document.querySelector('#confirm'),"
                    "b=document.querySelector('#board');" + fault + "})()",
                )
                if label == "no_selection":
                    expected = await evaluate(session, "quizTest.snapshot()")
            times.clear()
            start = time.monotonic()
            batch = await facade.recognize(lambda size, step=step: action.plan_step(step, size))
            native_end = time.monotonic()
            parsed = action.observe_step(step, batch, **step_expectations(step, expected))
            ref = batch.capture.source_ref
            age = native_end - ref.observed_at
            window = await session.connection.send(
                "Browser.getWindowForTarget", {"targetId": target}
            )
            oracle = await evaluate(session, "quizTest.snapshot()")
            shape = (
                batch.capture.width,
                batch.capture.height,
                ref.frame.width,
                ref.frame.height,
            )
            dimensions = dimensions or shape
            identity = (
                ref.frame.frame_id not in frames
                and batch.capture.binding == bridge.binding
                and ref.geometry.document[0] == url
                and session.page_id == target
                and window == settled["window"]
                and shape == dimensions
                and math.isclose(ref.geometry.zoom, 0.8, abs_tol=1e-6)
                and math.isclose(ref.geometry.dpr, 1.2, abs_tol=1e-6)
                and (ref.geometry.scroll_x, ref.geometry.scroll_y) == (0, 0)
            )
            frames.add(ref.frame.frame_id)
            correct = correct_result(step, parsed, oracle)
            if negative:
                correct = (
                    parsed.snapshot is None
                    and not parsed.state.targets
                    and parsed.state.status in ("NOT_FOUND", "AMBIGUOUS")
                    and parsed.state.diagnostic != "stale_action_frame"
                )
            row = dict(
                index=len(report["rows"]),
                step=step,
                label=label,
                negative=negative,
                repeat=repeat,
                age=age,
                elapsed=native_end - start,
                native_times=list(times),
                native_count=len(times),
                correct=correct,
                identity=identity,
                passed=bool(
                    correct
                    and identity
                    and batch.source_current
                    and not batch.expired
                    and 0 <= age <= 2
                ),
                result=dataclasses.asdict(parsed),
                batch=result_record(batch),
                raw_size=[ref.frame.width, ref.frame.height],
                geometry=dataclasses.asdict(ref.geometry),
                viewport=dataclasses.asdict(ref.frame.viewport),
                window=window,
                expected=expected,
                oracle=oracle,
            )
            report["rows"].append(row)
            images.append(batch.capture.image.copy())
            print(
                json.dumps(
                    {k: row[k] for k in ("index", "step", "age", "elapsed", "correct", "passed")}
                ),
                flush=True,
            )
        report["eligible"] = len(report["rows"]) == (20 if matrix else 12) and all(
            r["passed"] for r in report["rows"]
        )
    except BaseException as exc:
        report["failure"] = dict(type=type(exc).__name__, message=str(exc))
        report["eligible"] = False
        raise
    finally:
        if facade:
            close = await facade.aclose()
            report["close"] = dataclasses.asdict(close)
            if not close.released:
                (output / "unsafe-close.json").write_text(json.dumps(report, indent=2))
                os._exit(3)
        try:
            await finish(session, capture, inputs, target, original, report)
        finally:
            for row, pixels in zip(report["rows"], images, strict=True):
                (output / f"{row['index']:04}.json").write_text(
                    json.dumps(row, indent=2), encoding="utf-8"
                )
                Image.fromarray(pixels[:, :, ::-1]).save(output / f"{row['index']:04}.png")
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        result = asyncio.run(
            run(Path(sys.argv[1]), sys.argv[2], bundle, matrix="--matrix" in sys.argv[3:])
        )
        sys.exit(0 if result["eligible"] else 1)
