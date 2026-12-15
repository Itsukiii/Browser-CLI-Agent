"""Content-only geometry and persistent native Frame adapter checks."""

import argparse
from pathlib import Path

import numpy as np
import pytest
from majsoul.geometry import locate
from majsoul.live import endpoint
from PIL import Image


def test_content_only_pc_mapping():
    image = Image.open(Path(__file__).parent / "data/pc/12.png").convert("RGB")
    rgb = np.array(image.crop((148, 170, 2500, 1493)))
    layout = locate(rgb)
    assert layout.profile == "pc"
    assert layout.rect == (0, 0, 2352, 1323)
    assert layout.box([0, 0, 1600, 900]) == [[0, 0], [2352, 0], [2352, 1323], [0, 1323]]


def test_loopback_endpoint_only():
    assert endpoint("http://127.0.0.1:9341")
    for value in ["http://example.com", "http://127.0.0.1.example.org", "http://u:p@localhost"]:
        with pytest.raises(argparse.ArgumentTypeError):
            endpoint(value)


def test_persistent_native_worker_frame_and_close():
    from io import BytesIO

    from majsoul.live_worker import LiveWorker

    from bca.core.protocol import Frame, ImageFormat, Viewport
    from bca.lite.vision_resources import ResourceSpec

    image = Image.open(Path(__file__).parent / "data/pc/12.png").convert("RGB")
    image = image.crop((148, 170, 2500, 1493))
    data = BytesIO()
    image.save(data, format="PNG")
    frame = Frame(
        width=2352,
        height=1323,
        data=data.getvalue(),
        format=ImageFormat.PNG,
        viewport=Viewport(width=2352, height=1323, capture_width=2352, capture_height=1323),
        page_id="synthetic-frame-test",
        session_id="synthetic-session",
    )
    worker = LiveWorker(ResourceSpec(Path("plugins/majsoul/res").resolve()))
    try:
        for _ in range(2):
            state, annotated, timing, _ = worker.scan(frame)
            assert state["source"]["id"] == frame.frame_id
            assert state["source"]["input_authority"] is False
            assert state["source"]["kind"] == "browser_frame"
            assert annotated.startswith(b"\x89PNG")
            assert timing["maa_template_ms"] > 0
    finally:
        assert worker.close()["released"]


def test_content_scene_with_patterned_sidebars_and_raster_rounding():
    image = Image.open(Path(__file__).parent / "data/pc/12.png").convert("RGB")
    scene = np.array(image.crop((148, 170, 2500, 1493)).resize((2397, 1349)))
    # Synthetic patterned sidebars, no manual ROI supplied to locate.
    rgb = np.zeros((1349, 2582, 3), np.uint8)
    rgb[:, :93] = [12, 18, 25]
    rgb[:, 2490:] = [12, 18, 25]
    rgb[:, 93:2490] = scene
    result = locate(rgb)
    assert result.profile == "pc"
    assert result.rect == (93, 0, 2397, 1349)


def test_rgb_control_epoch_drops_stop_frame(monkeypatch):
    import asyncio
    import json
    from types import SimpleNamespace

    from majsoul import live, live_worker

    from bca.lite import terminal
    from tests.core.browser.test_capture import CapturePeer

    async def scenario():
        gate = asyncio.Queue()
        published = []
        seen = []
        closed = []

        class Commands:
            async def read(self, prompt):
                return await gate.get()

            async def write(self, text):
                if text.startswith("{"):
                    published.append(json.loads(text))
                    gate.put_nowait("quit")
                    await asyncio.sleep(0)

        class Worker:
            def __init__(self, spec):
                pass

            def scan(self, sample, overlay):
                assert not overlay
                return {}, None, {}, None

            def fast_scan(self, sample, binding):
                frame, rgb = live_worker._pixels(sample)
                assert not rgb.flags.writeable
                seen.append((frame.frame_id, binding[-1]))
                return dict(self=dict(hand=dict(value=[])), players={}, domains={}), None, {}, None

            def close(self):
                closed.append(True)
                return dict(released=True)

        monkeypatch.setattr(terminal, "PromptTerminal", Commands)
        monkeypatch.setattr(live_worker, "LiveWorker", Worker)
        async with CapturePeer() as peer:
            dropped = []

            def stop():
                peer.after_capture = None
                dropped.append(True)
                gate.put_nowait("stop")
                gate.put_nowait("resume")

            peer.after_capture = stop
            args = SimpleNamespace(
                endpoint=peer.endpoint,
                target="page-a",
                model=Path("."),
                manifest=Path("."),
                debug_web=False,
                scans=0,
                list_targets=False,
            )
            await asyncio.wait_for(live.run(args), 5)
        assert dropped and len(closed) == 2 and len(published) == 1
        assert seen == [(published[0]["frame_id"], 1)]

    asyncio.run(scenario())
