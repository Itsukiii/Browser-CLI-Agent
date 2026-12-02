"""Explicitly gated owned-page experiment; no public Coordinator/CLI API changes."""

import asyncio
import dataclasses
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote

from PIL import Image

from bca.core.browser import BrowserCaptureProvider, BrowserInputProvider, BrowserSession
from bca.lite.bridge import CDPBridge
from bca.lite.observation import ObservationCoordinator
from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_action import QuizActionVision
from bca.lite.quiz_assets import quiz_html, quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from bca.lite.vision_types import RecognitionStatus, VisionError
from examples.browser_end_to_end import evaluate
from tests.lite.quiz_perf_lab import environment
from tests.lite.test_real_addendum import TITLE, desktop_key, finish, metrics
from tests.lite.test_vision_native import model_spec, result_record


def gate(root):
    assert os.environ.get("BCA_QUIZ_OWNED_CLICK_EXPERIMENT") == "1"
    evidence = {}
    for name, count in (("matrix", 80), ("zoom80", 40)):
        path = root / name / "report.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert len(data["rows"]) == count, "incomplete " + name
        failed = [r["index"] for r in data["rows"] if not r["passed"]]
        assert not failed, f"visual gate failed: {name} rows {failed}"
        assert all(c["released"] for c in data["closes"])
        assert data["cleanup"] == dict(pending=0, reader=False, connected=False)
        evidence[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return evidence


async def run(output, root, bundle):
    evidence = gate(root)  # Before connecting or creating any input-capable object.
    output.mkdir(parents=True, exist_ok=False)
    report = dict(gate=evidence, environment=environment(), flows=[], confirmations=[])
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    capture, inputs = BrowserCaptureProvider(session), BrowserInputProvider(session)
    await session.connect()
    original = {t.target_id for t in await session.list_targets()}
    target = coordinator = None
    images = []
    try:
        target = (
            await session.connection.send(
                "Target.createTarget", dict(url="about:blank", newWindow=True)
            )
        )["targetId"]
        await session.bind(target)
        await capture.start()
        await inputs.start()
        configurations = [
            (2, True, ("A", "B")),
            (2, False, ("C", "D")),
            (80, False, ("correct", "wrong")),
        ]
        for dpr, raw, commands in configurations:
            zoom = dpr == 80
            if zoom:
                await session.send("Emulation.clearDeviceMetricsOverride")
            else:
                await session.send(
                    "Emulation.setDeviceMetricsOverride",
                    dict(width=960, height=640, deviceScaleFactor=dpr, mobile=False),
                )
            bridge = CDPBridge(
                loop=asyncio.get_running_loop(),
                session=session,
                capture=capture,
                input_provider=inputs,
                require_authorization=True,
                max_frame_age=2,
            )
            resources = ResourceSpec(bundle, model_spec())
            facade = MaaVisionFacade(bridge, resources, raw_size=raw)
            plugin = QuizPlugin(resources)
            action = QuizActionVision(plugin)
            coordinator = ObservationCoordinator(facade, plugin, interval=3600)
            reconcile = bridge.finish_native_click

            def record_confirmation(succeeded, reconcile=reconcile, bridge=bridge):
                report["confirmations"].append(
                    dict(
                        native_succeeded=succeeded,
                        cdp_outcome=bridge.input_outcome,
                        at=time.monotonic(),
                    )
                )
                return reconcile(succeeded)

            bridge.finish_native_click = record_confirmation
            await coordinator.start()
            for command in commands:
                flow = dict(
                    configuration=[dpr, raw],
                    command=command,
                    observations=[],
                    clicks=[],
                    replay_rejected=False,
                )
                report["flows"].append(flow)
                seed = 135791 + len(report["flows"]) * 117113
                await session.send("Page.navigate", dict(url="about:blank"))
                # Real performance.now(), no quizTest clock or test state mutation.
                await session.send(
                    "Page.navigate",
                    dict(
                        url="data:text/html;charset=utf-8,"
                        + quote(quiz_html(bundle))
                        + f"#seed={seed}"
                    ),
                )
                async with asyncio.timeout(10):
                    while not await evaluate(session, "!!document.querySelector('#question img')"):
                        await asyncio.sleep(0.02)
                if zoom:
                    await evaluate(session, f"document.title={json.dumps(TITLE)}")
                    await session.send("Page.bringToFront")
                    await asyncio.sleep(0.6)
                    desktop_key(0x30)
                    baseline = await metrics(session)
                    desktop_key(0xBD)
                    desktop_key(0xBD)
                    await asyncio.sleep(0.3)
                    actual = await metrics(session)
                    assert abs(actual["runtime"]["dpr"] / baseline["runtime"]["dpr"] - 0.8) < 0.01
                    flow["zoom"] = dict(baseline=baseline, actual=actual)
                start = time.monotonic()
                try:
                    # The existing Coordinator gate spans ALL steps, including both clicks.
                    async with coordinator._gate:
                        coordinator._owner()
                        coordinator._check()

                        async def observe(
                            step,
                            *,
                            coordinator=coordinator,
                            facade=facade,
                            action=action,
                            flow=flow,
                            **expectations,
                        ):
                            coordinator._check()
                            entry = time.monotonic()
                            batch = await facade.recognize(
                                lambda size: action.plan_step(step, size)
                            )
                            parsed = action.observe_step(step, batch, **expectations)
                            issued = coordinator._publish(parsed.state, batch)
                            flow["observations"].append(
                                dict(
                                    step=step,
                                    seconds=time.monotonic() - entry,
                                    parsed=dataclasses.asdict(parsed),
                                    batch=result_record(batch),
                                )
                            )
                            images.append(
                                (
                                    f"{len(report['flows']):02}-{len(flow['observations']):02}.png",
                                    batch.capture.image.copy(),
                                )
                            )
                            if (
                                parsed.state.status != RecognitionStatus.MATCHED
                                or parsed.snapshot is None
                            ):
                                raise VisionError("stop experiment: invalid fresh " + step)
                            return issued, batch, parsed.snapshot

                        async def click(
                            issued,
                            batch,
                            key,
                            *,
                            coordinator=coordinator,
                            facade=facade,
                            flow=flow,
                            start=start,
                        ):
                            coordinator._check()
                            if time.monotonic() - start >= 10:
                                raise VisionError("stop experiment: operation deadline")
                            if (
                                coordinator.latest is not issued
                                or issued.source is not batch.capture.source_ref
                            ):
                                raise VisionError("not the exact latest issued observation")
                            if (
                                issued.expired
                                or time.monotonic() > batch.capture.source_ref.observed_at + 2
                            ):
                                raise VisionError("stop experiment: expired click source")
                            targets = [t for t in issued.state.targets if t.key == key]
                            if len(targets) != 1:
                                raise VisionError("nonunique step target")
                            target_ref = targets[0]
                            age = time.monotonic() - batch.capture.source_ref.observed_at
                            outcome = await facade.click(
                                batch, target_ref.request_key, target_ref.candidate_index
                            )
                            flow["clicks"].append(
                                dict(
                                    target=key,
                                    frame=issued.source.frame.frame_id,
                                    age_before_input=age,
                                    outcome=outcome,
                                    at=time.monotonic(),
                                )
                            )
                            if outcome != "confirmed":
                                coordinator._retired = True
                                coordinator._wake.set()
                                raise VisionError("stop experiment: input " + outcome)

                        _, previous, initial = await observe("settlement")
                        issued, before, state = await observe(
                            "pre_select", expected_round=initial.round_mark
                        )
                        try:
                            await facade.click(previous, previous.results[0].request_key, 0)
                        except VisionError:
                            flow["old_frame_rejected"] = True
                        else:
                            raise AssertionError("old frame accepted")
                        index = (
                            state.options.index(state.question)
                            if command == "correct"
                            else (
                                next(i for i, n in enumerate(state.options) if n != state.question)
                                if command == "wrong"
                                else "ABCD".index(command)
                            )
                        )
                        letter = "ABCD"[index]
                        mark = state.round_mark
                        await click(issued, before, "option_" + letter)
                        try:
                            await facade.click(before, issued.state.targets[index].request_key, 0)
                        except VisionError:
                            flow["replay_rejected"] = True
                        else:
                            raise AssertionError("consumed source accepted")
                        await observe("post_select", expected_round=mark, expected_selected=letter)
                        issued, confirm, baseline = await observe(
                            "pre_confirm", expected_round=mark, expected_selected=letter
                        )
                        await click(issued, confirm, "confirm")
                        _, _, after = await observe("settlement")
                        delta = after.score - baseline.score
                        settlement = "pending"
                        if (
                            after.round_mark != mark
                            and after.question != state.question
                            and delta in (-1, 1)
                        ):
                            settlement = "correct" if delta == 1 else "incorrect"
                        flow.update(
                            selected=letter,
                            round_before=mark,
                            round_after=after.round_mark,
                            score_before=baseline.score,
                            score_after=after.score,
                            delta=delta,
                            settlement=settlement,
                            seconds=time.monotonic() - start,
                        )
                        assert settlement == (
                            "correct" if state.options[index] == state.question else "incorrect"
                        )
                        assert flow["seconds"] < 10
                    # Independent test oracle, never used by the action plan or authorization.
                    flow["dom_after"] = await evaluate(
                        session,
                        "({round:document.querySelector('#round').textContent,score:document.querySelector('#score').textContent})",
                    )
                    assert flow["dom_after"] == dict(
                        round=flow["round_after"], score=str(flow["score_after"])
                    )
                except asyncio.CancelledError:
                    await coordinator._cancel_cleanup()
                    raise
                except Exception as exc:
                    flow["error"] = repr(exc)
                    raise  # No retry and no further click flow after any failure.
                if zoom:
                    desktop_key(0x30)
            close = await coordinator.aclose()
            report.setdefault("closes", []).append(dataclasses.asdict(close))
            assert close.released
            coordinator = None
    finally:
        if coordinator:
            close = await coordinator.aclose()
            report.setdefault("closes", []).append(dataclasses.asdict(close))
            if not close.released:
                print(json.dumps(report), flush=True)
                os._exit(3)
        try:
            await finish(session, capture, inputs, target, original, report)
        finally:
            for name, pixels in images:
                Image.fromarray(pixels[:, :, ::-1]).save(output / name)
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), Path(sys.argv[2]), bundle))
