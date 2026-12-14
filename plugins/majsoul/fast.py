"""Five-domain checks on fresh image pixels; no action authority or hidden state."""

import copy
import json
import time
from datetime import UTC, datetime

import cv2
import numpy as np

from .geometry import Layout, locate, region_box

DOMAINS = ("hand", "discards.self", "discards.right", "discards.opposite", "discards.left")


class FastRecognizer:
    def __init__(self, recognizer):
        self.rec = recognizer
        self.cache = {}
        self.binding = None
        self.last_frame_id = None

    def recognize(self, rgb, frame, binding):
        start = time.perf_counter()
        if frame.frame_id == self.last_frame_id:
            raise ValueError("Fast check requires a new Frame")
        self.last_frame_id = frame.frame_id
        rec = self.rec
        previous = getattr(rec, "layout", None)
        reuse = False
        if (
            previous is not None
            and previous.profile == "pc"
            and previous.original_size == (rgb.shape[1], rgb.shape[0])
        ):
            x, y, w, h = previous.rect
            if y == 0 and h == rgb.shape[0] and x > 0 and x + w < rgb.shape[1]:
                left = np.abs(rgb[:, x].astype(float) - rgb[:, x - 1].astype(float)).mean(axis=1)
                right = np.abs(rgb[:, x + w].astype(float) - rgb[:, x + w - 1].astype(float)).mean(
                    axis=1
                )
                reuse = (left > 3).mean() > 0.65 and (right > 3).mean() > 0.65
            if reuse:
                rec.layout = Layout(
                    cv2.resize(rgb[y : y + h, x : x + w], (1600, 900)),
                    previous.original_size,
                    False,
                    previous.rect,
                    0.85,
                    "pc",
                )
        if not reuse:
            rec.layout = locate(rgb)
        rec.source_id, rec.observed_at = frame.frame_id, frame.captured_at.isoformat()
        name = "layout-pc.json" if rec.layout.profile == "pc" else "layout.json"
        rec.config = json.loads((rec.resources / name).read_text(encoding="utf8"))
        rec.boxes = {k: region_box(v) for k, v in rec.config["regions"].items()}
        key = (binding, tuple(rec.layout.rect), rgb.shape)
        if key != self.binding:
            self.cache.clear()
            self.binding = key
        # Round/HUD pixels guard scene transitions without inventing a business revision.
        x, y, w, h = rec.boxes["round"]
        guard = rec.layout.image[y : y + h, x : x + w].copy()
        previous_guard = self.cache.get("guard")
        if previous_guard is None or not np.array_equal(previous_guard, guard):
            self.cache.clear()
        self.cache["guard"] = guard
        fields, domains = {}, {}
        for name in DOMAINS:
            begin = time.perf_counter()
            x, y, w, h = rec.boxes[name]
            pixels = rec.layout.image[y : y + h, x : x + w]
            prior = self.cache.get(name)
            unchanged = prior is not None and np.array_equal(pixels, prior[0])
            if unchanged:
                field = copy.deepcopy(prior[1])
                classification_id, classified_at = prior[2:]
            else:
                field = rec.tiles(
                    name, name.split(".")[-1] if name != "hand" else "self", name == "hand"
                )
                classification_id, classified_at = frame.frame_id, datetime.now(UTC).isoformat()
                self.cache[name] = (
                    pixels.copy(),
                    copy.deepcopy(field),
                    classification_id,
                    classified_at,
                )
            checked = datetime.now(UTC).isoformat()
            fields[name] = field
            domain = "self.hand" if name == "hand" else f"players.{name.split('.')[1]}.discards"
            domains[domain] = dict(
                capture_frame_id=frame.frame_id,
                captured_at=frame.captured_at.isoformat(),
                checked_at=checked,
                classified_at=classified_at,
                classification_source_frame_id=classification_id,
                source_generation=binding[2],
                classification_age_seconds=(
                    datetime.now(UTC) - datetime.fromisoformat(classified_at)
                ).total_seconds(),
                check_mode="checked_unchanged" if unchanged else "reclassified",
                status=field["status"],
                reason=field["reason"],
                changed=not unchanged,
                published_at=None,
                detected=len(field["value"]),
                unknown=sum(t["value"] is None for t in field["value"]),
                native_ms=0 if unchanged else field["performance"].get("native_ms"),
                rotations=0 if unchanged else field["performance"].get("rotations"),
                retries=0 if unchanged else field["performance"].get("retries"),
                jobs=0 if unchanged else field["performance"]["jobs"],
                check_ms=(time.perf_counter() - begin) * 1000,
            )
        state = dict(
            schema_version="majsoul-fast-v1",
            source=dict(id=frame.frame_id, kind="browser_frame", input_authority=False),
            scene=dict(
                value=None, status="unknown", reason="Fast domains do not establish full scene"
            ),
            self=dict(hand=fields["hand"]),
            players={
                seat: dict(discards=fields["discards." + seat])
                for seat in ("self", "right", "opposite", "left")
            },
            domains=domains,
            game_rect=rec.layout.box([0, 0, 1600, 900]),
        )
        return state, (time.perf_counter() - start) * 1000
