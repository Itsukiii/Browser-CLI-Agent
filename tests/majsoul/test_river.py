from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from majsoul.fast import FastRecognizer, RiverCheck
from majsoul.recognition import Recognizer, _split_side_pairs


def step(previous, slots, source="b", reason=None, fail=False):
    rgb = np.zeros((120, 160, 3), np.uint8)
    visible = []
    for x, y, level, horizontal in slots:
        rgb[y : y + 10, x : x + 10] = level
        visible.append(
            dict(
                local_box=[x, y, 10, 10],
                horizontal=horizontal,
                local_quad=[[x, y], [x + 9, y], [x + 9, y + 9], [x, y + 9]],
            )
        )
    r = RiverCheck(previous, reason)
    r.prepare(visible, rgb)
    for i, d in enumerate(visible):
        if r.reuse(i) is None:
            r.record(
                i,
                dict(
                    **d,
                    source_id=source,
                    reason="native candidate unavailable" if fail else None,
                    confidence=0.9,
                    value=None if fail else "example",
                ),
                2,
            )
    return r


A = (1, 1, 200, False)
B = (20, 1, 220, False)
C = (40, 1, 180, False)
D = (1, 25, 170, False)


def test_append_wrap_call_and_mutation():
    old = step(None, [A, B], "a", "initial")
    plus = step(old.entries, [A, B, C, D])
    assert plus.appended == 2 and plus.saved == 4
    assert [e[0]["classification_source_frame_id"] for e in plus.entries] == ["a", "a", "b", "b"]
    same = step(plus.entries, [A, B, C, D])
    assert same.metrics()["check_mode"] == "stable_prefix_checked"
    gone = step(same.entries, [A, B, C])
    missed = RiverCheck(same.entries)
    missed.prepare([e[0] for e in same.entries[:3]], np.full((120, 160, 3), 200, np.uint8))
    assert missed.reason == "tail_still_visible" and not missed.revoked
    assert gone.revoked == 1 and gone.reused == 3 and len(gone.entries) == 3
    assert step(gone.entries, [A, B, (40, 1, 180, True)]).reused == 2
    assert step(gone.entries, [A, B, (40, 1, 70, False)]).reused == 2
    assert step(gone.entries, [A, C]).reason == "order_or_geometry"
    assert step(gone.entries, []).reason == "multiple_missing"
    shift = step(gone.entries, [(x + 10, y + 10, level, h) for x, y, level, h in [A, B, C]])
    assert shift.reused == 3


def test_tiny_animation_does_not_drift_or_cache_failure():
    old = step(None, [A], "a")
    mild = step(old.entries, [(1, 1, 201, False)])
    assert mild.reused == 1
    assert not step(mild.entries, [(1, 1, 220, False)]).reused
    bad = step(None, [A], fail=True)
    assert bad.failed and not step(bad.entries, [A]).reused


def test_two_distinct_insets_required():
    b = dict(box=[0, 0, 64, 68])
    top = dict(box=[1, 1, 60, 31])
    below = dict(box=[3, 35, 60, 32])
    assert list(_split_side_pairs([b], [below, top])) == [top, below]
    for faces in [[top], [top, top], [top, below, below], []]:
        assert list(_split_side_pairs([b], faces)) == [b]


def test_real_fast_binding_and_freshness(monkeypatch):
    import majsoul.fast as module
    from majsoul.geometry import Layout

    rec = object.__new__(Recognizer)
    rec.resources = Path("plugins/majsoul/res")
    rec.vision = SimpleNamespace(jobs=0, match_seconds=0)
    rec.classify = lambda *a: ("test", 0.9, [], None)
    rgb = np.zeros((900, 1600, 3), np.uint8)
    rgb[315:351:2, 752:872] = 255
    rgb[460:512, 650:690] = 255
    monkeypatch.setattr(
        module, "locate", lambda im: Layout(im, (1600, 900), False, (0, 0, 1600, 900), 1, "pc")
    )
    fast = FastRecognizer(rec)
    start = datetime.now(UTC)

    def read(i, binding=("t", "s", 1, 1)):
        f = SimpleNamespace(frame_id=str(i), captured_at=start + timedelta(seconds=i))
        return fast.recognize(rgb, f, binding)[0]

    key = "players.self.discards"
    read(0)
    rgb[285:320, 970:1030] = 255
    second = read(1)
    assert second["domains"][key]["reused_tiles"] == 1
    assert second["domains"]["players.right.discards"]["appended_tiles"] == 1
    tile = second["players"]["self"]["discards"]["value"][0]
    assert tile["classification_source_frame_id"] == "0" and tile["capture_frame_id"] == "1"
    tile["value"] = "tampered"
    assert read(2)["players"]["self"]["discards"]["value"][0]["value"] == "test"
    assert read(11)["domains"][key]["resync_reason"] == "frame_gap"
    with pytest.raises(ValueError, match="late"):
        read(5)
    for i, b in enumerate(
        [("u", "s", 1, 1), ("u", "x", 1, 1), ("u", "x", 2, 1), ("u", "x", 2, 2)], 12
    ):
        assert read(i, b)["domains"][key]["reused_tiles"] == 0
    read(16)
    rgb[315:351, 752:872] = 255 - rgb[315:351, 752:872]
    assert read(17)["domains"][key]["resync_reason"] == "round_or_scene"
    rgb[315:351, 752:872] = 0
    assert read(18)["domains"][key]["resync_reason"] == "uncertain_scene"
    rec.classify = lambda *a: (_ for _ in ()).throw(RuntimeError("native"))
    with pytest.raises(RuntimeError):
        read(19)
    assert not fast.cache


@pytest.mark.parametrize(
    "width,height,expected", [(47, 37, True), (60, 37, False), (47, 32, False)]
)
def test_left_perspective_uses_both_sideways_directions(monkeypatch, width, height, expected):
    from majsoul import recognition
    from majsoul.geometry import Layout

    rec = object.__new__(Recognizer)
    rec.vision = SimpleNamespace(jobs=0, match_seconds=0)
    rec.boxes = {"discards.left": [0, 0, 100, 100]}
    rec.config = {"directions": {"left": 90}}
    rec.source_id = "a"
    rec.observed_at = "now"
    rec.layout = Layout(
        np.zeros((900, 1600, 3), np.uint8), (1600, 900), False, (0, 0, 1600, 900), 1, "pc"
    )
    quad = [[0, 0], [width, 0], [width, height], [0, height]]
    monkeypatch.setattr(
        recognition, "tile_faces", lambda *a, **kw: [dict(box=[0, 0, width, height], quad=quad)]
    )
    attempts = []

    def classify(*args):
        attempts.append(True)
        return str(len(attempts)), 0.9, [], None

    rec.classify = classify
    t = rec.tiles("discards.left", "left")["value"][0]
    assert t["horizontal"] is expected
    assert len(attempts) == 1 + expected
    if expected:
        assert t["value"] is None and t["reason"] == "orientation ambiguity"
