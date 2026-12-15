"""Fresh-frame proof and conservative unchanged classification provenance."""

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from majsoul.fast import FastRecognizer
from majsoul.recognition import Recognizer
from PIL import Image


def test_fast_new_frame_unchanged_and_binding_invalidation():
    rec = object.__new__(Recognizer)
    rec.resources = Path("plugins/majsoul/res")
    calls = []

    def tiles(region, *args, river=None):
        calls.append(region)
        return dict(
            value=[],
            status="unknown",
            reason="test",
            source_id=rec.source_id,
            performance=dict(jobs=2),
        )

    rec.tiles = tiles
    fast = FastRecognizer(rec)
    rgb = np.array(Image.open(Path(__file__).parent / "data/pc/12.png").convert("RGB"))

    def frame(fid):
        return SimpleNamespace(frame_id=fid, captured_at=datetime.now(UTC))

    first, _ = fast.recognize(rgb, frame("one"), ("target", "session", 1))
    second, _ = fast.recognize(rgb, frame("two"), ("target", "session", 1))
    assert calls.count("hand") == 1 and len(calls) == 9
    for key, domain in second["domains"].items():
        assert domain["capture_frame_id"] == "two"
        if key != "self.hand":
            assert domain["classification_source_frame_id"] is None  # Empty river.
            assert domain["reused_tiles"] == 0
            continue
        assert domain["classification_source_frame_id"] == "one"
        assert domain["check_mode"] == "checked_unchanged"
    with pytest.raises(ValueError, match="new Frame"):
        fast.recognize(rgb, frame("two"), ("target", "session", 1))
    fast.recognize(rgb, frame("three"), ("target", "session", 2))
    assert len(calls) == 14
    # Change actual hand pixels, not state JSON.
    changed = rgb.copy()
    changed[1350:1360, 800:810] = [0, 255, 0]
    result, _ = fast.recognize(changed, frame("four"), ("target", "session", 2))
    assert result["domains"]["self.hand"]["changed"]
    assert first["source"]["input_authority"] is False


def test_hand_slots_require_complete_identical_input_and_valid_source():
    from majsoul.fast import HandCheck

    def hand(previous, levels, shift=0, valid=True):
        rgb = np.zeros((150, 240, 3), np.uint8)
        visible = []
        for i, level in enumerate(levels):
            x = 10 + shift + 80 * i
            rgb[5:125, x : x + 70] = level
            visible.append(
                dict(
                    local_box=[x, 5, 70, 120],
                    local_quad=[[x, 5], [x + 69, 5], [x + 69, 124], [x, 124]],
                )
            )
        check = HandCheck(previous)
        check.prepare(visible, rgb)
        for i, d in enumerate(visible):
            if check.reuse(i) is None:
                check.record(
                    i,
                    dict(**d, source_id="a", reason=None, status="valid" if valid else "unknown"),
                    2,
                    0,
                )
        return check

    prior = hand(None, [100, 200]).entries
    assert hand(prior, [100, 200]).saved == 4
    assert hand(prior, [200, 100]).reused == 0
    assert hand(prior, [100, 199]).reused == 1
    assert hand(prior, [100, 200], shift=1).reused == 0
    assert hand(hand(None, [100], valid=False).entries, [100]).reused == 0
