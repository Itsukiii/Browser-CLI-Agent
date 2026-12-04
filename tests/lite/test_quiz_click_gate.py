"""An unpassed visual gate cannot even connect the prepared click experiment."""

import asyncio
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from bca.lite.vision_types import VisionError
from tests.lite import quiz_scoped_click_probe as probe
from tests.lite.quiz_owned_click_guard import (
    PROFILES,
    check_capture,
    evidence_gate,
    validate_report,
)


def test_failed_visual_gate_prevents_browser_creation(tmp_path, monkeypatch):
    monkeypatch.setenv("BCA_QUIZ_OWNED_CLICK_EXPERIMENT", "1")
    for name, count in (("matrix", 80), ("zoom80", 40)):
        path = tmp_path / name
        path.mkdir()
        data = dict(
            rows=[dict(index=i, passed=not (name == "zoom80" and i == 0)) for i in range(count)],
            closes=[dict(released=True)],
            cleanup=dict(pending=0, reader=False, connected=False),
        )
        (path / "report.json").write_text(json.dumps(data), encoding="utf-8")

    def forbidden(*args, **kwargs):
        pytest.fail("browser object created despite failed visual gate")

    monkeypatch.setattr(probe, "BrowserSession", forbidden)
    with pytest.raises(VisionError, match="evidence hash mismatch"):
        asyncio.run(probe.run(tmp_path / "must-not-exist", tmp_path, None))
    assert not (tmp_path / "must-not-exist").exists()


def test_explicit_feature_gate_required(tmp_path, monkeypatch):
    monkeypatch.delenv("BCA_QUIZ_OWNED_CLICK_EXPERIMENT", raising=False)
    with pytest.raises(VisionError):
        probe.gate(tmp_path)


ROOT = Path("docs/evidence/LITE-04/04.2-action-streamlining")


def test_pinned_evidence_allows_only_approved_groups():
    result = evidence_gate(ROOT, "1")
    assert result["files"] == 242
    assert result["groups"] == {
        "matrix": {"admitted": 80, "excluded": 0},
        "zoom80": {"admitted": 20, "excluded": 20},
    }
    assert result["configurations"] == [[2, True], [2, False], [80, False]]


@pytest.mark.parametrize(
    "mutation", ["count", "type", "scenario", "source", "negative", "close", "cleanup", "target"]
)
def test_semantic_evidence_fail_closed(mutation):
    data = json.loads((ROOT / "matrix/report.json").read_text())
    rows = [json.loads((ROOT / "matrix" / f"{i:04}.json").read_text()) for i in range(80)]
    if mutation == "count":
        data["rows"].pop()
    if mutation == "type":
        data["rows"][0]["raw"] = 1
    if mutation == "scenario":
        data["rows"][1]["step"] = "pre_select"
    if mutation == "source":
        rows[0]["batch"]["expired"] = True
    if mutation == "negative":
        row = next(r for r in data["rows"] if r["negative"])
        row["result"]["state"]["status"] = "MATCHED"
    if mutation == "close":
        data["closes"][0]["released"] = False
    if mutation == "cleanup":
        data["cleanup"]["pending"] = 1
    if mutation == "target":
        rows[0]["batch"]["binding"][0] = "other"
    for i, row in enumerate(data["rows"]):
        rows[i]["row"] = deepcopy(row)
    with pytest.raises(VisionError):
        validate_report("matrix", data, lambda i: rows[i])


@pytest.mark.parametrize("config", list(PROFILES))
@pytest.mark.parametrize("fault", [None, "size", "identity", "zoom", "age", "scroll", "document"])
def test_actual_capture_admission(config, fault):
    image, raw, viewport, dpr, zoom = PROFILES[config]
    geometry = NS(
        width=viewport[0],
        height=viewport[1],
        dpr=dpr,
        zoom=zoom,
        document=("owned", 1),
        scroll_x=0,
        scroll_y=0,
    )
    v = NS(
        width=viewport[0],
        height=viewport[1],
        capture_width=viewport[0],
        capture_height=viewport[1],
        capture_x=0,
        capture_y=0,
        scroll_x=0,
        scroll_y=0,
        device_scale_factor=dpr,
    )
    frame = NS(width=raw[0], height=raw[1], page_id="target", session_id="session", viewport=v)
    ref = NS(frame=frame, geometry=geometry, observed_at=100)
    batch = NS(
        capture=NS(
            width=image[0], height=image[1], binding=("target", "session", 1), source_ref=ref
        ),
        source_current=True,
        expired=False,
    )
    if fault == "size":
        frame.width += 1
    if fault == "identity":
        frame.page_id = "foreign"
    if fault == "zoom":
        geometry.zoom += 0.1
    if fault == "age":
        ref.observed_at = 97
    if fault == "scroll":
        v.scroll_x = 1
    if fault == "document":
        geometry.document = ("foreign", 1)
    args = (batch, config, "target", ("target", "session", 1), "owned")
    if fault:
        with pytest.raises(VisionError):
            check_capture(*args, now=101)
    else:
        assert check_capture(*args, now=101)["age"] == 1


def test_missing_evidence_prevents_browser_creation(tmp_path, monkeypatch):
    monkeypatch.setenv("BCA_QUIZ_OWNED_CLICK_EXPERIMENT", "1")

    def forbidden(*args, **kwargs):
        pytest.fail("browser created with missing evidence")

    monkeypatch.setattr(probe, "BrowserSession", forbidden)
    with pytest.raises(FileNotFoundError):
        asyncio.run(probe.run(tmp_path / "out", tmp_path, None))
    assert not (tmp_path / "out").exists()
