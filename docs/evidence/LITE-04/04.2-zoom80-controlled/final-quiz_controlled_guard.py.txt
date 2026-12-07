"""Exact additional owned-window admission; legacy profiles stay unchanged."""

import dataclasses
import hashlib
import json
import math
import time
from pathlib import Path

from tests.lite.quiz_owned_click_guard import NEGATIVES, SCENARIOS, require

MANIFEST_HASH = "0d895d88b41439ff8d68d2a14acafc6e0fe26690970fd3c8c6b2dd670c6b7d6f"
ROOT = Path("docs/evidence/LITE-04/04.2-zoom80-controlled")


def shape(row):
    return dict(
        maa=row["batch"]["size"],
        raw=row["raw_size"],
        geometry={k: v for k, v in row["geometry"].items() if k != "document"},
        viewport=row["viewport"],
        bounds=row["window"]["bounds"],
    )


def validate_matrix(data, load):
    require(
        data["eligible"] is True and data["candidate"] == "b" and data["phase"] == "matrix",
        "matrix not eligible",
    )
    require(data["native_clicks"] == 0 and data["cdp_click_confirmations"] == 0, "matrix input")
    require(data["layout"]["visible"] is True, "incomplete layout")
    require(
        data["close"]["released"] is True
        and data["close"]["errors"] == []
        and data["close"]["destroyed"] == ["tasker", "controller", "resource"]
        and data["close"]["stop_status"] == "succeeded",
        "native close",
    )
    require(
        data["cleanup"] == dict(pending=0, reader=False, connected=False)
        and data["preexisting_targets_preserved"] is True
        and data["owned_targets_remaining"] == [],
        "CDP close",
    )
    rows = data["rows"]
    require(type(rows) is list and len(rows) == 20, "matrix count")
    profile = shape(rows[0])
    coverage = set()
    frames = set()
    for i, row in enumerate(rows):
        require(
            type(row["index"]) is int and row["index"] == i and load(i) == row, "raw row mismatch"
        )
        pair = (row["label"], row["step"])
        require(pair in SCENARIOS and pair not in coverage, "scenario mismatch")
        coverage.add(pair)
        batch = row["batch"]
        state = row["result"]["state"]
        snapshot = row["result"]["snapshot"]
        require(
            shape(row) == profile
            and row["window"]["windowId"] == rows[0]["window"]["windowId"]
            and batch["binding"] == rows[0]["batch"]["binding"],
            "matrix geometry/binding drift",
        )
        require(
            batch["frame_id"] not in frames and row["result"]["frame_id"] == batch["frame_id"],
            "frame association",
        )
        frames.add(batch["frame_id"])
        require(
            batch["source_current"] is True
            and batch["expired"] is False
            and row["passed"] is True
            and row["identity"] is True
            and type(row["age"]) in (int, float)
            and math.isfinite(row["age"])
            and 0 <= row["age"] <= 2,
            "stale matrix",
        )
        require(
            row["native_count"]
            == len(batch["results"])
            == {"pre_select": 59, "post_select": 9, "pre_confirm": 12}[row["step"]],
            "plan mismatch",
        )
        negative = row["label"] in NEGATIVES
        require(row["negative"] is negative, "polarity")
        if negative:
            require(
                state["targets"] == []
                and snapshot is None
                and state["status"] in ("NOT_FOUND", "AMBIGUOUS")
                and state["diagnostic"] not in (None, "stale_action_frame"),
                "unsafe negative",
            )
        else:
            oracle = row["oracle"]
            require(
                state["status"] == "MATCHED" and snapshot is not None and row["correct"] is True,
                "positive rejected",
            )
            require(
                snapshot["round_mark"] == oracle["round"] == state["interaction_revision"]
                and snapshot["selected"] == "ABCD"[oracle["selected"]],
                "wrong state",
            )
            require(
                snapshot["score"]
                == (int(oracle["score"]) if row["step"] == "pre_confirm" else None),
                "wrong score",
            )
            if row["step"] == "pre_select":
                require(
                    snapshot["question"] == oracle["question"]
                    and snapshot["options"] == oracle["options"],
                    "wrong digits",
                )
            expected = {
                "pre_select": {"option_" + x for x in "ABCD"},
                "post_select": set(),
                "pre_confirm": {"confirm"},
            }[row["step"]]
            require(
                len(state["targets"]) == len(expected)
                and {t["key"] for t in state["targets"]} == expected,
                "wrong targets",
            )
            for t in state["targets"]:
                rs = [x for x in batch["results"] if x["request_key"] == t["request_key"]]
                require(
                    type(t["candidate_index"]) is int
                    and t["candidate_index"] == 0
                    and len(rs) == 1
                    and rs[0]["status"] == "MATCHED"
                    and len(rs[0]["candidates"]) == 1,
                    "nonunique target",
                )
    require(coverage == SCENARIOS, "missing scenario")
    return profile


def controlled_gate():
    payload = (
        Path(__file__)
        .with_name("controlled_click_evidence.json")
        .read_bytes()
        .replace(b"\r\n", b"\n")
    )
    require(hashlib.sha256(payload).hexdigest() == MANIFEST_HASH, "controlled manifest hash")
    for name, h in json.loads(payload).items():
        b = (ROOT / name).read_bytes()
        if name.endswith(".json"):
            b = b.replace(b"\r\n", b"\n")
        require(hashlib.sha256(b).hexdigest() == h, "controlled evidence hash: " + name)
    data = json.loads((ROOT / "matrix/report.json").read_text())
    return validate_matrix(
        data, lambda i: json.loads((ROOT / "matrix" / f"{i:04}.json").read_text())
    )


def check_controlled_capture(batch, config, target, binding, document_url, profile):
    require(config == (80, False), "controlled mode")
    c = batch.capture
    ref = c.source_ref
    f = ref.frame
    actual = dict(
        maa=[c.width, c.height],
        raw=[f.width, f.height],
        geometry={k: v for k, v in dataclasses.asdict(ref.geometry).items() if k != "document"},
        viewport=dataclasses.asdict(f.viewport),
    )
    # JSON normalizes tuple-valued Geometry fields before exact comparison.
    actual = json.loads(json.dumps(actual))
    require(all(actual[k] == profile[k] for k in actual), "controlled capture geometry drift")
    require(
        c.binding == binding
        and binding[0] == target == f.page_id
        and binding[1] == f.session_id
        and ref.geometry.document[0] == document_url,
        "controlled source identity",
    )
    age = time.monotonic() - ref.observed_at
    require(
        batch.source_current and not batch.expired and 0 <= age <= 2, "controlled source expired"
    )
    return dict(**actual, age=age, binding=list(binding))
