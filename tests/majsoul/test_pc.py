"""PC image geometry, source preservation and conservative interpretation."""

import json
from pathlib import Path

import numpy as np
from majsoul.geometry import locate
from majsoul.recognition import Recognizer
from PIL import Image


def test_pc_frame_and_scaled_geometry():
    path = Path(__file__).parent / "data/pc/12.png"
    rgb = np.array(Image.open(path).convert("RGB"))
    full = locate(rgb)
    assert full.profile == "pc"
    assert full.rect == (148, 170, 2352, 1323)
    assert full.box([0, 0, 1600, 900]) == [[148, 170], [2500, 170], [2500, 1493], [148, 1493]]
    small = locate(np.array(Image.fromarray(rgb).resize((1295, 750))))
    assert small.profile == "pc"
    assert max(abs(a / 2 - b) for a, b in zip(full.rect, small.rect, strict=True)) <= 2


def test_partial_or_uncertain_meld_never_completed():
    rec = object.__new__(Recognizer)
    tiles = [
        dict(value="3z", horizontal=i == 0, visible_index=i, local_box=[i * 40, 0, 40, 50])
        for i in range(3)
    ]
    assert rec.meld_groups(tiles, "self")[0]["type"] == "pon"
    assert rec.meld_groups(tiles, "self")[0]["from_seat"] == "unknown"
    assert rec.meld_groups(tiles[:2], "self")[0]["type"] == "unknown"
    tiles[1]["value"] = None
    assert rec.meld_groups(tiles, "self")[0]["type"] == "unknown"


def test_pc_layout_regions_inside_image():
    from importlib.resources import files

    config = json.loads(files("majsoul").joinpath("res/layout-pc.json").read_text())
    for name, (x, y, w, h) in config["regions"].items():
        assert 0 <= x < x + w <= 1 and 0 <= y < y + h <= 1, name
