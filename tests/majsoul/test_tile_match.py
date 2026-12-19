"""R1 fail-closed behavior and independent exact evidence."""

from pathlib import Path

import cv2
import numpy as np
import pytest
from majsoul import recognition
from majsoul.recognition import Recognizer
from majsoul.tile_match import exact

RES = Path(__file__).resolve().parents[2] / "plugins/majsoul/res"


@pytest.fixture
def rec():
    return Recognizer(RES, None, tile_backend="opencv")


def test_evidence(rec):
    t = rec.templates["hand"]["2s"]
    a = cv2.copyMakeBorder(t, 4, 4, 4, 4, cv2.BORDER_REPLICATE)
    result = exact(a, t)
    assert result["job_id"] is None and result["valid"]
    assert result["peak_box"] == [4, 4, 48, 72]
    assert result["score"] == pytest.approx(1, abs=1e-5)
    for bad in (t[:-1], t.astype(float), np.ones_like(t), t[:, :, 0], None):
        assert exact(a, bad) is None
    assert exact(a[:-1], t) is None
    with pytest.raises(ValueError):
        Recognizer(RES, None, tile_backend="typo")


@pytest.mark.parametrize("value", [np.nan, np.inf, 1.1, -1.1, -0.2, 0.0])
def test_response(rec, monkeypatch, value):
    t = rec.templates["hand"]["2s"]
    monkeypatch.setattr(cv2, "matchTemplate", lambda *_: np.full((9, 9), value, np.float32))
    got = exact(np.zeros((80, 56, 3), np.uint8), t)
    if value in (-0.2, 0.0):
        assert got["score"] == 0
        assert got["status"] == ("MATCHED" if value == 0 else "NOT_FOUND")
    else:
        assert got is None


@pytest.mark.parametrize(
    "first,second,accept",
    [
        (0.67999, 0.2, False),
        (0.68001, 0.2, True),
        (0.8, 0.74501, False),
        (0.8, 0.74499, True),
        (0.9, 0.9, False),
        (0.9, None, False),
    ],
)
def test_thresholds(rec, monkeypatch, first, second, accept):
    bank = rec.banks["hand"]
    a, b = [k for k in bank.fixed if bank.colors[k] <= 0.1 and k not in ("1s", "8p")][:2]
    scores = dict.fromkeys(bank.fixed, 0.1)
    scores.update({a: first, b: second or 0.2})
    monkeypatch.setattr(bank, "rank", lambda *_: list(scores.items()))
    values = iter([first, second])

    def verify(*_):
        v = next(values)
        return None if v is None else dict(score=v, job_id=None, valid=True, backend="opencv")

    monkeypatch.setattr(recognition, "exact", verify)
    label, _, _, reason = rec.classify(bank.templates[a], "hand")
    assert label == (a if accept else None)
    if second is None:
        assert reason == "opencv candidate unavailable"


def test_exhaustive_recovery(rec, monkeypatch):
    bank = rec.banks["hand"]
    monkeypatch.setattr(bank, "rank", lambda *_: [(code, 0.4) for code in bank.fixed])
    label, _, cs, _ = rec.classify(bank.templates["2s"], "hand")
    assert label == "2s"
    assert all(c["valid"] and c["job_id"] is None for c in cs)
    assert bank.counts["exhaustive"] == 1


@pytest.mark.parametrize("delta,expected", [(0.23, "2s"), (0.230001, None)])
def test_color_cutoff(rec, monkeypatch, delta, expected):
    bank = rec.banks["hand"]
    monkeypatch.setattr(recognition, "red_ratio", lambda _: 0.0)
    monkeypatch.setattr(bank, "colors", {c: delta for c in bank.fixed})
    assert rec.classify(bank.templates["2s"], "hand")[0] == expected


def test_blank_evidence(rec):
    blank = np.full((72, 48, 3), 240, np.uint8)
    assert rec.classify(blank, "hand")[0] == "5z"
    blank[:, :, 0] = 100
    assert rec.classify(blank, "hand")[0] is None
