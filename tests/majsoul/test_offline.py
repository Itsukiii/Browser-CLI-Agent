"""Offline contracts and real pinned Maa checks; no browser or click authority."""

import hashlib
import json
from importlib.resources import files

import numpy as np
import pytest
from majsoul.cli import fields, main
from majsoul.geometry import Layout, locate, symbol
from majsoul.native import ImageVision
from majsoul.recognition import Recognizer
from PIL import Image

from bca.lite.vision_resources import ResourceSpec

ROOT = files("majsoul").joinpath("res")


def test_resource_integrity():
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    expected = {f"{n}{s}" for s in "mps" for n in range(10)} | {f"{n}z" for n in range(1, 8)}
    for group in ("hand", "table_face"):
        assert {e["code"] for e in manifest["tiles"] if e["set"] == group} == expected
    entries = manifest["tiles"] + manifest["buttons"]
    digits = json.loads((ROOT / "digits.json").read_text(encoding="utf-8"))["glyphs"]
    assert {e["character"] for e in digits} == set("0123456789+")
    assert len(manifest["buttons"]) == 13
    for entry in entries + digits:
        path = ROOT / entry["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
        with Image.open(path) as image:
            assert image.size == (entry["width"], entry["height"])


def test_geometry_boundaries_and_blank_rejection():
    layout = Layout(np.zeros((900, 1600, 3), np.uint8), (900, 1800), True, (100, 0, 1600, 900), 1)
    assert layout.box([0, 0, 1600, 900]) == [[900, 100], [900, 1700], [0, 1700], [0, 100]]
    with pytest.raises(ValueError, match="blank"):
        locate(np.zeros((900, 1600, 3), np.uint8))


def test_no_overwrite_or_implicit_model(tmp_path):
    assert main(["--image", "absent.png", "--output", str(tmp_path), "--model", "missing"]) == 2
    marker = tmp_path / "keep"
    marker.write_text("preserve")
    assert main(["--image", "absent.png", "--output", str(tmp_path)]) == 2
    assert marker.read_text() == "preserve"


def test_native_all_classes_and_no_model():
    # Same-asset self matches prove mapping/runtime, NOT screenshot accuracy.
    with ImageVision(ResourceSpec(ROOT)) as vision:
        rec = Recognizer(ROOT, vision)
        for entry in rec.manifest["tiles"]:
            rgb = np.array(Image.open(ROOT / entry["path"]).convert("RGB"))
            label, _, candidates, _ = rec.classify(rgb, entry["set"])
            assert label == entry["code"], (entry, candidates[:2])
        blank = np.full((72, 52, 3), [200, 170, 100], np.uint8)
        assert rec.classify(blank, "table_face")[0] is None
        query = symbol(np.array(Image.open(ROOT / "image/hand/1m.png").convert("RGB")))[0]
        assert vision.ocr(query, "missing-model").status != "MATCHED"
        assert vision.native.controller is None
    assert vision.close_report.released


def test_field_walk_keeps_unknown_children():
    field = {"value": None, "status": "unknown", "source_id": "image"}
    assert list(fields({"self": {"hand": field}})) == [(".self.hand", field)]
