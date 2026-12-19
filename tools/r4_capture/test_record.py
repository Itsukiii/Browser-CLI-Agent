"""Offline recorder checks without opening a browser."""

import asyncio
import base64
import hashlib
import io
import json
import runpy
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

api = runpy.run_path(str(Path(__file__).with_name("run.py")))


@pytest.mark.parametrize("fast", [False, True])
@pytest.mark.parametrize(
    ("case", "expected"), [("ok", "frames"), ("nav", "document_changed"), ("large", "png_limit")]
)
def test_limits(tmp_path, case, expected, fast):
    argv = ["--target", "test", "--auto", "--frames", "1", "--mib", "1"]
    args = api["options"](argv + (["--fast-png"] if fast else []))
    log = io.StringIO()
    session = SimpleNamespace(generation=1)
    geo = SimpleNamespace(document=("private", 1), dpr=1, zoom=1)

    async def capture(target):
        assert target == "test"
        return SimpleNamespace(
            frame_id="one",
            captured_at=datetime.now(UTC),
            width=2,
            height=2,
            data=b"x" * (1048577 if case == "large" else 2),
        )

    provider = SimpleNamespace(capture=capture, last_evidence=("one", geo, {}))
    init = SimpleNamespace(document=("private", 2) if case == "nav" else geo.document)
    asyncio.run(api["record"](args, session, provider, init, tmp_path, log, False))
    rows = list(map(json.loads, log.getvalue().splitlines()))
    assert rows[0]["schema"] == "r4-capture-v1" and rows[0]["fast_png"] is fast
    assert rows[-1]["reason"] == expected
    if case == "ok":
        frame = next(row for row in rows if row["event"] == "frame")
        assert frame["fast_png"] is fast and frame["format"] == "png"
        assert frame["quality"] is None and frame["save_ms"] >= 0
        assert frame["bytes"] == rows[-1]["png_bytes"] == rows[-1]["image_bytes"] == 2
        assert frame["sha256"] == hashlib.sha256(b"xx").hexdigest()
    assert len(list(tmp_path.glob("*.png"))) == int(case == "ok")
    assert "private" not in log.getvalue()


@pytest.mark.parametrize(
    "args", [["--hz", "nan"], ["--jitter", "51"], ["--auto"], ["--frames", "0"]]
)
def test_invalid(args):
    with pytest.raises(SystemExit):
        api["options"](args)


def jpeg_bytes(size):
    buf = io.BytesIO()
    Image.new("RGB", size, "#bf352d").save(buf, "JPEG", quality=90)
    return buf.getvalue()


@pytest.mark.parametrize(
    "args",
    [
        ["--format", "webp"],
        ["--quality", "90"],
        ["--format", "jpeg", "--quality", "101"],
        ["--format", "jpeg", "--fast-png"],
        ["--fast-png", "--quality", "95"],
    ],
)
def test_invalid_format(args):
    with pytest.raises(SystemExit):
        api["options"](args)


@pytest.mark.parametrize("case", ["ok", "large", "navigation", "rebind", "broken", "resize"])
def test_jpeg_record(tmp_path, monkeypatch, case):
    from bca.core.browser import geometry

    args = api["options"](
        [
            "--format",
            "jpeg",
            "--quality",
            "90",
            "--auto",
            "--target",
            "test",
            "--frames",
            "1",
            "--mib",
            "1",
        ]
    )
    geo = SimpleNamespace(
        document=("private", 1), dpr=1, zoom=1, width=64, height=48, surface_size=(64, 48)
    )
    raw = jpeg_bytes((64, 48))
    if case == "large":
        raw = raw[:2] + (b"\xff\xfe\xff\xff" + b"x" * 65533) * 17 + raw[2:]
    elif case == "broken":
        raw = raw[:-2]

    async def measure(session, *, timings):
        timings.update(layout_rpc_ms=1, runtime_rpc_ms=2)
        if session.snapped and case == "resize":
            return SimpleNamespace(width=65)
        return geo

    async def send(method, params):
        assert method == "Page.captureScreenshot"
        assert params == dict(
            format="jpeg", quality=90, fromSurface=True, captureBeyondViewport=False
        )
        session.snapped = True
        if case == "rebind":
            session.generation += 1
        return {"data": base64.b64encode(raw).decode()}

    monkeypatch.setattr(geometry, "measure_geometry", measure)
    session = SimpleNamespace(generation=1, is_ready=True, page_id="test", send=send, snapped=False)
    initial = SimpleNamespace(document=("private", 2)) if case == "navigation" else geo
    log = io.StringIO()
    coro = api["record"](args, session, None, initial, tmp_path, log, False)
    if case in ("rebind", "broken", "resize"):
        with pytest.raises(ValueError if case == "broken" else RuntimeError):
            asyncio.run(coro)
    else:
        asyncio.run(coro)
    rows = list(map(json.loads, log.getvalue().splitlines()))
    assert "private" not in log.getvalue()
    assert rows[0]["schema"] == "r4-capture-v2"
    assert rows[-1]["event"] == "end"
    if case == "ok":
        frame = next(row for row in rows if row["event"] == "frame")
        assert frame["format"] == "jpeg" and frame["quality"] == 90
        assert not rows[0]["fast_png"] and not frame["fast_png"]
        assert frame["file"] == "0000001.jpg" and not frame["crop_reencoded"]
        assert (tmp_path / frame["file"]).read_bytes() == raw
        assert frame["bytes"] == rows[-1]["image_bytes"] == len(raw)
        assert frame["sha256"] == hashlib.sha256(raw).hexdigest()
        assert rows[-1]["reason"] == "frames"
    else:
        assert not list(tmp_path.iterdir())
        assert rows[-1]["image_bytes"] == 0
        if case == "large":
            assert rows[-1]["reason"] == "image_limit"
        if case == "navigation":
            assert rows[-1]["reason"] == "document_changed"


def test_jpeg_scrollbars():
    geo = SimpleNamespace(width=60, height=44, surface_size=(64, 48))
    data = base64.b64encode(jpeg_bytes((128, 96))).decode()
    raw, width, height, cropped = api["verify_jpeg"](data, geo, 95)
    assert cropped and (width, height) == (120, 88)
    with Image.open(io.BytesIO(raw)) as img:
        img.load()
        assert img.format == "JPEG" and img.size == (width, height)
