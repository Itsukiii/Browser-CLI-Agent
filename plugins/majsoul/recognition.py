"""Normal-table single-image recognition with field-level uncertainty."""

import hashlib
import json
import re
import time
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from types import MappingProxyType

import cv2
import numpy as np
from PIL import Image

from .candidate_screen import ScreeningBank, red_ratio, screen
from .geometry import hand_coverage, locate, order_tiles, rectify, region_box, symbol, tile_faces
from .melds import infer_meld_groups
from .tile_match import exact

SEATS = ("self", "right", "opposite", "left")


def _unavailable(result):
    return (
        result is None
        or result.job_id is None
        or result.status not in ("MATCHED", "AMBIGUOUS", "NOT_FOUND")
        or (result.best is None) != (result.status == "NOT_FOUND")
        or (result.best is not None and not np.isfinite(result.best.score))
    )


def _split_side_pairs(bodies, faces):
    """Require two separate inset faces before splitting a possible riichi tile."""
    for body in bodies:
        x, y, w, h = body["box"]
        if 54 <= w <= 76 and 56 <= h <= 74:
            inside = []
            for face in faces:
                a, b, u, v = face["box"]
                if (
                    0.78 * w <= u <= w
                    and 24 <= v <= 35
                    and x <= a
                    and y <= b
                    and a + u <= x + w
                    and b + v <= y + h
                ):
                    inside.append(face)
            if len(inside) == 2:
                top, bottom = sorted(inside, key=lambda f: f["box"][1])
                a, b, _, v = top["box"]
                c, d, _, z = bottom["box"]
                if abs(a - c) <= 9 and 1 <= d - b - v <= 8 and v + z >= 0.8 * h:
                    yield top.copy()
                    yield bottom.copy()
                    continue
        yield body


class Recognizer:
    def __init__(
        self, resources, vision, *, backend="matrix", tile_backend="maa", refine_sides=False
    ):
        if tile_backend not in ("maa", "opencv"):
            raise ValueError("unsupported tile backend")
        self.tile_backend = tile_backend
        self.refine_sides = refine_sides
        self.resources = Path(resources)
        self.vision = vision
        self.config = json.loads((self.resources / "layout.json").read_text(encoding="utf-8"))
        self.manifest = json.loads((self.resources / "manifest.json").read_text(encoding="utf-8"))
        groups = {"hand": {}, "table_face": {}}
        for entry in self.manifest["buttons"] + self.manifest["tiles"]:
            path = (self.resources / entry["path"]).resolve()
            if not path.is_relative_to(self.resources.resolve()):
                raise ValueError("resource path escapes bundle")
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError(f"resource checksum mismatch: {entry['path']}")
            if "set" in entry:
                group, code = entry["set"], entry["code"]
                if group not in groups or code in groups[group]:
                    raise ValueError("unknown group or duplicate tile")
                with Image.open(BytesIO(data)) as image:
                    groups[group][code] = symbol(np.array(image.convert("RGB")))[0]
        self.screen_candidates = True
        self.banks = MappingProxyType(
            {
                k: ScreeningBank(self.manifest["asset_version"], k, v, backend)
                for k, v in groups.items()
            }
        )
        self.templates = MappingProxyType({k: b.templates for k, b in self.banks.items()})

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

    def _candidate(self, image, template, code, verified, scores):
        if code not in verified:
            return dict(
                score=max(0.0, scores[code]),
                status="SCREENED",
                job_id=None,
                backend="screen",
                valid=False,
            )
        if self.tile_backend == "opencv":
            return exact(image, template)
        result = self.vision.match(image, template, code)
        if _unavailable(result):
            return None
        return dict(
            score=result.best.score if result.best else 0.0,
            status=result.status,
            job_id=result.job_id,
            backend="maa",
            valid=True,
        )

    def classify(self, crop, group, *, exhaustive=False):
        screening = not exhaustive and self.screen_candidates
        query, occupation = symbol(crop)
        if occupation < 0.014:
            background = np.percentile(crop.reshape(-1, 3), 85, axis=0)
            if float(background.max() - background.min()) > 35 or background.min() < 180:
                return None, 0.0, [], "blank dark/colored surface is not proven white dragon"
            return "5z", 1 - occupation, [], "neutral blank face after physical tile detection"
        bank = self.banks[group]
        templates = bank.templates
        codes = bank.fixed
        if exhaustive:
            bank.counts["exhaustive"] += 1
        query_red = red_ratio(query)
        candidates = []
        padded = cv2.copyMakeBorder(query, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=(245, 245, 245))
        scores = (
            dict(
                bank.rank(
                    padded, query_red, self.config["tile_threshold"], self.config["tile_margin"]
                )
            )
            if screening
            else {}
        )
        ordered = sorted(
            codes,
            key=lambda c: (
                abs(query_red - bank.colors[c]) > 0.23,
                -scores.get(c, 0),
            ),
        )
        verified = set(ordered[:2]) if screening else set(ordered)
        for code in ordered:
            result = self._candidate(padded, templates[code], code, verified, scores)
            if result is None:
                name = "native" if self.tile_backend == "maa" else "opencv"
                return None, 0.0, candidates, f"{name} candidate unavailable"
            candidates.append(
                dict(
                    code=code,
                    color_delta=abs(query_red - bank.colors[code]),
                    screen_score=scores.get(code),
                    **result,
                )
            )
        candidates.sort(key=lambda c: (c["color_delta"] > 0.23, -c["score"]))
        best = candidates[0]
        if screening and bank.disagrees(padded, candidates):
            # Resolve discrepant peaks with the selected exhaustive competition.
            return self.classify(crop, group, exhaustive=True)
        rivals = [c["score"] for c in candidates[1:] if c["color_delta"] <= 0.23]
        margin = best["score"] - max(rivals, default=0)
        accepted = (
            best["valid"]
            and best["score"] >= self.config["tile_threshold"]
            and margin >= self.config["tile_margin"]
            and best["color_delta"] <= 0.23
        )
        # The PC raster loses fine bird/circle strokes at table scale. Retry only
        # these diagnosed classes, with all competitors and unchanged thresholds.
        # Baseline agreement and a strong original margin prevent class fishing.
        if (
            not accepted
            and self.config["version"].startswith("pc-")
            and best["code"] in ("1s", "8p")
            and best["score"] >= 0.50
            and margin >= 0.15
            and best["color_delta"] <= 0.23
        ):
            smooth = cv2.GaussianBlur(query, (0, 0), 1.0)
            padded = cv2.copyMakeBorder(
                smooth, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=(245, 245, 245)
            )
            retry = []
            blurred = {
                c["code"]: cv2.GaussianBlur(templates[c["code"]], (0, 0), 1.0) for c in candidates
            }
            scores = dict(screen(padded, blurred)) if screening else {}
            ordered = sorted(
                candidates, key=lambda c: (c["color_delta"] > 0.23, -scores.get(c["code"], 0))
            )
            verified = {c["code"] for c in ordered[:2]} if screening else set(blurred)
            for original in ordered:
                code = original["code"]
                match = self._candidate(padded, blurred[code], code, verified, scores)
                if match is None:
                    name = "native" if self.tile_backend == "maa" else "opencv"
                    return None, 0.0, candidates, f"{name} retry unavailable"
                retry.append(
                    dict(
                        code=code,
                        color_delta=original["color_delta"],
                        preprocessing="gaussian_sigma_1",
                        baseline_score=original["score"],
                        baseline_job_id=original["job_id"],
                        screen_score=scores.get(code),
                        **match,
                    )
                )
            retry.sort(key=lambda c: (c["color_delta"] > 0.23, -c["score"]))
            winner = retry[0]
            if screening and any(
                c["valid"] and abs(c["score"] - max(0.0, c["screen_score"])) > 0.003 for c in retry
            ):
                return self.classify(crop, group, exhaustive=True)
            gap = winner["score"] - max(
                (c["score"] for c in retry[1:] if c["color_delta"] <= 0.23), default=0
            )
            if (
                winner["valid"]
                and winner["code"] == best["code"]
                and winner["score"] >= self.config["tile_threshold"]
                and gap >= self.config["tile_margin"]
            ):
                best, candidates, accepted = winner, retry, True
            else:
                # Preserve rejected second-pass evidence as well as the baseline.
                for original in candidates:
                    original["retry"] = next(c for c in retry if c["code"] == original["code"])
        return (
            best["code"] if accepted else None,
            best["score"],
            candidates,
            None if accepted else "low similarity or ambiguous classes",
        )

    def tiles(self, region, seat="self", hand=False, *, river=None):
        domain_start = time.perf_counter()
        rotations = retries = 0
        domain_jobs = self.vision.jobs
        domain_native = self.vision.match_seconds
        detections = tile_faces(self.layout.image, self.boxes[region])
        if self.layout.profile == "pc":
            # A brighter inset can exclude
            # grey 3D thickness from the perspective warp without dropping tiles
            # whose lit face is too fragmented for the second segmentation.
            faces = tile_faces(self.layout.image, self.boxes[region], brightness=190)
            if (
                region in ("discards.left", "discards.right")
                and self.layout.rect[3] < 900
                and any(56 <= d["box"][3] <= 74 for d in detections)
            ):
                inset = tile_faces(self.layout.image, self.boxes[region], brightness=165)
                detections = list(_split_side_pairs(detections, inset))
            for body in detections:
                x, y, w, h = body["box"]
                matches = []
                for face in faces:
                    fx, fy, fw, fh = face["box"]
                    overlap = max(0, min(x + w, fx + fw) - max(x, fx)) * max(
                        0, min(y + h, fy + fh) - max(y, fy)
                    )
                    if overlap / (fw * fh) > 0.9 and fw * fh / (w * h) > 0.45:
                        matches.append(face)
                if len(matches) == 1:
                    body["quad"] = matches[0]["quad"]
            if getattr(self, "refine_sides", False) and region in (
                "discards.left",
                "discards.right",
            ):
                from .side_geometry import refine

                detections = refine(self.layout.image, self.boxes[region], seat, detections)
        angle = 0 if hand or region == "dora_indicators" else self.config["directions"][seat]
        result = []
        visible = []
        for d in detections:
            x, y, w, h = d["box"]
            # Dora backs only expose a short white panda band; not a full tile.
            if region == "dora_indicators" and h < self.boxes[region][3] * 0.50:
                continue
            # Hand requires full-height faces, not glyphs from overlays.
            if hand and not (h > 65 and 0.42 < w / h < 0.85):
                continue
            if self.layout.profile == "pc" and region.startswith("discards."):
                if not (30 < w < 90 and 24 < h < 78 and 1000 < w * h < 4900):
                    continue
                if seat == "self" and h < 40:
                    continue
            horizontal = (w / h > 1.3) if seat in ("self", "opposite") else (h / w > 0.8)
            # A sideways tile in a perspective side row can be slightly
            # wider than tall. Ordinary faces are substantially wider.
            if (
                region == "discards.left"
                and self.layout.profile == "pc"
                and 40 <= w <= 51
                and 35 <= h <= 45
                and h / w >= 0.75
            ):
                horizontal = True
            visible.append(dict(local_box=d["box"], local_quad=d["quad"], horizontal=horizontal))
        if river is not None:
            visible = order_tiles(visible, seat, linear=hand)
            river.prepare(visible, self.layout.image)
        for index, d in enumerate(visible):
            horizontal = d["horizontal"]
            if river is not None and (cached := river.reuse(index)) is not None:
                cached.update(d, quad=self.layout.points(d["local_quad"]))
                result.append(cached)
                continue
            before = self.vision.jobs
            started = time.perf_counter()
            angles = [angle]
            if region.startswith("melds."):
                angles = [0, 90, 180, 270]
            elif horizontal and not hand:
                angles = [(angle + 90) % 360, (angle + 270) % 360]
            rotations += len(angles) - 1
            options = []
            for direction in angles:
                crop = rectify(self.layout.image, d["local_quad"], direction, hand)
                label, score, candidates, reason = self.classify(
                    crop, "hand" if hand else "table_face"
                )
                retries += int(any("retry" in c or "preprocessing" in c for c in candidates))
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
            if region == "dora_indicators" and label == "5z":
                label, reason = (
                    None,
                    (
                        "blank indicator face: white dragon and sweep-light erasure "
                        "cannot be distinguished from this single frame"
                    ),
                )
            if region == "dora_indicators" and label is None and reason is None:
                reason = "indicator body detected; glyph obscured or ambiguous"
            item = self.field(
                region,
                label,
                "valid" if label else "unknown",
                score,
                reason,
                candidates=candidates,
                orientation=direction,
                horizontal=horizontal,
                local_box=d["local_box"],
                local_quad=d["local_quad"],
                called_away="unknown",
            )
            item["quad"] = self.layout.points(d["local_quad"])
            if river is not None:
                river.record(index, item, self.vision.jobs - before, time.perf_counter() - started)
            result.append(item)

        if river is None:
            result = order_tiles(result, seat, linear=hand or region == "dora_indicators")
        for i, item in enumerate(result):
            item["visible_index"] = i
            if hand:
                gap = (item["local_box"][0] - sum(result[i - 1]["local_box"][::2])) if i else 0
                item["separated"] = gap > 20
        completeness = dict(
            status="unknown",
            scope="current visible collection; never disappeared history",
            reason="no independent proof that detector found every visible face",
        )
        if hand and self.layout.profile == "pc":
            completeness = hand_coverage(result, len(detections), self.boxes[region])
        valid = completeness["status"] == "valid" and all(t["status"] == "valid" for t in result)
        return self.field(
            region,
            result,
            "valid" if valid else "unknown",
            reason=completeness["reason"] if valid else "unreadable objects or unproven coverage",
            detection_count=len(result),
            performance=dict(
                rotations=rotations,
                retries=retries,
                jobs=self.vision.jobs - domain_jobs,
                native_ms=(self.vision.match_seconds - domain_native) * 1000,
                total_ms=(time.perf_counter() - domain_start) * 1000,
            ),
            completeness=completeness,
            ordering=dict(
                scope="visible spatial order, not reconstructed turn history",
                seat=seat,
                method="seat-relative row clustering",
                called_away="unknown",
            ),
        )

    def text(self, region, pattern=None, rotation=0, only_rec=False):
        x, y, w, h = self.boxes[region]
        crop = self.layout.image[y : y + h, x : x + w]
        if rotation:
            crop = np.rot90(crop, rotation // 90).copy()
        scale = (4 if region == "round" else 3) if self.layout.profile == "pc" else 2
        if region == "turn_timer":
            scale = 2
        crop = cv2.resize(crop, None, fx=scale, fy=scale)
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
            candidate_coordinate_space=f"rotated_roi_pixels_at_{scale}x",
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
            masked = self.layout.profile == "pc"
            if masked:
                template = rgba[:, :, :3].copy()
                template[rgba[:, :, 3] < 245] = [0, 255, 0]
            for scale in (1.0,) if masked else (0.67, 0.83, 1.0):
                t = cv2.resize(template, None, fx=scale, fy=scale)
                if t.shape[0] > h or t.shape[1] > w:
                    continue
                result = self.vision.match(roi, t, entry["id"], green_mask=masked)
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
        layout_file = "layout-pc.json" if self.layout.profile == "pc" else "layout.json"
        self.config = json.loads((self.resources / layout_file).read_text(encoding="utf-8"))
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
            acceptance="awaiting_user_review"
            if self.layout.profile == "pc"
            else "android_preparation",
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
        state["match_class"] = self.text(
            "match_class", r"(?:.+[之間之间].*[四三]人[東东南]|友人[场場].*[四三]人.*)"
        )
        state["round"] = dict(
            name=round_field,
            honba=self.text("honba", r"[0-9]+"),
            dealer=self.field("round", reason="dealer requires reliable seat-wind evidence"),
        )
        state["dora_indicators"] = self.tiles("dora_indicators")
        state["remaining_tiles"] = self.text("remaining_tiles", r"[余餘]?\d{1,2}")
        timer = self.text("turn_timer", r"\d+(?:\+\d+)?")
        if timer["status"] == "valid":
            parts = timer["value"].split("+")
            timer["parts"] = (
                {"main": int(parts[0]), "reserve": int(parts[1])}
                if len(parts) == 2
                else {"main": None, "reserve": None}
            )
            timer["display_mode"] = "two_part" if len(parts) == 2 else "single_visible_number"
        state["self"] = dict(hand=hand, turn_timer=timer)
        state["players"] = {}
        for seat in SEATS:
            rotation = self.config["directions"][seat]
            score = self.text("score." + seat, r"-?\d{3,6}", rotation, False)
            winds = self.text("wind." + seat, r"[東东南西北]", rotation, False)
            melds = self.tiles("melds." + seat, seat)
            melds["groups"] = self.meld_groups(melds["value"], seat)
            for group in melds["groups"]:
                members = [t for t in melds["value"] if t["visible_index"] in group["tile_indices"]]
                points = [p for t in members for p in t["quad"]]
                x0, y0 = min(p[0] for p in points), min(p[1] for p in points)
                x1, y1 = max(p[0] for p in points), max(p[1] for p in points)
                group.update(
                    quad=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
                    source_id=self.source_id,
                    observed_at=self.observed_at,
                    value=group["type"] + "/" + group["from_seat"],
                    type_status="valid" if group["type"] != "unknown" else "unknown",
                    completeness=dict(
                        status="valid" if group["type"] != "unknown" else "unknown",
                        scope="this visible group only, not whole seat meld area",
                    ),
                )
            kinds = {g["type"] for g in melds["groups"]}
            sources = {g["from_seat"] for g in melds["groups"]}
            melds["group_type"] = next(iter(kinds)) if len(kinds) == 1 else "unknown"
            melds["from_seat"] = next(iter(sources)) if len(sources) == 1 else "unknown"
            melds["reason"] = "per-group evidence below; whole area completeness unproven"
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
            if self.layout.profile == "pc" and seat == "self":
                riichi = self.self_riichi(patch)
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
        if self.layout.profile == "pc" and not all(
            p["wind"]["status"] == "valid" and p["score"]["status"] == "valid"
            for p in state["players"].values()
        ):
            state["scene"].update(
                value=None,
                status="unknown",
                reason="normal table not established; HUD obscured or unreadable",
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

    def self_riichi(self, patch):
        metadata = json.loads((self.resources / "hud.json").read_text(encoding="utf-8"))
        matches = []
        for entry in metadata["entries"]:
            path = self.resources / entry["path"]
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError("HUD template checksum mismatch")
            result = self.vision.match(
                patch, np.array(Image.open(path).convert("RGB")), entry["path"]
            )
            matches.append(
                {
                    "value": entry["value"],
                    "score": result.best.score if result.best else 0,
                    "job_id": result.job_id,
                    "template": entry["path"],
                }
            )
        accepted = [m for m in matches if m["score"] >= 0.95]
        values = {m["value"] for m in accepted}
        valid = len(values) == 1
        return self.field(
            "riichi.self",
            next(iter(values)) if valid else None,
            "valid" if valid else "unknown",
            max(m["score"] for m in matches),
            "calibrated self HUD glasses/empty appearance only; not deposit counter",
            candidates=matches,
        )

    def meld_groups(self, tiles, seat):
        return infer_meld_groups(tiles, seat, source_convention_verified=True)
