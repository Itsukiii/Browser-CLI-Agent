"""Summarize immutable action evidence, distinguishing expiry from visual rejection."""

import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def stats(values):
    ordered = sorted(values)
    return dict(
        mean=statistics.mean(values),
        p50=statistics.median(values),
        p95=ordered[math.ceil(len(ordered) * 0.95) - 1],
        minimum=ordered[0],
        maximum=ordered[-1],
    )


def summarize(root):
    output = {}
    for directory in ("pilot", "independent", "validation", "zoom", "zoom-guards"):
        groups = defaultdict(list)
        for path in sorted((root / directory).glob("[0-9]*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            row = data["row"]
            groups[str((row["dpr"], row["raw"], row["step"], row["negative"]))].append(row)
        result = {}
        for key, rows in groups.items():
            matched = [r for r in rows if r["result"]["snapshot"] is not None]
            expired = [
                r for r in rows if r["result"]["state"]["diagnostic"] == "stale_action_frame"
            ]
            valid_negative = [
                r
                for r in rows
                if r["negative"] and not r["result"]["state"]["targets"] and r not in expired
            ]
            costs = defaultdict(list)
            for row in rows:
                for request in row["native_times"]:
                    costs[request["key"].split(":")[-1]].append(request["seconds"])
            result[key] = dict(
                count=len(rows),
                matched=len(matched),
                expired=len(expired),
                correct=sum(r["correct"] for r in matched),
                wrong_matched=sum(not r["correct"] for r in matched),
                negative_targets=sum(
                    bool(r["result"]["state"]["targets"]) for r in rows if r["negative"]
                ),
                effective_negative_rejection=len(valid_negative),
                seconds=stats([r["elapsed"] for r in rows]),
                native_cost={k: stats(v) for k, v in costs.items()},
                diagnostics=[r["result"]["state"]["diagnostic"] for r in rows],
            )
        output[directory] = result
    (root / "summary.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    return output


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
