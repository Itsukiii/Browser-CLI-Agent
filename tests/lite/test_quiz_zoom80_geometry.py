"""Window setup cannot authorize clicks; source geometry guard remains exact."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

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


def readback(zoom, dpr=None):
    return {
        "runtime": {"dpr": 1.5 * zoom if dpr is None else dpr},
        "layout": {
            "cssVisualViewport": {"zoom": zoom},
            "cssLayoutViewport": {"clientWidth": 1000 / zoom},
        },
    }


def setup_sequence(monkeypatch, values):
    session = SimpleNamespace(
        page_id="owned",
        session_id="session",
        generation=1,
        connection=SimpleNamespace(
            send=AsyncMock(return_value={"windowId": 7, "bounds": {"width": 1000}})
        ),
    )
    monkeypatch.setattr(geometry, "metrics", AsyncMock(side_effect=values))
    monkeypatch.setattr(geometry, "evaluate", AsyncMock(return_value="document"))
    monkeypatch.setattr(
        geometry, "foreground_identity", Mock(return_value={"owned": True, "hwnd": 42})
    )
    keys = Mock(return_value={"foreground_owned": True})
    monkeypatch.setattr(geometry, "desktop_key", keys)
    return session, keys


def test_passive_readback_each_key_once(monkeypatch):
    values = [readback(z) for z in (0.8, 0.8, 1, 1, 1, 0.9, 0.9, 0.9, 0.8, 0.8)]
    session, keys = setup_sequence(monkeypatch, values)
    trace = {}
    asyncio.run(geometry.settle_zoom80(session, "owned", "document", trace, samples=4, interval=0))
    assert [c.args[0] for c in keys.call_args_list] == [0x30, 0xBD, 0xBD]
    assert [s["expected"] for s in trace["steps"]] == [1, 0.9, 0.8]
    assert all(s["settled"] and len(s["samples"]) == 3 for s in trace["steps"])
    assert trace["actual"]["runtime"]["dpr"] == pytest.approx(1.2)


@pytest.mark.parametrize(
    "bad", [readback(0.8), readback(0.9, 1.5), readback(float("nan")), readback(0.9, float("inf"))]
)
def test_missing_or_inconsistent_step_stops_before_next_key(monkeypatch, bad):
    session, keys = setup_sequence(monkeypatch, [readback(1), readback(1), readback(1), bad, bad])
    trace = {}
    with pytest.raises(VisionError):
        asyncio.run(
            geometry.settle_zoom80(session, "owned", "document", trace, samples=2, interval=0)
        )
    assert keys.call_count == 2
    assert trace["error"] and trace["steps"][-1]["samples"]
    assert len(trace["steps"][-1]["samples"]) <= 2


@pytest.mark.parametrize("fault", ["window", "target", "document", "foreground", "timeout"])
def test_readback_identity_and_timeout_persist_diagnostics(monkeypatch, fault):
    session, keys = setup_sequence(monkeypatch, [readback(1), readback(1)])
    if fault == "window":
        session.connection.send.side_effect = [
            {"windowId": 7, "bounds": {}},
            {"windowId": 8, "bounds": {}},
        ]
    if fault == "document":
        geometry.evaluate.side_effect = ["document", "other"]
    if fault == "foreground":
        geometry.foreground_identity.side_effect = [{"owned": True}, {"owned": False}]
    if fault == "target":

        def key(k):
            session.page_id = "other"

        keys.side_effect = key
    if fault == "timeout":
        geometry.metrics.side_effect = [readback(1), TimeoutError("read timeout")]
    trace = {}
    with pytest.raises((VisionError, TimeoutError)):
        asyncio.run(
            geometry.settle_zoom80(session, "owned", "document", trace, samples=2, interval=0)
        )
    assert keys.call_count == 1
    assert trace["error"]
    assert trace["steps"][0]["samples"][0]["at"] > 0


def test_window_move_since_settling_does_not_maximize(monkeypatch):
    send = AsyncMock(return_value={"windowId": 8, "bounds": {}})
    session = SimpleNamespace(page_id="owned", connection=SimpleNamespace(send=send))
    monkeypatch.setattr(geometry, "metrics", AsyncMock(return_value={}))
    trace = {}
    with pytest.raises(VisionError, match="since zoom readback"):
        asyncio.run(geometry.restore_baseline_window(session, "owned", trace, expected_window=7))
    assert send.call_count == 1
    assert trace["before"]["window"]["windowId"] == 8
