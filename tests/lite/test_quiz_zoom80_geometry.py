"""Window setup cannot authorize clicks; source geometry guard remains exact."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bca.lite.vision_types import VisionError
from tests.lite import quiz_zoom80_geometry as geometry


def test_owned_window_request_and_return_are_recorded(monkeypatch):
    before = dict(windowId=7, bounds=dict(width=1400, height=1100))
    after = dict(windowId=7, bounds=dict(width=1920, height=1707, windowState="maximized"))
    send = AsyncMock(side_effect=[before, {}, after])
    session = SimpleNamespace(page_id="owned", connection=SimpleNamespace(send=send))
    monkeypatch.setattr(geometry, "metrics", AsyncMock(return_value={"actual": True}))
    trace = {}
    asyncio.run(geometry.restore_baseline_window(session, "owned", trace))
    assert trace["before"]["window"] == before
    assert trace["after"]["window"] == after
    assert send.call_args_list[1].args == (
        "Browser.setWindowBounds",
        dict(windowId=7, bounds=dict(windowState="maximized")),
    )


def test_foreign_target_never_resized():
    send = AsyncMock()
    session = SimpleNamespace(page_id="foreign", connection=SimpleNamespace(send=send))
    with pytest.raises(VisionError, match="target mismatch"):
        asyncio.run(geometry.restore_baseline_window(session, "owned", {}))
    send.assert_not_called()


def test_window_identity_drift_rejected(monkeypatch):
    send = AsyncMock(side_effect=[dict(windowId=7), {}, dict(windowId=8)])
    session = SimpleNamespace(page_id="owned", connection=SimpleNamespace(send=send))
    monkeypatch.setattr(geometry, "metrics", AsyncMock(return_value={}))
    with pytest.raises(VisionError, match="identity changed"):
        asyncio.run(geometry.restore_baseline_window(session, "owned", {}))


@pytest.mark.parametrize(
    "baseline,actual,zoom,valid",
    [
        (1.5, 1.2, 0.8, True),
        (1.5, 1.5, 1, False),
        (1.2, 0.96, 0.64, False),
        (1.5, float("nan"), 0.8, False),
    ],
)
def test_zoom_readback_requires_absolute_and_relative_zoom(baseline, actual, zoom, valid):
    trace = {
        "baseline": {"runtime": {"dpr": baseline}, "layout": {"cssVisualViewport": {"zoom": 1.0}}},
        "actual": {"runtime": {"dpr": actual}, "layout": {"cssVisualViewport": {"zoom": zoom}}},
    }
    if valid:
        geometry.validate_zoom(trace)
    else:
        with pytest.raises(VisionError, match="zoom mismatch"):
            geometry.validate_zoom(trace)
    assert "actual" in trace
