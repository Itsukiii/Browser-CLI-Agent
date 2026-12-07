"""No input path is available in candidate feasibility screening."""

import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest

from bca.lite.vision_types import VisionError
from tests.lite import quiz_controlled_probe as p


def test_readonly_blocks_both_layers():
    with pytest.raises(VisionError, match="native click forbidden"):
        p.forbid_click(1, 2)
    with pytest.raises(VisionError, match="CDP input forbidden"):
        asyncio.run(p.ReadOnlyInput(NS()).execute(None))


@pytest.mark.parametrize("size,target", [((900, 900), "owned"), ((1240, 1152), "foreign")])
def test_unlisted_or_foreign_window_rejected(size, target):
    send = AsyncMock()
    session = NS(page_id=target, connection=NS(send=send))
    with pytest.raises(VisionError):
        asyncio.run(p.set_window(session, "owned", 7, size, {}))
    send.assert_not_called()


def test_bounds_and_stability_readback(monkeypatch):
    before = dict(windowId=7, bounds=dict(windowState="maximized"))
    after = dict(windowId=7, bounds=dict(windowState="normal", width=1240, height=1152))
    send = AsyncMock(side_effect=[before, {}, {}, after, after])
    monkeypatch.setattr(p, "metrics", AsyncMock(return_value={"zoom": 0.8}))
    trace = {}
    result = asyncio.run(
        p.set_window(NS(page_id="owned", connection=NS(send=send)), "owned", 7, (1240, 1152), trace)
    )
    assert result["window"] == after
    assert len(trace["samples"]) == 2
    assert trace["requests"][1]["bounds"]["width"] == 1240


def test_window_drift_blocks_resize():
    send = AsyncMock(return_value=dict(windowId=8))
    trace = {}
    with pytest.raises(VisionError, match="drift"):
        asyncio.run(
            p.set_window(
                NS(page_id="owned", connection=NS(send=send)), "owned", 7, (1240, 1152), trace
            )
        )
    assert send.call_count == 1
    assert trace["before"]["windowId"] == 8


def test_settlement_does_not_require_unobserved_selection():
    assert p.step_expectations("settlement", {"round": "000001", "selected": 1}) == {}
    assert p.step_expectations("pre_select", {"round": "000001", "selected": 1}) == {}
    assert p.step_expectations("pre_confirm", {"round": "000001", "selected": 1}) == {
        "expected_round": "000001",
        "expected_selected": "B",
    }


def test_controlled_fixed_gate_and_semantics():
    import copy
    import json

    from tests.lite import quiz_controlled_guard as g

    profile = g.controlled_gate()
    assert profile["maa"] == [720, 735]
    original = json.loads((g.ROOT / "matrix/report.json").read_text())
    for mutation in ("group", "expired", "window", "negative"):
        data = copy.deepcopy(original)
        if mutation == "group":
            data["rows"][0]["label"] = "unknown"
        if mutation == "expired":
            data["rows"][0]["batch"]["expired"] = True
        if mutation == "window":
            data["rows"][1]["window"]["bounds"]["width"] += 1
        if mutation == "negative":
            data["rows"][12]["result"]["state"]["status"] = "MATCHED"
        with pytest.raises(VisionError):
            g.validate_matrix(data, lambda i, data=data: data["rows"][i])


def test_missing_new_evidence_denied(monkeypatch, tmp_path):
    from tests.lite import quiz_controlled_guard as g

    monkeypatch.setattr(g, "ROOT", tmp_path)
    with pytest.raises(FileNotFoundError):
        g.controlled_gate()


@pytest.mark.parametrize("fault", [None, "size", "age", "document", "binding", "crop"])
def test_new_capture_guard_exact_geometry_and_source(monkeypatch, fault):
    import json

    from bca.core.browser.geometry import Geometry
    from bca.core.protocol.models import Viewport
    from tests.lite import quiz_controlled_guard as g

    row = json.loads((g.ROOT / "matrix/0000.json").read_text())
    profile = g.shape(row)
    geometry = Geometry(**row["geometry"])
    viewport = Viewport(**row["viewport"])
    frame = NS(
        width=row["raw_size"][0],
        height=row["raw_size"][1],
        page_id="owned",
        session_id="session",
        viewport=viewport,
    )
    ref = NS(frame=frame, geometry=geometry, observed_at=100)
    capture = NS(
        width=row["batch"]["size"][0],
        height=row["batch"]["size"][1],
        binding=("owned", "session", 1),
        source_ref=ref,
    )
    batch = NS(capture=capture, source_current=True, expired=False)
    url = geometry.document[0]
    if fault == "size":
        capture.width += 1
    if fault == "age":
        ref.observed_at = 90
    if fault == "document":
        url = "foreign"
    if fault == "binding":
        capture.binding = ("foreign", "session", 1)
    if fault == "crop":
        import dataclasses

        frame.viewport = dataclasses.replace(viewport, capture_width=viewport.capture_width - 1)
    monkeypatch.setattr(g.time, "monotonic", lambda: 101)
    if fault:
        with pytest.raises(VisionError):
            g.check_controlled_capture(
                batch, (80, False), "owned", ("owned", "session", 1), url, profile
            )
    else:
        assert (
            g.check_controlled_capture(
                batch, (80, False), "owned", ("owned", "session", 1), url, profile
            )["age"]
            == 1
        )


def test_corrupted_new_evidence_denied(monkeypatch, tmp_path):
    import json

    from tests.lite import quiz_controlled_guard as g

    manifest = json.loads(
        __import__("pathlib")
        .Path(g.__file__)
        .with_name("controlled_click_evidence.json")
        .read_text()
    )
    first = tmp_path / next(iter(manifest))
    first.parent.mkdir(parents=True)
    first.write_text("tampered")
    monkeypatch.setattr(g, "ROOT", tmp_path)
    with pytest.raises(VisionError, match="evidence hash"):
        g.controlled_gate()
