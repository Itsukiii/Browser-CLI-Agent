"""Real rejected PC crops and visible spatial-order regression."""

import json
from pathlib import Path

import numpy as np
import pytest
from majsoul.geometry import locate, order_tiles, rectify
from majsoul.native import ImageVision
from majsoul.recognition import Recognizer
from PIL import Image

from bca.lite.vision_resources import ResourceSpec

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "plugins/majsoul/res"


@pytest.mark.parametrize("tile_backend", ["maa", "opencv"])
def test_native_diagnosed_pc_crops_and_rejected_highlight(tile_backend):
    # Codex-located real objects, not independent user-approved ground truth.
    cases = [
        ("05", "hand", 10, "8p"),
        ("08", "hand", 11, "8p"),
        ("05", "right", 2, "1s"),
        ("12", "right", 1, "1s"),
        ("01", "hand", 6, None),
    ]
    with ImageVision(ResourceSpec(RES)) as vision:
        rec = Recognizer(RES, vision, tile_backend=tile_backend)
        rec.config = json.loads((RES / "layout-pc.json").read_text(encoding="utf8"))
        for sid, region, index, expected in cases:
            state = json.loads(
                (ROOT / f"docs/evidence/LITE-05/05.1-pc/after/{sid}/state.json").read_text(
                    encoding="utf8"
                )
            )
            collection = (
                state["self"]["hand"]
                if region == "hand"
                else (state["players"][region]["discards"])
            )
            tile = collection["value"][index]
            layout = locate(
                np.array(Image.open(ROOT / f"tests/majsoul/data/pc/{sid}.png").convert("RGB"))
            )
            crop = rectify(layout.image, tile["local_quad"], tile["orientation"], region == "hand")
            label, _, candidates, _ = rec.classify(
                crop, "hand" if region == "hand" else "table_face"
            )
            assert label == expected, (sid, region, candidates[:2])
            if expected:
                assert candidates[0]["preprocessing"] == "gaussian_sigma_1"
                assert candidates[0]["baseline_score"] < 0.68
        # The fallback must not turn a colored back/table into a bird or circles.
        for color in ([40, 110, 65], [200, 170, 100], [20, 20, 20]):
            crop = np.full((72, 52, 3), color, np.uint8)
            assert rec.classify(crop, "table_face")[0] not in ("1s", "8p")
        # Every other class competes at the unchanged threshold in the PC profile.
        for entry in rec.manifest["tiles"]:
            crop = np.array(Image.open(RES / entry["path"]).convert("RGB"))
            assert rec.classify(crop, entry["set"])[0] == entry["code"]
    assert vision.close_report.released


def test_visible_order_clusters_row_not_absolute_rounding_bins():
    tiles = [
        dict(local_box=[x, y, 40, 40], value=value)
        for x, y, value in [(50, 24, "b"), (0, 21, "a"), (0, 65, "c")]
    ]
    assert [t["value"] for t in order_tiles(tiles, "self")] == ["a", "b", "c"]
    assert [t["value"] for t in order_tiles(tiles, "opposite")] == ["c", "b", "a"]
    sideways = [
        dict(local_box=[x, y, 50, 30], value=v)
        for x, y, v in [(100, 200, "a"), (96, 160, "b"), (165, 200, "c")]
    ]
    assert [t["value"] for t in order_tiles(sideways, "right")] == ["a", "b", "c"]


def test_blank_dora_cannot_be_claimed_white_dragon(monkeypatch):
    from majsoul.geometry import region_box

    rec = object.__new__(Recognizer)
    from types import SimpleNamespace

    rec.vision = SimpleNamespace(jobs=0, match_seconds=0.0)
    rec.config = json.loads((RES / "layout-pc.json").read_text(encoding="utf8"))
    rec.layout = locate(np.array(Image.open(ROOT / "tests/majsoul/data/pc/12.png").convert("RGB")))
    rec.boxes = {k: region_box(v) for k, v in rec.config["regions"].items()}
    rec.source_id, rec.observed_at = "synthetic-erased-glyph", "test"
    # Isolate the safety gate: a classifier's blank-face decision is insufficient
    # to distinguish a white tile from a completely erased indicator glyph.
    monkeypatch.setattr(rec, "classify", lambda *a: ("5z", 1.0, [], None))
    result = rec.tiles("dora_indicators")
    assert result["value"]
    assert all(t["value"] is None and t["status"] == "unknown" for t in result["value"])
    assert all("sweep-light" in t["reason"] for t in result["value"])


def test_hand_completeness_needs_geometry_not_just_readable_count():
    from majsoul.geometry import hand_coverage

    tiles = [dict(local_box=[10 + i * 12, 10, 10, 20]) for i in range(13)]
    assert hand_coverage(tiles, 13, [0, 0, 180, 40])["status"] == "valid"
    assert hand_coverage(tiles, 14, [0, 0, 180, 40])["status"] == "unknown"
    assert hand_coverage(tiles[:-1], 12, [0, 0, 180, 40])["status"] == "unknown"
    tiles[5]["local_box"][0] += 6
    assert hand_coverage(tiles, 13, [0, 0, 180, 40])["status"] == "unknown"
    tiles[5]["local_box"][0] -= 6
    tiles[0]["local_box"][1] = 0
    assert hand_coverage(tiles, 13, [0, 0, 180, 40])["status"] == "unknown"
