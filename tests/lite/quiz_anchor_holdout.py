"""P3 fixed asset hypothesis on independent real Edge samples; no product change."""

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
from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_assets import quiz_html, quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from bca.lite.vision_types import TemplateRequest
from examples.browser_end_to_end import evaluate
from tests.lite.test_real_addendum import finish, metrics
from tests.lite.test_vision_native import result_record


def prepare(bundle):
    assets = {}
    with Image.open(bundle / "image/neutral.png") as source:
        for size in range(8, 129):
            image = source.resize((size, size), Image.Resampling.BILINEAR)
            image = image.transform(
                (size, size),
                Image.Transform.AFFINE,
                (1, 0, -0.5, 0, 1, -0.5),
                Image.Resampling.BICUBIC,
                fillcolor="white",
            )
            path = bundle / f"image/phase-neutral-{size}.png"
            image.save(path)
            assets[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return assets


async def run(output, bundle):
    output.mkdir(parents=True, exist_ok=False)
    report = dict(
        hypothesis="fixed bilinear asset; phase(-.5,-.5), bicubic shift; threshold .9 unchanged",
        assets=prepare(bundle),
        rows=[],
    )
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    capture, inputs = BrowserCaptureProvider(session), BrowserInputProvider(session)
    facade = target = None
    await session.connect()
    report["browser"] = await session.connection.send("Browser.getVersion")
    original = {t.target_id for t in await session.list_targets()}
    try:
        target = (
            await session.connection.send(
                "Target.createTarget",
                {
                    "url": "data:text/html;charset=utf-8,"
                    + quote(quiz_html(bundle))
                    + "#seed=492713&test=1",
                    "newWindow": True,
                },
            )
        )["targetId"]
        await session.bind(target)
        await session.send("Page.bringToFront")
        async with asyncio.timeout(10):
            while not await evaluate(session, "typeof quizTest==='object'"):
                await asyncio.sleep(0.02)
        await capture.start()
        await inputs.start()
        for width, height, dpr in [(960, 640, 1), (960, 640, 1.5), (960, 640, 2), (924, 1041, 1.5)]:
            await session.send(
                "Emulation.setDeviceMetricsOverride",
                dict(width=width, height=height, deviceScaleFactor=dpr, mobile=False),
            )
            measured = await metrics(session)
            for raw in (True, False):
                bridge = CDPBridge(
                    loop=asyncio.get_running_loop(),
                    session=session,
                    capture=capture,
                    input_provider=inputs,
                    require_authorization=True,
                    max_frame_age=2,
                )
                facade = MaaVisionFacade(bridge, ResourceSpec(bundle), raw_size=raw)
                await facade.start()
                try:
                    for negative in ("none", "hidden", "duplicate", "low-contrast"):
                        await evaluate(
                            session,
                            """{
                            document.querySelector('#extra-anchor')?.remove();
                            const img=document.querySelector('#confirm .anchor');
                            img.style.visibility='visible';img.style.opacity='1';
                            quizTest.advance(10000);
                        }""",
                        )
                        if negative == "hidden":
                            await evaluate(
                                session,
                                "document.querySelector('#confirm .anchor')"
                                ".style.visibility='hidden'",
                            )
                        elif negative == "low-contrast":
                            await evaluate(
                                session,
                                "document.querySelector('#confirm .anchor').style.opacity='.03'",
                            )
                        elif negative == "duplicate":
                            await evaluate(
                                session,
                                """{const q=document.querySelector('#confirm .anchor');
                                const c=q.cloneNode();c.id='extra-anchor';c.style.right='70px';
                                q.parentNode.appendChild(c)}""",
                            )
                        oracle = await evaluate(
                            session,
                            """({snapshot:quizTest.snapshot(),
                            button:(()=>{const q=document.querySelector('#confirm');
                            const r=q.getBoundingClientRect();
                            return {x:r.x,y:r.y,w:r.width,h:r.height}})()})""",
                        )

                        def plan(size):
                            request = next(
                                r
                                for r in QuizPlugin(ResourceSpec(bundle)).plan(size)
                                if r.key == "confirm"
                            )
                            pixels = round(32 * min(size[0] / 960, size[1] / 640))
                            return (
                                request,
                                TemplateRequest(
                                    "phase", f"phase-neutral-{pixels}.png", request.roi
                                ),
                            )

                        start = time.monotonic()
                        batch = await facade.recognize(plan)
                        row = dict(
                            configuration=[width, height, dpr, raw],
                            metrics=measured,
                            negative=negative,
                            oracle=oracle,
                            seconds=time.monotonic() - start,
                            requests=[
                                dataclasses.asdict(r)
                                for r in plan((batch.capture.width, batch.capture.height))
                            ],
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
                        (output / "report.json").write_text(
                            json.dumps(report, indent=2), encoding="utf-8"
                        )
                        os._exit(3)
                    facade = None
    finally:
        if facade:
            report["emergency_close"] = dataclasses.asdict(await facade.aclose())
            if not report["emergency_close"]["released"]:
                (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                os._exit(3)
        try:
            await finish(session, capture, inputs, target, original, report)
        finally:
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), bundle))
