"""Five-domain checks on fresh image pixels; no action authority or hidden state."""

import copy
import json
import time
from datetime import UTC, datetime

import cv2
import numpy as np

from .geometry import Layout, locate, rectify, region_box

DOMAINS = ("hand", "discards.self", "discards.right", "discards.opposite", "discards.left")


class RiverCheck:
    """One seat, one frame. Cache classification pixels, never drift with the animation."""

    def __init__(self, previous, reason=None):
        self.old = previous or []
        self.entries = []
        self.reason = reason
        self.saved = self.reused = self.revoked = self.appended = 0
        self.prefix = 0
        self.append_ms = 0.0
        self.failed = False

    def prepare(self, visible, image):
        self.faces = []
        for d in visible:
            q = np.asarray(d["local_quad"], np.float32)
            x, y, w, h = cv2.boundingRect(q)
            patch = image[y : y + h, x : x + w]
            self.faces.append((q - [x, y], patch))
        # Index association is safe only up to the first broken spatial anchor.
        # A translated row is fine if its individual glyphs still correspond.
        for i, (d, entry) in enumerate(zip(visible, self.old, strict=False)):
            t, shape, ref, _ = entry
            q, patch = self.faces[i]
            x, y, w, h = d["local_box"]
            a, b, u, v = t["local_box"]
            moved = abs(x - a) > 6 or abs(y - b) > 6
            if moved and not (np.array_equal(shape, q) and np.array_equal(ref, patch)):
                self.reason = "order_or_geometry"
                break
            if abs(w - u) > 8 or abs(h - v) > 8 or d["horizontal"] != t["horizontal"]:
                self.reason = "orientation_or_shape"
                break
            self.prefix += 1
        if self.prefix == len(visible) < len(self.old):
            if len(self.old) == len(visible) + 1:
                # A lost contour is not a call. Check the previous slot for
                # remaining face pixels before reporting a visible withdrawal.
                x, y, w, h = self.old[-1][0]["local_box"]
                slot = image[y : y + h, x : x + w]
                if (slot.min(axis=2) > 145).mean() > 0.25:
                    self.reason = "tail_still_visible"
                else:
                    self.revoked = 1
            else:
                self.reason = "multiple_missing"
                self.prefix = 0
        if self.prefix == len(self.old) and not self.reason:
            self.appended = len(visible) - self.prefix

    def reuse(self, i):
        if i >= self.prefix:
            return None
        t, shape, ref, jobs = self.old[i]
        q, patch = self.faces[i]
        if not np.array_equal(q, shape) or patch.shape != ref.shape:
            return None
        delta = cv2.absdiff(ref, patch)
        # Reject local occlusion and changed strokes even when the box is identical.
        if delta.max() > 12 or delta.mean() > 1:
            return None
        # A marginal decision is sensitive even to faint changes near a threshold.
        if delta.any() and (0.64 <= t["confidence"] <= 0.72 or t["horizontal"]):
            return None
        if t["reason"] and "native" in t["reason"]:
            return None
        self.entries.append(self.old[i])
        self.reused += 1
        self.saved += jobs
        return copy.deepcopy(t)

    def record(self, i, t, jobs, elapsed=0):
        if self.appended and i >= self.prefix:
            self.append_ms += elapsed * 1000
        q, patch = self.faces[i]
        t.update(
            classified_at=datetime.now(UTC).isoformat(),
            classification_source_frame_id=t["source_id"],
        )
        self.failed |= bool(t["reason"] and "native" in t["reason"])
        self.entries.append((copy.deepcopy(t), q, patch.copy(), jobs))

    def metrics(self):
        new = len(self.entries) - self.reused
        if self.reason or self.failed:
            mode = "resync"
        elif self.revoked:
            mode = "tail_removed"
        elif self.appended:
            mode = "appended_classified"
        elif new:
            mode = "local_recheck"
        else:
            mode = "stable_prefix_checked"
        return dict(
            check_mode=mode,
            reused_tiles=self.reused,
            newly_classified_tiles=new,
            appended_tiles=self.appended,
            append_ms=self.append_ms,
            revoked_tail_tiles=self.revoked,
            native_jobs_saved=self.saved,
            resync_reason="native" if self.failed else self.reason,
        )


class HandCheck:
    """Match only the same slot, same geometry and bit-identical classifier input."""

    def __init__(self, previous):
        self.old = previous or []
        self.entries = []
        self.saved = self.reused = 0
        self.failed = False

    def prepare(self, visible, image):
        self.visible = visible
        self.image = image

    def reuse(self, i):
        d = self.visible[i]
        if i >= len(self.old):
            return None
        item, crop, jobs = self.old[i]
        if (
            item["local_quad"] != d["local_quad"]
            or item["local_box"] != d["local_box"]
            or item["status"] != "valid"
        ):
            return None
        if not np.array_equal(crop, rectify(self.image, d["local_quad"], 0, True)):
            return None
        self.entries.append(self.old[i])
        self.reused += 1
        self.saved += jobs
        return copy.deepcopy(item)

    def record(self, i, t, jobs, elapsed):
        t.update(
            classified_at=datetime.now(UTC).isoformat(),
            classification_source_frame_id=t["source_id"],
        )
        self.failed |= bool(t["reason"] and "native" in t["reason"])
        self.entries.append((copy.deepcopy(t), rectify(self.image, t["local_quad"], 0, True), jobs))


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
        if self.binding and self.binding[0] == binding and frame.captured_at < self.last_at:
            raise ValueError("late Frame")
        self.last_frame_id = frame.frame_id
        self.last_at = frame.captured_at
        try:
            return self._scan(rgb, frame, binding, start)
        except BaseException:
            self.cache.clear()
            raise

    def _scan(self, rgb, frame, binding, start):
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
        reason = None
        if key != self.binding or "guard" not in self.cache:
            reason = "initial_or_binding"
        elif (frame.captured_at - self.cache["at"]).total_seconds() > 6:
            reason = "frame_gap"
        self.binding = key
        guards = []
        for region in ("round", "honba"):
            x, y, w, h = rec.boxes[region]
            guards.append(cv2.cvtColor(rec.layout.image[y : y + h, x : x + w], cv2.COLOR_RGB2GRAY))
        if not reason:
            for old, current in zip(self.cache["guard"], guards, strict=True):
                diff = cv2.absdiff(old, current)
                if diff.mean() > 4 or (diff > 30).mean() > 0.005:
                    reason = "round_or_scene"
        if guards[0].std() < 24:
            reason = "uncertain_scene"
        if reason:
            self.cache.clear()
            self.cache["guard"] = guards
        self.cache["at"] = frame.captured_at
        fields, domains = {}, {}
        for name in DOMAINS:
            begin = time.perf_counter()
            x, y, w, h = rec.boxes[name]
            pixels = rec.layout.image[y : y + h, x : x + w]
            prior = self.cache.get(name)
            river = None
            hand_check = None
            if name != "hand" and rec.layout.profile == "pc":
                river = RiverCheck(prior, reason)
            unchanged = river is None and prior is not None and np.array_equal(pixels, prior[0])
            if unchanged:
                field = copy.deepcopy(prior[1])
                classification_id, classified_at = prior[2:]
            elif river is not None:
                field = rec.tiles(name, name.split(".")[1], river=river)
                self.cache[name] = (
                    None if river.failed or reason == "uncertain_scene" else river.entries
                )
                classification_id = classified_at = None
            else:
                if name == "hand" and rec.layout.profile == "pc":
                    hand_check = HandCheck(self.cache.get("slots"))
                    field = rec.tiles(name, "self", True, river=hand_check)
                    self.cache["slots"] = (
                        None
                        if hand_check.failed or reason == "uncertain_scene"
                        else hand_check.entries
                    )
                else:
                    field = rec.tiles(
                        name, name.split(".")[-1] if name != "hand" else "self", name == "hand"
                    )
                classification_id, classified_at = frame.frame_id, datetime.now(UTC).isoformat()
                if hand_check and field["value"]:
                    oldest = min(field["value"], key=lambda t: t["classified_at"])
                    classification_id, classified_at = (
                        oldest["classification_source_frame_id"],
                        oldest["classified_at"],
                    )
                for t in field["value"] if not hand_check else []:
                    t.update(
                        classification_source_frame_id=classification_id,
                        classified_at=classified_at,
                    )
                self.cache[name] = (
                    pixels.copy(),
                    copy.deepcopy(field),
                    classification_id,
                    classified_at,
                )
                if hand_check and hand_check.failed:
                    self.cache.pop(name, None)
            checked = datetime.now(UTC).isoformat()
            for t in field["value"]:
                t.update(capture_frame_id=frame.frame_id, checked_at=checked)
            if river is not None and field["value"]:
                oldest = min(field["value"], key=lambda t: t["classified_at"])
                classified_at = oldest["classified_at"]
                classification_id = oldest["classification_source_frame_id"]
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
                ).total_seconds()
                if classified_at
                else None,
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
            if name == "hand":
                reused = (
                    len(field["value"]) if unchanged else hand_check.reused if hand_check else 0
                )
                domains[domain].update(
                    reused_tiles=reused,
                    newly_classified_tiles=len(field["value"]) - reused,
                    native_jobs_saved=hand_check.saved if hand_check else 0,
                )
                if hand_check and reused:
                    domains[domain]["check_mode"] = "hand_slots_checked"
            if river is not None:
                domains[domain].update(river.metrics())
                domains[domain]["changed"] = bool(
                    river.revoked or river.reason or river.reused != len(field["value"])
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
