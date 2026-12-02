"""R0 serial real Edge accuracy and lean performance; no action authorization."""

import asyncio
import dataclasses
import json
import os
import sys
import time
from collections import deque
from pathlib import Path
from urllib.parse import quote

from PIL import Image

from bca.core.browser import BrowserCaptureProvider, BrowserInputProvider, BrowserSession
from bca.lite.bridge import CDPBridge
from bca.lite.quiz_assets import quiz_html, quiz_vision_bundle
from bca.lite.quiz_monitor import QuizHybridMonitor, QuizMonitor
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from examples.browser_end_to_end import evaluate
from tests.lite.quiz_perf_lab import environment, stats
from tests.lite.test_real_addendum import TITLE, desktop_key, finish, metrics
from tests.lite.test_vision_native import model_spec, result_record

HYBRID = os.environ.get("BCA_MONITOR_HYBRID") == "1"
SEEDS = (173527, 462607, 809191) if HYBRID else (102193, 287131, 964373)
FAULTS = {
    "blur7": "q.style.filter='blur(7px)'",
    "opacity03": "q.style.opacity='.03'",
    "occluded60": "q.style.clipPath='inset(0 60% 0 0)'",
    "hidden": "q.style.visibility='hidden'",
    "text1": "q.parentNode.textContent='1'",
    "text7": "q.parentNode.textContent='7'",
    "text6": "q.parentNode.textContent='6'",
    "text8": "q.parentNode.textContent='8'",
}
if HYBRID:
    for letter in "ABCD":
        FAULTS[f"opacity03_{letter}"] = (
            f"document.querySelector('#option_{letter} .value img').style.opacity='.03'"
        )


def correct(result, oracle):
    snapshot = result.snapshot
    return snapshot is not None and (snapshot.question, list(snapshot.options)) == (
        oracle["question"],
        oracle["options"],
    )


def diagnostic_matches(snapshot, before, after):
    if snapshot is None:
        return False
    values = snapshot["question"], list(snapshot["options"])
    return any(values == (o["question"], list(o["options"])) for o in (before, after))


async def run(output, mode, bundle):
    output.mkdir(parents=True, exist_ok=False)
    report = dict(mode=mode, seeds=SEEDS, hybrid=HYBRID, environment=environment(), groups=[])
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    capture, inputs = BrowserCaptureProvider(session), BrowserInputProvider(session)
    facade = target = None
    await session.connect()
    report["browser"] = await session.connection.send("Browser.getVersion")
    original = {t.target_id for t in await session.list_targets()}
    monitor = QuizHybridMonitor() if HYBRID else QuizMonitor()
    performance = mode.endswith("perf")
    zoom = mode.startswith("zoom")
    configurations = [(dpr, raw) for dpr in (1, 1.5, 2) for raw in (True, False)]
    if performance and not zoom:
        configurations = [
            (float(os.environ["BCA_MONITOR_DPR"]), os.environ.get("BCA_MONITOR_RAW", "1") == "1")
        ]
    if zoom:
        configurations = [(p, raw) for p in (80, 100, 125) for raw in (True, False)]
        if os.environ.get("BCA_MONITOR_ZOOM_ONLY"):
            configurations = [
                (
                    int(os.environ["BCA_MONITOR_ZOOM_ONLY"]),
                    os.environ.get("BCA_MONITOR_RAW", "1") == "1",
                )
            ]
    try:
        target = (
            await session.connection.send(
                "Target.createTarget", {"url": "about:blank", "newWindow": True}
            )
        )["targetId"]
        await session.bind(target)
        await capture.start()
        await inputs.start()

        async def navigate(seed, glyph, test):
            # Repeated same data URL may keep a mutated document; force a new document.
            await session.send("Page.navigate", {"url": "about:blank"})
            url = "data:text/html;charset=utf-8," + quote(quiz_html(bundle))
            url += f"#seed={seed}&glyph={glyph}" + ("&test=1" if test else "")
            await session.send("Page.navigate", {"url": url})
            async with asyncio.timeout(10):
                while not await evaluate(session, "!!document.querySelector('#question img')"):
                    await asyncio.sleep(0.02)
            await evaluate(session, f"document.title={json.dumps(TITLE)}")
            await session.send("Page.bringToFront")

        async def oracle():
            return await evaluate(
                session,
                """({
                question:Number(document.querySelector('#question img')?.alt),
                options:[...document.querySelectorAll('.value img')].map(i=>Number(i.alt))})""",
            )

        for dpr, raw in configurations:
            if not zoom:
                await session.send(
                    "Emulation.setDeviceMetricsOverride",
                    dict(width=960, height=640, deviceScaleFactor=dpr, mobile=False),
                )
            group = dict(configuration=[dpr, raw], rows=[])
            report["groups"].append(group)
            facade = MaaVisionFacade(
                CDPBridge(
                    loop=asyncio.get_running_loop(),
                    session=session,
                    capture=capture,
                    input_provider=inputs,
                    require_authorization=True,
                    max_frame_age=2,
                ),
                ResourceSpec(bundle, model_spec() if HYBRID else None),
                raw_size=raw,
            )
            native_times = []
            try:
                await facade.start()
                group["ocr_loaded"] = facade._native.ocr_loaded
                assert facade._native.ocr_loaded == HYBRID
                native_recognize = facade._native.recognize

                def timed(
                    request, image, native_recognize=native_recognize, native_times=native_times
                ):
                    start = time.monotonic()
                    try:
                        return native_recognize(request, image)
                    finally:
                        native_times.append(time.monotonic() - start)

                facade._native.recognize = timed

                async def observe(
                    label,
                    expected,
                    *,
                    negative=False,
                    native_times=native_times,
                    facade=facade,
                    group=group,
                    dpr=dpr,
                    raw=raw,
                ):
                    native_times.clear()
                    start = time.monotonic()
                    batch = await facade.recognize(monitor.plan_monitor)
                    result = monitor.observe_monitor(batch)
                    elapsed = time.monotonic() - start
                    index = len(group["rows"])
                    stem = f"{dpr}-{raw}-{index}"
                    (output / f"source-{stem}.png").write_bytes(batch.capture.source_ref.frame.data)
                    Image.fromarray(batch.capture.image[:, :, ::-1]).save(
                        output / f"maa-{stem}.png"
                    )
                    row = dict(
                        label=label,
                        negative=negative,
                        expected=expected,
                        correct=correct(result, expected),
                        seconds=elapsed,
                        native=sum(native_times),
                        result=dataclasses.asdict(result),
                        **result_record(batch),
                    )
                    group["rows"].append(row)
                    group["requests"] = [
                        dataclasses.asdict(r)
                        for r in monitor.plan_monitor((batch.capture.width, batch.capture.height))
                    ]
                    # Durable append outside any performance window.
                    with (output / "rows.jsonl").open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps(dict(configuration=[dpr, raw], **row)) + "\n")

                seeds = (SEEDS[0],) if performance or zoom else SEEDS
                for seed in seeds:
                    glyph = "bold" if seed == SEEDS[1] else "normal"
                    await navigate(seed, glyph, not performance)
                    if zoom:
                        await asyncio.sleep(0.6)
                        desktop_key(0x30)
                        await asyncio.sleep(0.3)
                        baseline = await metrics(session)
                        for key in {80: [0xBD, 0xBD], 100: [], 125: [0xBB, 0xBB]}[dpr]:
                            desktop_key(key)
                        await asyncio.sleep(0.4)
                        measured = await metrics(session)
                        assert (
                            abs(measured["runtime"]["dpr"] / baseline["runtime"]["dpr"] - dpr / 100)
                            < 0.02
                        )
                    group["metrics"] = await metrics(session)
                    if performance:
                        rows = deque(maxlen=4096)
                        start = time.monotonic()
                        count = 0
                        while time.monotonic() - start < 60:
                            entry = time.monotonic()
                            native_times.clear()
                            batch = await facade.recognize(monitor.plan_monitor)
                            result = monitor.observe_monitor(batch)
                            rows.append(
                                dict(
                                    entry=entry,
                                    end=time.monotonic(),
                                    frame_id=result.frame_id,
                                    status=result.status,
                                    snapshot=dataclasses.asdict(result.snapshot)
                                    if result.snapshot
                                    else None,
                                    current=batch.source_current,
                                    expired=batch.expired,
                                    native=sum(native_times),
                                    jobs=len(native_times),
                                    valid=result.status == "MATCHED",
                                )
                            )
                            count += 1
                        ended = time.monotonic()
                        rows = list(rows)
                        for i, row in enumerate(rows):
                            row["entry_to_entry"] = (
                                rows[i + 1]["entry"] if i + 1 < len(rows) else ended
                            ) - row["entry"]
                        group.update(
                            elapsed=ended - start,
                            count=count,
                            dropped=count - len(rows),
                            valid=sum(r["valid"] for r in rows),
                            compact=rows,
                            valid_hz=sum(r["valid"] for r in rows) / (ended - start),
                            interval=stats([r["entry_to_entry"] for r in rows]),
                            native_stats=stats([r["native"] for r in rows]),
                        )
                        # Extra diagnostic frame outside the continuous 60s window.
                        before = await oracle()
                        await observe("diagnostic", before)
                        after = await oracle()
                        group["diagnostic_after"] = after
                        r = group["rows"][-1]
                        s = r["result"]["snapshot"]
                        group["diagnostic_correct"] = diagnostic_matches(s, before, after)
                    else:
                        seen = set()
                        for _ in range(10):
                            for _attempt in range(200):
                                expected = await evaluate(session, "quizTest.advance(10000)")
                                if expected["question"] not in seen:
                                    seen.add(expected["question"])
                                    break
                            else:
                                raise AssertionError("digit coverage incomplete")
                            await observe(f"{seed}-{glyph}-{expected['question']}", expected)
                        group.setdefault("coverage", []).append(
                            dict(seed=seed, glyph=glyph, digits=sorted(seen))
                        )
                if not performance and not zoom:
                    for label, script in FAULTS.items():
                        await navigate(SEEDS[2], "normal", True)
                        if label.startswith("text"):
                            for _ in range(200):
                                expected = await evaluate(session, "quizTest.advance(10000)")
                                if expected["question"] == int(label[-1]):
                                    break
                        else:
                            expected = await evaluate(session, "quizTest.snapshot()")
                        await evaluate(
                            session,
                            "{const q=document.querySelector('#question img');" + script + "}",
                        )
                        await observe(label, expected, negative=True)
            finally:
                close = await facade.aclose()
                group["close"] = dataclasses.asdict(close)
                if not close.released:
                    try:
                        (output / "report.json").write_text(
                            json.dumps(report, indent=2), encoding="utf-8"
                        )
                    finally:
                        os._exit(3)  # Keep resource context alive even if evidence I/O fails.
                facade = None
        if zoom:
            desktop_key(0x30)
    finally:
        try:
            await finish(session, capture, inputs, target, original, report)
        finally:
            report["environment_end"] = environment()
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if performance:
        assert all(
            g["valid_hz"] >= 1 and not g["dropped"] and g["diagnostic_correct"]
            for g in report["groups"]
        )
    else:
        for group in report["groups"]:
            positive = [r for r in group["rows"] if not r["negative"]]
            assert sum(r["correct"] for r in positive) / len(positive) >= 0.95
            assert all(r["result"]["status"] != "MATCHED" or r["correct"] for r in positive)
            assert all(r["result"]["snapshot"] is None for r in group["rows"] if r["negative"])


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), sys.argv[2], bundle))
