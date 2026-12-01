"""Recompute stage outcomes from raw reports without invoking Maa or Edge."""

import json
import sys
from collections import Counter
from pathlib import Path

from bca.lite.quiz import quiz_roi
from tests.lite.quiz_metrics_summary import summarize
from tests.lite.quiz_perf_lab import stats


def main(root):
    output = {}
    for name in ("blind", "zoom", "zoom-repeat"):
        path = root / name / "report.json"
        if not path.exists():
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        groups = {}
        for fault in sorted({r["fault"] for r in report["rows"]}):
            rows = [r for r in report["rows"] if r["fault"] == fault]
            groups[fault] = dict(
                count=len(rows),
                states=dict(Counter(r["state"]["status"] for r in rows)),
                matched=sum(r["state"]["status"] == "MATCHED" for r in rows),
                publishes_targets=sum(bool(r["state"]["targets"]) for r in rows),
                incorrect_numeric=sum(r["correct"] is False for r in rows),
                valid=sum(
                    r["correct"] is True and not r["expired"] and r["source_current"] for r in rows
                ),
                expired=sum(r["expired"] for r in rows),
            )
        output[name] = groups
        ids = [r["frame_id"] for r in report["rows"]]
        outside = []
        for i, row in enumerate(report["rows"]):
            result = next(r for r in row["results"] if r["request_key"] == "confirm")
            x, y, w, h = quiz_roi(tuple(row["size"]), (610, 510, 260, 90))
            for candidate in result["candidates"]:
                a, b, c, d = candidate["box"]
                if not (x <= a + c / 2 < x + w and y <= b + d / 2 < y + h):
                    outside.append(i)
        output[name + "_source_geometry"] = dict(
            duplicate_frame_ids=len(ids) - len(set(ids)),
            outside_confirm_roi=outside,
            noncurrent=sum(not r["source_current"] for r in report["rows"]),
        )
    for name in ("perf-53", "perf-35"):
        path = root / name / "report.json"
        if not path.exists():
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        output[name] = []
        for method, phase in zip(report["confirm_methods"], report["modes"], strict=True):
            rows = phase["rows"]
            output[name].append(
                dict(
                    method=method,
                    count=phase["count"],
                    valid=phase["valid"],
                    valid_hz=phase["valid_hz"],
                    elapsed=phase["elapsed"],
                    timings=phase["timings"],
                    group_totals={
                        k: stats([r["native_groups"][k] for r in rows])
                        for k in rows[0]["native_groups"]
                    },
                    jobs={
                        k: stats([r["native_jobs"][k] for r in rows])
                        for k in rows[0]["native_jobs"]
                    },
                )
            )
    for path in root.glob("*-monitor/process.json"):
        summarize(path)
    (root / "summary.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
