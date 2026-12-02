"""Reproduce scoped-plan gate statistics without counting expired rejection as visual success."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from tests.lite.quiz_action_summary import stats


def summarize(root):
    summary = {}
    for name in ("matrix", "zoom80"):
        report = json.loads((root / name / "report.json").read_text(encoding="utf-8"))
        groups = defaultdict(list)
        for row in report["rows"]:
            groups[str((row["dpr"], row["raw"], row["step"], row["negative"]))].append(row)
        summary[name] = {}
        for key, rows in groups.items():
            expired = [
                r for r in rows if r["result"]["state"]["diagnostic"] == "stale_action_frame"
            ]
            matched = [r for r in rows if r["result"]["snapshot"] is not None]
            request_cost = defaultdict(list)
            sizes = set()
            for r in rows:
                data = json.loads(
                    (root / name / f"{r['index']:04}.json").read_text(encoding="utf-8")
                )
                sizes.add(tuple(data["batch"]["size"]))
                for request in r["native_times"]:
                    request_cost[request["key"]].append(request["seconds"])
            summary[name][key] = dict(
                count=len(rows),
                valid_matched=len(matched),
                expired=len(expired),
                wrong_values=sum(not r["correct"] for r in matched if not r["negative"]),
                wrong_targets=sum(
                    bool(r["result"]["state"]["targets"]) for r in rows if r["negative"]
                ),
                effective_rejections=sum(r["passed"] for r in rows if r["negative"]),
                seconds=stats([r["elapsed"] for r in rows]),
                sizes=sorted(sizes),
                request_counts=sorted({len(r["native_times"]) for r in rows}),
                native_cost={k: stats(v) for k, v in request_cost.items()},
            )
    (root / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
