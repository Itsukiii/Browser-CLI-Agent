"""Normal-table single-image recognition with field-level uncertainty."""

import hashlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .geometry import locate, rectify, region_box, symbol, tile_faces

SEATS = ("self", "right", "opposite", "left")


class Recognizer:
    def __init__(self, resources, vision):
        self.resources = Path(resources)
        self.vision = vision
        self.config = json.loads((self.resources / "layout.json").read_text(encoding="utf-8"))
        self.manifest = json.loads((self.resources / "manifest.json").read_text(encoding="utf-8"))
        for entry in self.manifest["tiles"] + self.manifest["buttons"]:
            path = (self.resources / entry["path"]).resolve()
            if not path.is_relative_to(self.resources.resolve()):
                raise ValueError("resource path escapes bundle")
            if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
                raise ValueError(f"resource checksum mismatch: {entry['path']}")
        self.templates = {}
        for entry in self.manifest["tiles"]:
            image = np.array(Image.open(self.resources / entry["path"]).convert("RGB"))
            self.templates.setdefault(entry["set"], {})[entry["code"]] = symbol(image)[0]

    def field(self, region, value=None, status="unknown", confidence=None, reason=None, **extra):
        return dict(
            value=value,
            status=status,
            confidence=confidence,
            reason=reason,
            source_id=self.source_id,
            observed_at=self.observed_at,
            scene_revision=self.source_id,
            region=region,
            quad=self.layout.box(self.boxes[region]) if region in self.boxes else None,
            **extra,
        )

    def classify(self, crop, group):
        query, occupation = symbol(crop)
        if occupation < 0.014:
            background = np.percentile(crop.reshape(-1, 3), 85, axis=0)
            if float(background.max() - background.min()) > 35:
                return None, 0.0, [], "blank colored surface is not proven white dragon"
            return "5z", 1 - occupation, [], "neutral blank face after physical tile detection"
        templates = self.templates[group]
        distances = sorted(
            (float(np.mean((query.astype(float) - a) ** 2)), code)
            for code, a in templates.items()
            if code != "5z"
        )

        def red_ratio(pixels):
            f = pixels.astype(float)
            ink = np.min(f, axis=2) < 125
            return float(
                ((f[:, :, 0] > f[:, :, 1] * 1.3) & (f[:, :, 0] > f[:, :, 2] * 1.3) & ink).sum()
                / max(1, ink.sum())
            )

        candidates = []
        for _, code in distances:
            result = self.vision.match(query, templates[code], code)
            score = result.best.score if result.best else 0.0
            color_delta = abs(red_ratio(query) - red_ratio(templates[code]))
            candidates.append(
                dict(
                    code=code,
                    score=score,
                    color_delta=color_delta,
                    status=result.status,
                    job_id=result.job_id,
                )
            )
        candidates.sort(key=lambda c: (c["color_delta"] > 0.23, -c["score"]))
        best = candidates[0]
        rivals = [c["score"] for c in candidates[1:] if c["color_delta"] <= 0.23]
        margin = best["score"] - max(rivals, default=0)
        accepted = (
            best["score"] >= self.config["tile_threshold"]
            and margin >= self.config["tile_margin"]
            and best["color_delta"] <= 0.23
        )
        return (
            best["code"] if accepted else None,
            best["score"],
            candidates,
            None if accepted else "low similarity or ambiguous classes",
        )

    def tiles(self, region, seat="self", hand=False):
        detections = tile_faces(self.layout.image, self.boxes[region])
        angle = 0 if hand or region == "dora_indicators" else self.config["directions"][seat]
        result = []
        for d in detections:
            x, y, w, h = d["box"]
            # Dora backs only expose a short white panda band; not a full tile.
            if region == "dora_indicators" and h < self.boxes[region][3] * 0.50:
                continue
            # Hand requires full-height faces, not glyphs from overlays.
            if hand and not (h > 65 and 0.42 < w / h < 0.85):
                continue
            horizontal = (w / h > 1.3) if seat in ("self", "opposite") else (h / w > 1.05)
            angles = [angle]
            if region.startswith("melds."):
                angles = [0, 90, 180, 270]
            elif horizontal and not hand:
                angles = [(angle + 90) % 360, (angle + 270) % 360]
            options = []
            for direction in angles:
                crop = rectify(self.layout.image, d["quad"], direction, hand)
                label, score, candidates, reason = self.classify(
                    crop, "hand" if hand else "table_face"
                )
                options.append((label, score, candidates, reason, direction))
            options.sort(key=lambda o: -o[1])
            label, score, candidates, reason, direction = options[0]
            if (
                len(options) > 1
                and options[1][0] is not None
                and options[1][0] != label
                and options[0][1] - options[1][1] < 0.10
            ):
                label, reason = None, "orientation ambiguity"
            item = self.field(
                region,
                label,
                "valid" if label else "unknown",
                score,
                reason,
                candidates=candidates,
                orientation=direction,
                horizontal=horizontal,
                local_box=d["box"],
                local_quad=d["quad"],
                called_away="unknown",
            )
            item["quad"] = self.layout.points(d["quad"])
            result.append(item)

        def order(v):
            x, y, _, _ = v["local_box"]
            if hand or region == "dora_indicators":
                return (0, x)
            if seat == "self":
                return (round(y / 45), x)
            if seat == "opposite":
                return (-round(y / 35), -x)
            if seat == "left":
                return (-round(x / 45), y)
            return (round(x / 45), -y)

        result.sort(key=order)
        for i, item in enumerate(result):
            item["visible_index"] = i
            if hand:
                gap = (item["local_box"][0] - sum(result[i - 1]["local_box"][::2])) if i else 0
                item["separated"] = gap > 20
        return self.field(
            region,
            result,
            # All detected tiles may be readable while another tile was missed.
            # Do not label a whole river/meld complete from that alone.
            "unknown",
            reason="visible objects only; completeness not established by a single image",
            detection_count=len(result),
        )

    def text(self, region, pattern=None, rotation=0, only_rec=False):
        x, y, w, h = self.boxes[region]
        crop = self.layout.image[y : y + h, x : x + w]
        if rotation:
            crop = np.rot90(crop, rotation // 90).copy()
        crop = cv2.resize(crop, None, fx=2, fy=2)
        result = self.vision.ocr(crop, region, only_rec)
        candidates = [dict(text=c.text, score=c.score, box=list(c.box)) for c in result.candidates]
        text = "".join(c.text or "" for c in result.candidates).replace(" ", "")
        valid = bool(text) and (pattern is None or re.fullmatch(pattern, text) is not None)
        confidence = min((c.score for c in result.candidates), default=None)
        valid = valid and confidence is not None and confidence >= 0.6
        return self.field(
            region,
            text if valid else None,
            "valid" if valid else "unknown",
            confidence,
            None if valid else (result.diagnostic or "OCR absent, ambiguous or format rejected"),
            candidates=candidates,
            candidate_coordinate_space="rotated_roi_pixels_at_2x",
            raw_text=text,
            job_id=result.job_id,
        )

    def actions(self):
        x, y, w, h = self.boxes["actions"]
        roi = self.layout.image[y : y + h, x : x + w]
        found = []
        for entry in self.manifest["buttons"]:
            rgba = np.array(Image.open(self.resources / entry["path"]).convert("RGBA"))
            # Compare the opaque sprite center so variable table background
            # does not dominate transparent padding. No screenshot templates.
            yy, xx = np.where(rgba[:, :, 3] > 245)
            if not len(xx):
                continue
            template = rgba[yy.min() : yy.max() + 1, xx.min() : xx.max() + 1, :3]
            for scale in (0.67, 0.83, 1.0):
                t = cv2.resize(template, None, fx=scale, fy=scale)
                result = self.vision.match(roi, t, entry["id"])
                for c in result.candidates:
                    if c.score < 0.86:
                        continue
                    bx, by, bw, bh = c.box
                    found.append(
                        self.field(
                            "actions",
                            entry["id"],
                            "valid",
                            c.score,
                            local_box=[x + bx, y + by, bw, bh],
                            candidate_quad=self.layout.box([x + bx, y + by, bw, bh]),
                            enabled="unknown",
                            job_id=result.job_id,
                        )
                    )
        unique = []
        for item in sorted(found, key=lambda f: -f["confidence"]):
            bx, by, bw, bh = item["local_box"]
            overlap = next(
                (
                    v
                    for v in unique
                    if abs(v["local_box"][0] - bx) < bw / 2 and abs(v["local_box"][1] - by) < bh / 2
                ),
                None,
            )
            if overlap:
                if overlap["value"] != item["value"]:
                    overlap.update(value=None, status="unknown", reason="button class conflict")
            else:
                unique.append(item)
        return self.field(
            "actions",
            unique,
            "valid" if unique and all(v["status"] == "valid" for v in unique) else "unknown",
            reason=None
            if unique
            else "no supported sprite; absence not proven without PC calibration",
        )

    def recognize(self, rgb, source_id, observed_at=None):
        start = time.perf_counter()
        self.source_id = source_id
        self.observed_at = observed_at or datetime.now(UTC).isoformat()
        self.layout = locate(rgb)
        self.boxes = {k: region_box(v) for k, v in self.config["regions"].items()}
        location_seconds = time.perf_counter() - start
        state = dict(
            schema_version="majsoul-state-1A-v1",
            source=dict(
                id=source_id,
                kind="offline_image",
                width=rgb.shape[1],
                height=rgb.shape[0],
                input_authority=False,
            ),
            observed_at=self.observed_at,
            layout_version=self.config["version"],
            acceptance="awaiting_pc_samples",
            game_rect=self.layout.box([0, 0, 1600, 900]),
            regions={k: self.layout.box(v) for k, v in self.boxes.items()},
        )
        hand = self.tiles("hand", hand=True)
        round_field = self.text("round", r"[東东南西北][一二三四1-4]局")
        scene_valid = len(hand["value"]) >= 3 and round_field["status"] == "valid"
        state["scene"] = self.field(
            "game",
            "normal_table" if scene_valid else None,
            "valid" if scene_valid else "unknown",
            reason="hand and round visual evidence",
        )
        state["match_class"] = self.text("match_class", r".+[之間之间].*[四三]人[東东南]")
        state["round"] = dict(
            name=round_field,
            honba=self.text("honba", r"[0-9]+"),
            dealer=self.field("round", reason="dealer requires reliable seat-wind evidence"),
        )
        state["dora_indicators"] = self.tiles("dora_indicators")
        state["remaining_tiles"] = self.text("remaining_tiles", r"[余餘]?\d{1,2}")
        state["self"] = dict(hand=hand, turn_timer=self.text("turn_timer", r"\d+\+\d+"))
        state["players"] = {}
        for seat in SEATS:
            rotation = self.config["directions"][seat]
            score = self.text("score." + seat, r"-?\d{3,6}", rotation, False)
            winds = self.text("wind." + seat, r"[東东南西北]", rotation, False)
            melds = self.tiles("melds." + seat, seat)
            melds["group_type"] = "unknown"
            melds["from_seat"] = "unknown"
            melds["reason"] = (
                "visible tiles retained; group type/source require "
                "unambiguous grouping and sideways evidence"
            )
            # Inspect potential sticks but do not equate no positive match
            # with a confirmed negative without calibrated PC references.
            rx, ry, rw, rh = self.boxes["riichi." + seat]
            patch = self.layout.image[ry : ry + rh, rx : rx + rw]
            light = float((np.min(patch, axis=2) > 180).mean())
            riichi = self.field(
                "riichi." + seat,
                reason="stick presence/absence not calibrated",
                light_pixel_fraction=light,
            )
            state["players"][seat] = dict(
                score=score,
                wind=winds,
                riichi=riichi,
                discards=self.tiles("discards." + seat, seat),
                melds=melds,
            )
        dealers = [s for s, p in state["players"].items() if p["wind"]["value"] in ("东", "東")]
        if len(dealers) == 1 and all(
            p["wind"]["status"] == "valid" for p in state["players"].values()
        ):
            state["round"]["dealer"] = self.field(
                "round", dealers[0], "valid", reason="four seat wind OCR results"
            )
        state["actions"] = self.actions()
        state["timing_seconds"] = dict(
            total=time.perf_counter() - start,
            locate=location_seconds,
            maa_template=self.vision.match_seconds,
            maa_ocr=self.vision.ocr_seconds,
        )
        state["native_jobs"] = self.vision.jobs
        state["resource_sha256"] = hashlib.sha256(
            (self.resources / "manifest.json").read_bytes()
        ).hexdigest()
        return state
