"""Production screening invariants. No browser connection."""

import hashlib
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
from majsoul import live_worker
from majsoul.candidate_screen import ScreeningBank, screen
from majsoul.recognition import Recognizer

RES = Path("plugins/majsoul/res")


@pytest.fixture(scope="module")
def hand():
    return Recognizer(RES, None, backend="cached").banks["hand"]


def test_immutable_and_checked_once(hand, monkeypatch):
    t = hand.templates["1s"]
    assert t.flags.c_contiguous
    with pytest.raises(ValueError):
        t.setflags(write=True)
    with pytest.raises(TypeError):
        hand.templates["1s"] = t
    img = cv2.copyMakeBorder(t, 4, 4, 4, 4, cv2.BORDER_CONSTANT)
    expected = screen(img, hand.fixed)

    def unexpected(*args, **kwargs):
        raise AssertionError("repeated range validation")

    monkeypatch.setattr(np, "ptp", unexpected)
    assert hand.rank(img) == expected
    assert hand.rank(img) == expected
    with pytest.raises(ValueError):
        hand.rank(img.astype(float))


@pytest.mark.parametrize(
    "bad",
    [
        np.zeros((72, 48, 3), np.uint8),
        np.ones((72, 48, 3)),
        np.zeros((48, 72, 3), np.uint8),
        np.ones((72, 48), np.uint8),
    ],
)
def test_bad_glyph(hand, bad):
    with pytest.raises(ValueError):
        ScreeningBank("v", "hand", dict(hand.templates, bad=bad))
    with pytest.raises(ValueError):
        ScreeningBank("v", "hand", {**hand.templates, "1s": bad})


def test_replaced_bank_isolated(hand, tmp_path):
    root = tmp_path / "res"
    shutil.copytree(RES, root, ignore=shutil.ignore_patterns("example"))
    manifest = root / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf8"))
    entry = next(e for e in data["tiles"] if e["code"] == "1s" and e["set"] == "hand")
    asset = root / entry["path"]
    asset.write_bytes((root / "image/hand/2s.png").read_bytes())
    with pytest.raises(ValueError, match="checksum"):
        Recognizer(root, None)
    entry["sha256"] = hashlib.sha256(asset.read_bytes()).hexdigest()
    data["asset_version"] = "replacement"
    manifest.write_text(json.dumps(data), encoding="utf8")
    other = Recognizer(root, None)
    assert other.banks["hand"].keys != hand.keys
    assert ("replacement", "hand", "1s", "original") in other.banks["hand"].keys
    assert ("replacement", "table_face", "1s", "original") in other.banks["table_face"].keys
    assert np.array_equal(other.templates["hand"]["1s"], hand.templates["2s"])
    assert not np.array_equal(other.templates["hand"]["1s"], hand.templates["1s"])
    data["tiles"].append(entry)
    manifest.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError, match="duplicate"):
        Recognizer(root, None)


def test_worker_closes_on_corrupt_initialization(monkeypatch, tmp_path):
    closed = []
    fake = SimpleNamespace(__enter__=lambda: None, close=lambda: closed.append(True))
    monkeypatch.setattr(live_worker, "ImageVision", lambda spec: fake)
    with pytest.raises(FileNotFoundError):
        live_worker.LiveWorker(SimpleNamespace(bundle=tmp_path))
    assert closed == [True]


def test_unknown_size_legacy(hand):
    image = hand.templates["1s"]
    assert hand.rank(image) == screen(image, hand.fixed)
    with pytest.raises(ValueError, match="exceeds"):
        hand.rank(image[:-1])
