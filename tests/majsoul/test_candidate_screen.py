"""Pure OpenCV screening contracts; no Maa or browser lifecycle."""

from importlib.resources import files

import cv2
import numpy as np
import pytest
from majsoul.candidate_screen import screen
from majsoul.geometry import symbol
from PIL import Image


def glyph(seed=1):
    return np.random.default_rng(seed).integers(0, 256, (12, 8, 3), dtype=np.uint8)


def test_translation_search_keeps_all_competitors_and_ties():
    template = glyph()
    image = np.full((20, 16, 3), 245, np.uint8)
    image[6:18, 3:11] = template
    templates = {"rival": glyph(2), "winner_b": template, "winner_a": template.copy()}
    ranked = screen(image, templates)
    assert [code for code, _ in ranked[:2]] == ["winner_a", "winner_b"]
    assert ranked[0][1] == pytest.approx(1, abs=1e-6)
    assert len(ranked) == len(templates)
    # Duplicate classes must remain tied, so downstream margin cannot pass.
    assert ranked[0][1] - ranked[1][1] == 0


def test_negative_rival_and_channel_order_are_preserved():
    image = glyph()
    templates = {"match": image.copy(), "opposite": 255 - image}
    ranked = screen(image, templates)
    assert dict(ranked)["opposite"] == pytest.approx(-1, abs=1e-6)
    bgr = screen(image[:, :, ::-1], {k: t[:, :, ::-1] for k, t in templates.items()})
    assert [code for code, _ in bgr] == [code for code, _ in ranked]
    assert [score for _, score in bgr] == pytest.approx([score for _, score in ranked], abs=1e-6)


@pytest.mark.parametrize("group", ["hand", "table_face"])
def test_all_36_resource_classes_self_match_without_native(group):
    root = files("majsoul").joinpath("res", "image", group)
    templates = {}
    for path in sorted(root.glob("*.png")):
        if path.stem != "5z":
            with Image.open(path) as image:
                templates[path.stem] = symbol(np.array(image.convert("RGB")))[0]
    assert len(templates) == 36
    for code, template in templates.items():
        padded = cv2.copyMakeBorder(template, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=(245,) * 3)
        before = padded.copy()
        ranked = screen(padded, templates)
        assert len(ranked) == 36
        assert ranked[0][0] == code
        assert ranked[0][1] == pytest.approx(1, abs=1e-5)
        np.testing.assert_array_equal(padded, before)


@pytest.mark.parametrize(
    "image,templates,reason",
    [
        (glyph().astype(np.float32), {"a": glyph()}, "uint8"),
        (np.zeros((12, 8), np.uint8), {"a": glyph()}, "three-channel"),
        (np.zeros((0, 8, 3), np.uint8), {"a": glyph()}, "nonempty"),
        (glyph(), {}, "at least one"),
        (glyph(), {"": glyph()}, "codes"),
        (glyph(), {"a": glyph(), "bad": np.zeros((13, 8, 3), np.uint8)}, "exceeds"),
        (glyph(), {"a": glyph(), "blank": np.full((12, 8, 3), 245, np.uint8)}, "variation"),
    ],
)
def test_invalid_competitor_fails_whole_screen(image, templates, reason):
    with pytest.raises(ValueError, match=reason):
        screen(image, templates)


def test_nonfinite_response_fails_closed(monkeypatch):
    monkeypatch.setattr(cv2, "matchTemplate", lambda *_: np.array([[np.nan]], np.float32))
    with pytest.raises(ValueError, match="nonfinite"):
        screen(glyph(), {"a": glyph()})
