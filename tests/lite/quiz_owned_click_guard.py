"""Pinned evidence and live geometry admission for the owned Quiz experiment only."""

import hashlib
import json
import math
import time
from pathlib import Path

from bca.lite.vision_types import VisionError

MANIFEST_SHA256 = "146f584b6aad068f23f7d885da3d6addecbfb38c9d5d05f7c76b24aedeba1076"
PROFILES = {
    (2, True): ((1920, 1280), (1920, 1280), (960, 640), 2, 1),
    (2, False): ((1080, 720), (1920, 1280), (960, 640), 2, 1),
    (80, False): ((843, 720), (2873, 2454), (2394, 2046), 1.2, 0.8),
}
NEGATIVES = {
    "disabled",
    "no_selection",
    "round_changed",
    "roi_duplicate",
    "overlay",
    "shift",
    "wrong_identity",
}
SCENARIOS = {
    (f"normal_{letter}", step)
    for letter in "ABCD"
    for step in ("pre_select", "post_select", "pre_confirm")
} | {(label, "pre_confirm") for label in NEGATIVES | {"off_roi_duplicate"}}


def require(condition, message):
    if not condition:
        raise VisionError(message)


def validate_report(name, data, load_row):
    configs = (
        [(2, True), (2, False), (1, True), (1.5, True)]
        if name == "matrix"
        else [(80, True), (80, False)]
    )
    rows = data["rows"]
    require(type(rows) is list and len(rows) == len(configs) * 20, "incomplete evidence")
    require(
        data["preexisting_targets_preserved"] is True and data["owned_targets_remaining"] == [],
        "target cleanup evidence",
    )
    cleanup = data["cleanup"]
    require(
        type(cleanup["pending"]) is int
        and cleanup["pending"] == 0
        and cleanup["reader"] is False
        and cleanup["connected"] is False,
        "CDP cleanup evidence",
    )
    require(len(data["closes"]) == len(configs), "missing native close")
    require(
        all(
            c["released"] is True
            and c["errors"] == []
            and c["stop_status"] == "succeeded"
            and c["destroyed"] == ["tasker", "controller", "resource"]
            for c in data["closes"]
        ),
        "native close failed",
    )
    frames = set()
    bindings = {}
    coverage = {c: set() for c in configs}
    admitted = excluded = 0
    sizes = {
        (2, True): [1920, 1280],
        (2, False): [1080, 720],
        (1, True): [960, 640],
        (1.5, True): [1440, 960],
        (80, True): [2873, 2454],
        (80, False): [843, 720],
    }
    for i, row in enumerate(rows):
        require(type(row["index"]) is int and row["index"] == i, "row index")
        require(
            type(row["raw"]) is bool and type(row["dpr"]) in (int, float), "configuration types"
        )
        config = (row["dpr"], row["raw"])
        require(config in coverage, "unrecognized evidence configuration")
        pair = (row["label"], row["step"])
        require(pair in SCENARIOS and pair not in coverage[config], "scenario coverage")
        coverage[config].add(pair)
        raw = load_row(i)
        require(raw["row"] == row, "report/raw row mismatch")
        batch = raw["batch"]
        require(batch["size"] == sizes[config], "evidence size mismatch")
        frame = batch["frame_id"]
        require(type(frame) is str and bool(frame) and frame not in frames, "reused frame")
        frames.add(frame)
        require(
            row["result"]["frame_id"] == frame and row["result"]["step"] == row["step"],
            "source association",
        )
        binding = batch["binding"]
        require(
            len(binding) == 3
            and all(type(x) is str and x for x in binding[:2])
            and type(binding[2]) is int,
            "invalid evidence target binding",
        )
        require(bindings.setdefault(config, binding) == binding, "evidence target drift")
        if name == "zoom80" and row["raw"] is True:
            excluded += 1
            continue  # Archived, hash-checked, explicitly NOT an admission configuration.
        require(
            batch["source_current"] is True and batch["expired"] is False, "stale evidence source"
        )
        require(
            type(row["elapsed"]) in (int, float)
            and math.isfinite(row["elapsed"])
            and 0 <= row["elapsed"] <= 2
            and row["passed"] is True,
            "invalid evidence timing/outcome",
        )
        negative = row["label"] in NEGATIVES
        require(row["negative"] is negative, "scenario polarity")
        state, snapshot = row["result"]["state"], row["result"]["snapshot"]
        require(
            len(batch["results"])
            == {"pre_select": 59, "post_select": 9, "pre_confirm": 12}[row["step"]],
            "plan count",
        )
        if negative:
            require(
                state["status"] in ("NOT_FOUND", "AMBIGUOUS")
                and state["targets"] == []
                and snapshot is None
                and state["diagnostic"] not in (None, "stale_action_frame"),
                "unsafe negative evidence",
            )
        else:
            oracle = row["oracle"]
            require(
                state["status"] == "MATCHED" and row["correct"] is True and snapshot is not None,
                "invalid positive evidence",
            )
            require(
                snapshot["round_mark"] == oracle["round"] == state["interaction_revision"]
                and snapshot["selected"] == "ABCD"[oracle["selected"]],
                "wrong round/selection",
            )
            if row["step"] == "pre_select":
                require(
                    snapshot["question"] == oracle["question"]
                    and snapshot["options"] == oracle["options"],
                    "wrong digits",
                )
            require(
                snapshot["score"]
                == (int(oracle["score"]) if row["step"] == "pre_confirm" else None),
                "wrong score contract",
            )
            targets = state["targets"]
            expected = {
                "pre_select": {"option_" + c for c in "ABCD"},
                "post_select": set(),
                "pre_confirm": {"confirm"},
            }[row["step"]]
            require(
                len(targets) == len(expected) and {t["key"] for t in targets} == expected,
                "wrong targets",
            )
            for target in targets:
                matches = [r for r in batch["results"] if r["request_key"] == target["request_key"]]
                require(
                    type(target["candidate_index"]) is int
                    and target["candidate_index"] == 0
                    and len(matches) == 1
                    and matches[0]["status"] == "MATCHED"
                    and len(matches[0]["candidates"]) == 1,
                    "nonunique native target",
                )
        admitted += 1
    require(
        all(pairs == SCENARIOS for pairs in coverage.values()), "missing configuration scenarios"
    )
    return dict(admitted=admitted, excluded=excluded)


def evidence_gate(root, enabled):
    require(enabled == "1", "explicit owned-click flag required")
    manifest_path = Path(__file__).with_name("owned_click_evidence.json")
    payload = manifest_path.read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(payload).hexdigest() == MANIFEST_SHA256, "manifest hash mismatch")
    manifest = json.loads(payload)
    for name, expected in manifest.items():
        contents = (root / name).read_bytes()
        if name.endswith(".json"):
            contents = contents.replace(b"\r\n", b"\n")
        require(hashlib.sha256(contents).hexdigest() == expected, "evidence hash mismatch: " + name)
    report = dict(
        manifest_sha256=MANIFEST_SHA256,
        files=len(manifest),
        configurations=[list(c) for c in PROFILES],
        groups={},
    )
    for name in ("matrix", "zoom80"):
        data = json.loads((root / name / "report.json").read_text(encoding="utf-8"))
        report["groups"][name] = validate_report(
            name,
            data,
            lambda i, name=name: json.loads(
                (root / name / f"{i:04}.json").read_text(encoding="utf-8")
            ),
        )
    return report


def check_capture(batch, config, target, binding, document_url, now=None):
    require(config in PROFILES and type(config[1]) is bool, "unapproved click configuration")
    image_size, raw_size, viewport, dpr, zoom = PROFILES[config]
    capture = batch.capture
    ref, frame = capture.source_ref, capture.source_ref.frame
    geometry = ref.geometry
    require(
        (capture.width, capture.height) == image_size and (frame.width, frame.height) == raw_size,
        "unapproved image dimensions",
    )
    require(
        capture.binding == binding
        and binding[0] == target
        and frame.page_id == target
        and frame.session_id == binding[1],
        "target identity mismatch",
    )
    require(geometry.document[0] == document_url, "unexpected owned document")
    require(
        (geometry.width, geometry.height) == viewport
        and math.isclose(geometry.dpr, dpr, abs_tol=1e-6)
        and math.isclose(geometry.zoom, zoom, abs_tol=1e-6),
        "unapproved viewport/DPR/zoom",
    )
    v = frame.viewport
    require(
        (v.width, v.height) == viewport
        and (v.capture_width, v.capture_height) == viewport
        and (v.capture_x, v.capture_y, v.scroll_x, v.scroll_y, geometry.scroll_x, geometry.scroll_y)
        == (0, 0, 0, 0, 0, 0)
        and math.isclose(v.device_scale_factor, dpr, abs_tol=1e-6),
        "capture geometry mismatch",
    )
    age = (time.monotonic() if now is None else now) - ref.observed_at
    require(batch.source_current and not batch.expired and 0 <= age <= 2, "stale actual source")
    return dict(
        maa_size=list(image_size),
        raw_size=list(raw_size),
        viewport=list(viewport),
        dpr=geometry.dpr,
        zoom=geometry.zoom,
        age=age,
        binding=list(binding),
    )
