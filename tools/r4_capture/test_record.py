"""Offline recorder checks without opening a browser."""

import asyncio
import io
import json
import runpy
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

api = runpy.run_path(str(Path(__file__).with_name("run.py")))


@pytest.mark.parametrize(
    ("case", "expected"), [("ok", "frames"), ("nav", "document_changed"), ("large", "png_limit")]
)
def test_limits(tmp_path, case, expected):
    args = api["options"](["--target", "test", "--auto", "--frames", "1", "--mib", "1"])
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
    assert json.loads(log.getvalue().splitlines()[-1])["reason"] == expected
    assert len(list(tmp_path.glob("*.png"))) == int(case == "ok")
    assert "private" not in log.getvalue()


@pytest.mark.parametrize(
    "args", [["--hz", "nan"], ["--jitter", "51"], ["--auto"], ["--frames", "0"]]
)
def test_invalid(args):
    with pytest.raises(SystemExit):
        api["options"](args)
