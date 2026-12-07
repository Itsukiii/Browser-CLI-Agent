"""Explicitly gated owned-page experiment; no public Coordinator/CLI API changes."""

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
from bca.core.browser.geometry import measure_geometry
from bca.lite.bridge import CDPBridge
from bca.lite.observation import ObservationCoordinator
from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_action import QuizActionVision
from bca.lite.quiz_assets import quiz_html, quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from bca.lite.vision_types import RecognitionStatus, VisionError
from examples.browser_end_to_end import evaluate
from tests.lite.quiz_controlled_guard import check_controlled_capture, controlled_gate
from tests.lite.quiz_controlled_probe import CANDIDATES, set_window
from tests.lite.quiz_owned_click_guard import check_capture, evidence_gate
from tests.lite.quiz_perf_lab import environment
from tests.lite.quiz_zoom80_geometry import restore_baseline_window, settle_zoom80
from tests.lite.test_real_addendum import TITLE, desktop_key, finish
from tests.lite.test_vision_native import model_spec, result_record


def gate(root):
    return evidence_gate(root, os.environ.get("BCA_QUIZ_OWNED_CLICK_EXPERIMENT"))


async def run(
    output, root, bundle, *, zoom80_baseline=False, geometry_only=False, controlled=False
):
    if geometry_only and not zoom80_baseline:
        raise VisionError("geometry-only requires zoom80 baseline setup")
    evidence = gate(root)  # Before connecting or creating any input-capable object.
    profile = controlled_gate() if controlled else None
    output.mkdir(parents=True, exist_ok=False)
    report = dict(gate=evidence, environment=environment(), flows=[], confirmations=[])
    report["controlled_profile"] = profile
    report["mode"] = "geometry-only" if geometry_only else "click"
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    capture, inputs = BrowserCaptureProvider(session), BrowserInputProvider(session)
    await session.connect()
    original = {t.target_id for t in await session.list_targets()}
    target = coordinator = None
    images = []
    seen_frames = set()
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
            (2, True, ("correct", "wrong")),
            (2, False, ("correct", "wrong")),
            (80, False, ("correct", "wrong")),
        ]
        if zoom80_baseline or controlled:
            configurations = [(80, False, ("correct", "wrong"))]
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
            native_post = facade._native.controller.post_click

            def trace_post(*args, native_post=native_post):
                job = native_post(*args)
                record = dict(job_id=job.job_id, point=list(args))
                report.setdefault("native_jobs", []).append(record)
                original_wait = job.wait

                def trace_wait():
                    result = original_wait()
                    record.update(status=str(job.status), succeeded=job.succeeded)
                    return result

                job.wait = trace_wait
                return job

            facade._native.controller.post_click = trace_post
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
                document_url = (
                    "data:text/html;charset=utf-8," + quote(quiz_html(bundle)) + f"#seed={seed}"
                )
                await session.send("Page.navigate", dict(url=document_url))
                async with asyncio.timeout(10):
                    while not await evaluate(session, "!!document.querySelector('#question img')"):
                        await asyncio.sleep(0.02)
                if zoom:
                    flow["window_before_shortcuts"] = await session.connection.send(
                        "Browser.getWindowForTarget", {"targetId": target}
                    )
                    await evaluate(session, f"document.title={json.dumps(TITLE)}")
                    await session.send("Page.bringToFront")
                    await asyncio.sleep(0.6)
                    if controlled:
                        flow["focus"] = desktop_key(None)
                    flow["zoom"] = {}
                    await settle_zoom80(session, target, document_url, flow["zoom"])
                controlled_window = None
                if zoom and controlled:
                    flow["window_setup"] = {}
                    controlled_window = await set_window(
                        session,
                        target,
                        flow["zoom"]["initial"]["window"]["windowId"],
                        CANDIDATES["b"],
                        flow["window_setup"],
                    )
                    if controlled_window["window"]["bounds"] != profile["bounds"]:
                        raise VisionError("controlled window bounds not admitted")
                elif zoom and zoom80_baseline:
                    flow["window_setup"] = {}
                    await restore_baseline_window(
                        session,
                        target,
                        flow["window_setup"],
                        expected_window=flow["zoom"]["initial"]["window"]["windowId"],
                    )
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
                            config=(dpr, raw),
                            target=target,
                            binding=bridge.binding,
                            document_url=document_url,
                            controlled_window=controlled_window,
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
                                    actual_geometry=dataclasses.asdict(
                                        batch.capture.source_ref.geometry
                                    ),
                                    actual_viewport=dataclasses.asdict(
                                        batch.capture.source_ref.frame.viewport
                                    ),
                                    raw_size=[
                                        batch.capture.source_ref.frame.width,
                                        batch.capture.source_ref.frame.height,
                                    ],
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
                            if controlled:
                                actual_window = await session.connection.send(
                                    "Browser.getWindowForTarget", {"targetId": target}
                                )
                                if actual_window != controlled_window["window"]:
                                    raise VisionError("controlled window drift")
                                live = check_controlled_capture(
                                    batch, config, target, binding, document_url, profile
                                )
                            else:
                                live = check_capture(batch, config, target, binding, document_url)
                            frame_id = batch.capture.source_ref.frame.frame_id
                            if frame_id in seen_frames:
                                raise VisionError("reused observation frame")
                            seen_frames.add(frame_id)
                            flow["observations"][-1]["live_admission"] = live
                            print(
                                json.dumps(
                                    dict(
                                        event="observe",
                                        step=step,
                                        frame=frame_id,
                                        seconds=time.monotonic() - entry,
                                    )
                                ),
                                flush=True,
                            )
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
                            config=(dpr, raw),
                            target=target,
                            binding=bridge.binding,
                            document_url=document_url,
                            controlled_window=controlled_window,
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
                            if facade._raw_size is not config[1] or not facade.connected:
                                raise VisionError("controller mode/binding drift")
                            if (session.page_id, session.session_id, session.generation) != binding:
                                raise VisionError("session target drift")
                            current_geometry = await measure_geometry(session)
                            if current_geometry != batch.capture.source_ref.geometry:
                                raise VisionError("geometry changed before input")
                            if controlled:
                                actual_window = await session.connection.send(
                                    "Browser.getWindowForTarget", {"targetId": target}
                                )
                                if actual_window != controlled_window["window"]:
                                    raise VisionError("controlled window drift before input")
                                admission = check_controlled_capture(
                                    batch, config, target, binding, document_url, profile
                                )
                            else:
                                admission = check_capture(
                                    batch, config, target, binding, document_url
                                )
                            age = admission["age"]
                            input_start = time.monotonic()
                            outcome = await facade.click(
                                batch, target_ref.request_key, target_ref.candidate_index
                            )
                            flow["clicks"].append(
                                dict(
                                    seconds=time.monotonic() - input_start,
                                    live_admission=admission,
                                    target=key,
                                    frame=issued.source.frame.frame_id,
                                    age_before_input=age,
                                    outcome=outcome,
                                    at=time.monotonic(),
                                )
                            )
                            print(
                                json.dumps(
                                    dict(
                                        event="click",
                                        target=key,
                                        outcome=outcome,
                                        frame=issued.source.frame.frame_id,
                                    )
                                ),
                                flush=True,
                            )
                            if outcome != "confirmed":
                                coordinator._retired = True
                                coordinator._wake.set()
                                raise VisionError("stop experiment: input " + outcome)

                        _, previous, initial = await observe("settlement")
                        if geometry_only:
                            flow["geometry_verified"] = True
                            return report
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
                if zoom and not zoom80_baseline and not controlled:
                    desktop_key(0x30)
            close = await coordinator.aclose()
            report.setdefault("closes", []).append(dataclasses.asdict(close))
            assert close.released
            coordinator = None
    except BaseException as exc:
        report["failure"] = dict(type=type(exc).__name__, message=str(exc))
        raise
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
            for flow_index, recorded_flow in enumerate(report["flows"], 1):
                for index, observation in enumerate(recorded_flow["observations"], 1):
                    (output / f"{flow_index:02}-{index:02}.json").write_text(
                        json.dumps(observation, indent=2), encoding="utf-8"
                    )
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        asyncio.run(
            run(
                Path(sys.argv[1]),
                Path(sys.argv[2]),
                bundle,
                zoom80_baseline="--zoom80-baseline" in sys.argv[3:],
                geometry_only="--geometry-only" in sys.argv[3:],
                controlled="--controlled" in sys.argv[3:],
            )
        )
