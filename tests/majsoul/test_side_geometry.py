"""R2-G offline regressions. No browser or game actions."""

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
from majsoul.live_worker import LiveWorker
from majsoul.side_geometry import gradients, refine

from bca.lite.vision_resources import ResourceSpec

ROOT = Path(__file__).resolve().parents[2]
BOX = (432, 234, 224, 270)


def body(x=581, y=274, w=63, h=60):
    return dict(box=[x, y, w, h], quad=[[x, y], [x + w, y], [x + w, y + h], [x, y + h]])


@pytest.mark.parametrize("w,h", [(43, 53), (50, 60), (60, 60), (57, 32)])
def test_no_split_on_blank_or_single_body(w, h):
    image = np.zeros((900, 1600, 3), np.uint8)
    d = body(w=w, h=h)
    assert refine(image, BOX, "left", [d]) == [d]
    cv2.rectangle(image, (581, 274), (581 + w, 274 + h), (232,) * 3, -1)
    result = refine(image, BOX, "left", [d])
    assert len(result) == 1
    if w < 51:
        assert result == [d]


def test_seam_requires_two_faces():
    a = np.zeros((900, 1600, 3), np.uint8)
    for x, y in [(585, 273), (581, 305)]:
        cv2.fillConvexPoly(
            a, np.int32([[x, y], [x + 58, y], [x + 56, y + 29], [x - 4, y + 29]]), (230,) * 3
        )
    d = body()
    original = a.copy()
    result = refine(a, BOX, "left", [d])
    assert len(result) == 2
    assert result[0]["box"][1] < result[1]["box"][1]
    assert all(cv2.isContourConvex(np.float32(t["quad"])) for t in result)
    assert np.array_equal(original, a)
    assert refine(a, BOX, "right", [d]) == [d]
    assert refine(a, BOX, "left", []) == []
    assert all(g.shape == (270, 224) for g in gradients(a, BOX))
    a[301:308, 580:644] = 230
    assert refine(a, BOX, "left", [d]) == [d]


@pytest.mark.parametrize("backend", ["maa", "opencv"])
def test_real_pair_and_stable_repeat(backend):
    worker = LiveWorker(
        ResourceSpec(ROOT / "plugins/majsoul/res"), tile_backend=backend, refine_sides=True
    )
    try:
        data = (ROOT / "tests/majsoul/data/pc/08.png").read_bytes()
        for i in range(2):
            frame = SimpleNamespace(
                frame_id=str(i),
                page_id="pc",
                session_id="pc",
                captured_at=datetime.now(UTC),
                data=data,
            )
            state = worker.fast_scan(frame, ("pc", "pc", 1, 0, 0))[0]
            for seat, expected in [
                ("left", "5z 1m 6z 3m 4m 7m 4s 6s 2m 1s 9m 9m"),
                ("right", "4z 9m 1s 6z 6z 1m 6s 3s 2p"),
            ]:
                tiles = state["players"][seat]["discards"]["value"]
                assert [t["value"] for t in tiles] == expected.split()
                assert all(t["classification_source_frame_id"] == "0" for t in tiles)
            assert worker.vision.native.tasker.clear_cache()
    finally:
        assert worker.close()["released"]
