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


@pytest.fixture
def matrix(hand):
    return ScreeningBank("v", "hand", hand.templates, "matrix")


def test_variance_shapes_nonfinite(matrix, monkeypatch):
    for image in (
        np.full((80, 56, 3), 180, np.uint8),
        np.random.default_rng(9).integers(120, 122, (80, 56, 3), dtype=np.uint8),
    ):
        assert matrix.rank(image) == screen(image, matrix.fixed)
    assert matrix.counts["flat"] == 2
    monkeypatch.setattr(matrix, "_peaks", lambda x: np.full(36, np.nan))
    assert matrix.rank(image) == screen(image, matrix.fixed)
    assert matrix.counts["numeric"] == 1
    assert matrix.rank(image[:-1]) == screen(image[:-1], matrix.fixed)
    with pytest.raises(ValueError):
        matrix.rank(image[:10])


@pytest.mark.parametrize(
    ("best", "runner", "reason"),
    [
        (0.8, 0.8, "tie"),
        (0.76, 0.75999, "tie"),
        (0.68001, 0.5, "threshold"),
        (0.67999, 0.42, "threshold"),
        (0.70, 0.64501, "margin"),
        (0.70, 0.64499, "margin"),
        (0.5, 0.1, "threshold"),
        (0.6, 0.45, "margin"),
        (-0.03, -0.05, "weak"),
    ],
)
def test_guard(matrix, best, runner, reason):
    codes = [c for c in matrix.fixed if matrix.colors[c] <= 0.23]
    assert matrix._risk([(codes[0], best), (codes[1], runner)], 0, 0.68, 0.055) == reason


def test_exact_negative(matrix):
    img = cv2.copyMakeBorder(255 - matrix.templates["1s"], 4, 4, 4, 4, cv2.BORDER_REPLICATE)
    exact = dict(screen(img, matrix.fixed))
    got = dict(matrix.rank(img))
    assert exact["1s"] < 0
    assert got["1s"] == exact["1s"]
    assert matrix.counts["exact_classes"] > 0


def test_native_delta_uses_exact(matrix):
    img = cv2.copyMakeBorder(matrix.templates["1s"], 4, 4, 4, 4, cv2.BORDER_REPLICATE)
    score = dict(screen(img, matrix.fixed))["1s"]
    for loss in (0.00299, 0.00301):
        candidate = dict(code="1s", job_id=1, score=score - loss, screen_score=score + 0.00002)
        assert matrix.disagrees(img, [candidate]) == (loss > 0.003)
        assert candidate["screen_score"] == score
    assert matrix.counts["native_boundary"] == 2


@pytest.mark.parametrize(
    "failure",
    [
        None,
        SimpleNamespace(job_id=None, status="MATCHED"),
        SimpleNamespace(job_id=2, status="ERROR"),
        SimpleNamespace(job_id=2, status="MATCHED", best=None),
        SimpleNamespace(job_id=3, status="MATCHED", best=SimpleNamespace(score=np.nan)),
    ],
)
def test_native_failure_never_grants_match(failure):
    rec = Recognizer(RES, SimpleNamespace(match=lambda *args: failure), backend="matrix")
    assert rec.classify(rec.templates["hand"]["1s"], "hand")[0] is None


def test_random_scores_and_order(matrix):
    rng = np.random.default_rng(93)
    for _ in range(12):
        image = rng.integers(0, 256, (80, 56, 3), dtype=np.uint8)
        expected = screen(image, matrix.fixed)
        ranked = matrix.rank(image)
        assert len(ranked) == 36
        assert [k for k, _ in ranked[:2]] == [k for k, _ in expected[:2]]
        assert dict(ranked) == pytest.approx(dict(expected), abs=1e-4)
    assert matrix.counts["matrix"] > 0


def test_dynamic_variant_revalidated(monkeypatch):
    from majsoul import recognition

    # Force the approved 1s retry with a high margin below threshold.
    rec = Recognizer(RES, None, backend="matrix")
    rec.config.update(version="pc-test", tile_threshold=0.68, tile_margin=0.055)
    bank = rec.banks["hand"]
    original = dict(bank.fixed)
    scores = {k: (0.6 if k == "1s" else 0.1) for k in bank.fixed}
    monkeypatch.setattr(bank, "rank", lambda *args: list(scores.items()))
    seen = []

    def dynamic(img, templates):
        assert all(v is not original[k] for k, v in templates.items())
        seen.append(True)
        scores["1s"] = 0.85
        return list(scores.items())

    monkeypatch.setattr(recognition, "screen", dynamic)

    def match(image, template, code):
        return SimpleNamespace(job_id=1, status="MATCHED", best=SimpleNamespace(score=scores[code]))

    rec.vision = SimpleNamespace(match=match)
    assert rec.classify(bank.fixed["1s"], "hand")[0] == "1s"
    assert seen == [True]


def test_matrix_buffers_owned_per_recognizer(matrix):
    second = ScreeningBank("v", "hand", matrix.templates, "matrix")
    assert second.keys == matrix.keys
    assert not np.shares_memory(second._patches, matrix._patches)
    assert not np.shares_memory(second._matrix, matrix._matrix)


def test_native_runner_failure_also_rejects(monkeypatch):
    rec = Recognizer(RES, None, backend="matrix")
    bank = rec.banks["table_face"]
    scores = {code: (0.94 if code == "2s" else 0.1) for code in bank.fixed}
    monkeypatch.setattr(bank, "rank", lambda *args: list(scores.items()))
    responses = iter(
        [SimpleNamespace(job_id=5, status="MATCHED", best=SimpleNamespace(score=0.94)), None]
    )
    rec.vision = SimpleNamespace(match=lambda *args: next(responses))
    label, _, _, reason = rec.classify(bank.templates["2s"], "table_face")
    assert label is None and reason == "native candidate unavailable"


@pytest.mark.parametrize(
    ("best", "second", "expected"),
    [
        (0.67999, 0.2, False),
        (0.68001, 0.2, True),
        (0.8, 0.74501, False),
        (0.8, 0.74499, True),
        (0.9, 0.9, False),
    ],
)
def test_decision_boundary_keeps_native_arbitration(monkeypatch, best, second, expected):
    rec = Recognizer(RES, None, backend="matrix")
    bank = rec.banks["hand"]
    codes = [k for k in bank.fixed if bank.colors[k] <= 0.1 and k not in ("1s", "8p")]
    a, b = codes[:2]
    scores = dict.fromkeys(bank.fixed, 0.1)
    scores.update({a: best, b: second})
    monkeypatch.setattr(bank, "rank", lambda *args: list(scores.items()))
    calls = []

    def match(img, t, code):
        calls.append(code)
        return SimpleNamespace(status="MATCHED", job_id=4, best=SimpleNamespace(score=scores[code]))

    rec.vision = SimpleNamespace(match=match)
    label, *_ = rec.classify(bank.templates[a], "hand")
    assert (label == a) == expected
    assert set(calls) == {a, b}


def test_equal_templates_use_exact_screen(hand):
    same = {k: hand.fixed["1s"] for k in hand.templates}
    bank = ScreeningBank("same", "hand", same, "matrix")
    image = cv2.copyMakeBorder(hand.fixed["1s"], 4, 4, 4, 4, cv2.BORDER_REPLICATE)
    assert bank.rank(image, bank.colors["1s"]) == screen(image, bank.fixed)
    assert bank.counts["tie"] == 1


def test_production_backend_and_legacy_escape_hatch():
    assert Recognizer(RES, None).banks["hand"].backend == "matrix"
    old = Recognizer(RES, None, backend="legacy").banks["hand"]
    img = cv2.copyMakeBorder(old.templates["1s"], 4, 4, 4, 4, cv2.BORDER_REPLICATE)
    assert old.rank(img) == screen(img, old.fixed)
    assert old.counts["legacy"] == 1


def test_invalid_frame_never_reaches_recognizer():
    from PIL import UnidentifiedImageError

    worker = object.__new__(live_worker.LiveWorker)
    worker.fast = SimpleNamespace(recognize=lambda *args: pytest.fail("bad frame accepted"))
    with pytest.raises(UnidentifiedImageError):
        worker.fast_scan(SimpleNamespace(data=b"invalid"), ("target", "session", 1))


def test_screening_does_not_cross_binding_epochs():
    from datetime import UTC, datetime

    from majsoul.fast import FastRecognizer
    from PIL import Image

    rec = Recognizer(RES, None)
    fast = FastRecognizer(rec)
    rgb = np.array(Image.open(Path(__file__).parent / "data/pc/12.png").convert("RGB"))
    rec.tiles = lambda *args, **kwargs: dict(
        status="unknown", reason="test", value=[], performance=dict(jobs=0)
    )
    for n, binding in enumerate(
        [
            ("a", "s", 1, "v1", 0),
            ("a", "s", 1, "v1", 0),
            ("a", "s", 1, "v2", 0),
            ("a", "s", 1, "v2", 1),
            ("b", "s", 1, "v2", 1),
        ]
    ):
        frame = SimpleNamespace(frame_id=str(n), captured_at=datetime.now(UTC))
        state, _ = fast.recognize(rgb, frame, binding)
        for key, d in state["domains"].items():
            assert d["capture_frame_id"] == str(n)
            if key == "self.hand":
                assert d["classification_source_frame_id"] == str(0 if n == 1 else n)
            elif n != 1:
                assert d["resync_reason"] in ("initial_or_binding", "uncertain_scene")
    with pytest.raises(ValueError, match="new Frame"):
        fast.recognize(rgb, frame, binding)
