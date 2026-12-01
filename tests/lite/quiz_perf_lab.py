"""P0 paired measuring modes; frozen product pipeline, bounded hot-loop records."""

import asyncio
import dataclasses
import importlib.metadata
import json
import os
import statistics
import sys
import time
from collections import deque
from pathlib import Path
from urllib.parse import quote

import psutil
from PIL import Image

from bca.core.browser import BrowserCaptureProvider, BrowserInputProvider, BrowserSession
from bca.lite.bridge import CDPBridge
from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_assets import quiz_html, quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from examples.browser_end_to_end import evaluate
from tests.lite.quiz_edge_validation import equivalent
from tests.lite.test_real_addendum import finish, metrics
from tests.lite.test_vision_native import model_spec, result_record


def stats(values):
    values = sorted(values)
    return dict(
        mean=statistics.mean(values),
        p50=statistics.median(values),
        p95=values[int((len(values) - 1) * 0.95)],
    )


def environment():
    frequency = psutil.cpu_freq()
    return dict(
        pid=os.getpid(),
        python=sys.version,
        maa=importlib.metadata.version("maafw"),
        wall_time=time.time(),
        cpu_times=psutil.cpu_times()._asdict(),
        cpu_stats=psutil.cpu_stats()._asdict(),
        cpu_frequency_os_report=frequency._asdict() if frequency else None,
        available_memory=psutil.virtual_memory().available,
        cpu_affinity=psutil.Process().cpu_affinity(),
        temperature="unavailable",
        settings={k: v for k, v in os.environ.items() if k.startswith("BCA_")},
    )


async def run(output, bundle, modes, *, confirm_methods=None):
    output.mkdir(parents=True, exist_ok=False)
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    capture, inputs = BrowserCaptureProvider(session), BrowserInputProvider(session)
    facade = target = None
    report = dict(environment_start=environment(), modes=[], confirm_methods=confirm_methods)
    await session.connect()
    report["browser"] = await session.connection.send("Browser.getVersion")
    original = {t.target_id for t in await session.list_targets()}
    try:
        url = "data:text/html;charset=utf-8," + quote(quiz_html(bundle)) + "#seed=55391"
        target = (
            await session.connection.send("Target.createTarget", {"url": url, "newWindow": True})
        )["targetId"]
        await session.bind(target)
        if os.environ.get("BCA_PERF_VIEWPORT") != "native":
            await session.send(
                "Emulation.setDeviceMetricsOverride",
                {
                    "width": 960,
                    "height": 640,
                    "deviceScaleFactor": float(os.environ.get("BCA_PERF_DPR", "1")),
                    "mobile": False,
                },
            )
        await session.send("Page.bringToFront")
        await capture.start()
        await inputs.start()
        plugin = QuizPlugin(ResourceSpec(bundle, model_spec()))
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
            raw_size=not bool(os.environ.get("BCA_PERF_NONRAW")),
        )
        await facade.start()
        timings = []
        native_capture, native_reco = facade._native.capture, facade._native.recognize

        def timed_capture():
            start = time.monotonic()
            try:
                return native_capture()
            finally:
                timings.append(("capture", time.monotonic() - start))

        def timed_reco(request, image):
            start = time.monotonic()
            try:
                return native_reco(request, image)
            finally:
                timings.append((request.key, time.monotonic() - start))

        facade._native.capture, facade._native.recognize = timed_capture, timed_reco

        async def oracle():
            value = await evaluate(
                session,
                """({round:document.querySelector('#round').textContent,
                question:Number(document.querySelector('#question img').alt),
                options:[...document.querySelectorAll('.value img')].map(i=>Number(i.alt)),
                score:document.querySelector('#score').textContent,selected:null})""",
            )
            return value

        for phase, mode in enumerate(modes):
            method = confirm_methods[phase] if confirm_methods else None

            def plan(size, method=method):
                return tuple(
                    dataclasses.replace(r, method=method)
                    if method is not None and r.key == "confirm"
                    else r
                    for r in plugin.plan(size)
                )

            directory = output / f"{phase}-{mode}"
            directory.mkdir()
            await session.send("Page.reload")
            async with asyncio.timeout(10):
                while not await evaluate(session, "!!document.querySelector('#question img')"):
                    await asyncio.sleep(0.02)
            measured = await metrics(session)
            rows = deque(maxlen=4096)
            count = valid_count = 0
            started = time.monotonic()
            while time.monotonic() - started < 60:
                entry = time.monotonic()
                timings.clear()
                oracle_time = png_time = json_time = 0.0
                if mode == "detail":
                    before = await oracle()
                    oracle_time += time.monotonic() - entry
                reco_start = time.monotonic()
                batch = await facade.recognize(plan)
                parse = time.monotonic()
                state = plugin.observe(batch)
                parsed = time.monotonic()
                valid = state.status == "MATCHED" and batch.source_current and not batch.expired
                if mode == "detail":
                    t = time.monotonic()
                    after = await oracle()
                    oracle_time += time.monotonic() - t
                    assert (
                        state.status != "MATCHED"
                        or equivalent(state, before)
                        or equivalent(state, after)
                    )
                    t = time.monotonic()
                    (directory / f"source-{count}.png").write_bytes(
                        batch.capture.source_ref.frame.data
                    )
                    Image.fromarray(batch.capture.image[:, :, ::-1]).save(
                        directory / f"maa-{count}.png"
                    )
                    png_time = time.monotonic() - t
                    t = time.monotonic()
                    detail = dict(
                        before=before,
                        after=after,
                        state=dataclasses.asdict(state),
                        requests=[
                            dataclasses.asdict(r)
                            for r in plan((batch.capture.width, batch.capture.height))
                        ],
                        **result_record(batch),
                    )
                    with (directory / "rows.jsonl").open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps(detail) + "\n")
                    json_time = time.monotonic() - t
                count += 1
                valid_count += valid
                rows.append(
                    dict(
                        frame_id=batch.capture.source_ref.frame.frame_id,
                        entry=entry,
                        reco_start=reco_start,
                        reco_end=parse,
                        end=time.monotonic(),
                        status=str(state.status),
                        signature=state.signature,
                        revision=state.interaction_revision,
                        source_current=batch.source_current,
                        expired=batch.expired,
                        valid=valid,
                        capture=timings[0][1],
                        native=sum(v for _, v in timings[1:]),
                        native_jobs=dict(timings[1:]) if confirm_methods else None,
                        native_groups={
                            group: sum(
                                v
                                for k, v in timings[1:]
                                if (
                                    "multi_ocr"
                                    if k in ("round", "time", "score")
                                    else "digit_templates"
                                    if "_tpl_" in k
                                    else "single_ocr"
                                    if k == "question" or k.startswith("digit_")
                                    else "state_templates"
                                )
                                == group
                            )
                            for group in (
                                "multi_ocr",
                                "single_ocr",
                                "digit_templates",
                                "state_templates",
                            )
                        },
                        parse=parsed - parse,
                        oracle=oracle_time,
                        png=png_time,
                        serialization_write=json_time,
                    )
                )
            ended = time.monotonic()
            rows = list(rows)
            for index, row in enumerate(rows):
                row["entry_to_entry"] = (
                    rows[index + 1]["entry"] if index + 1 < len(rows) else ended
                ) - row["entry"]
            # Diagnostic round outside measured window; no unbounded image retention/writer.
            before = await oracle()
            batch = await facade.recognize(plan)
            state = plugin.observe(batch)
            after = await oracle()
            correct = state.status == "MATCHED" and (
                equivalent(state, before) or equivalent(state, after)
            )
            (directory / "diagnostic-source.png").write_bytes(batch.capture.source_ref.frame.data)
            Image.fromarray(batch.capture.image[:, :, ::-1]).save(directory / "diagnostic-maa.png")
            (directory / "diagnostic.json").write_text(
                json.dumps(
                    dict(
                        before=before,
                        after=after,
                        state=dataclasses.asdict(state),
                        correct=correct,
                        **result_record(batch),
                    ),
                    indent=2,
                ),
                encoding="utf-8",
            )
            item = dict(
                mode=mode,
                count=count,
                valid=valid_count,
                elapsed=ended - started,
                valid_hz=valid_count / (ended - started),
                metrics=measured,
                final_oracle_correct=correct,
                dropped_records=count - len(rows),
                rows=rows,
                timings={
                    k: stats([r[k] for r in rows])
                    for k in (
                        "entry_to_entry",
                        "capture",
                        "native",
                        "parse",
                        "oracle",
                        "png",
                        "serialization_write",
                    )
                },
            )
            report["modes"].append(item)
            (directory / "summary.json").write_text(json.dumps(item, indent=2), encoding="utf-8")
    finally:
        if facade:
            report["close"] = dataclasses.asdict(await facade.aclose())
            if not report["close"]["released"]:
                (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                os._exit(3)
        try:
            await finish(session, capture, inputs, target, original, report)
        finally:
            report["environment_end"] = environment()
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    assert all(
        m["valid_hz"] >= 1 and m["final_oracle_correct"] and not m["dropped_records"]
        for m in report["modes"]
    ), "complete visual frequency/oracle gate failed"


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), bundle, sys.argv[2:] or ["lean", "detail", "lean"]))
