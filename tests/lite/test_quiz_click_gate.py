"""An unpassed visual gate cannot even connect the prepared click experiment."""

import asyncio
import json

import pytest

from tests.lite import quiz_scoped_click_probe as probe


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
    with pytest.raises(AssertionError, match="visual gate failed: zoom80"):
        asyncio.run(probe.run(tmp_path / "must-not-exist", tmp_path, None))
    assert not (tmp_path / "must-not-exist").exists()


def test_explicit_feature_gate_required(tmp_path, monkeypatch):
    monkeypatch.delenv("BCA_QUIZ_OWNED_CLICK_EXPERIMENT", raising=False)
    with pytest.raises(AssertionError):
        probe.gate(tmp_path)
