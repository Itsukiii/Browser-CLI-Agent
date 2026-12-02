"""Recompute R0 counts/confusion/performance from durable reports only."""

import json
import sys
from collections import Counter
from pathlib import Path

from tests.lite.quiz_metrics_summary import summarize


def main(root):
    summary = {}
    for path in sorted(root.glob("*/report.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        groups = []
        for group in report["groups"]:
            rows = group["rows"]
            positive = [r for r in rows if not r["negative"]]
            negative = [r for r in rows if r["negative"]]

            def matches(row, expected):
                value = row["result"]["snapshot"]
                return value is not None and (value["question"], list(value["options"])) == (
                    expected["question"],
                    list(expected["options"]),
                )

            def expected_for(row, group=group):
                after = group.get("diagnostic_after")
                if row["label"] == "diagnostic" and after and matches(row, after):
                    return after
                return row["expected"]

            confusion = Counter()
            for row in positive:
                expected = expected_for(row)
                for i, digit in enumerate([expected["question"], *expected["options"]]):
                    snapshot = row["result"]["snapshot"]
                    answer = (
                        [snapshot["question"], *snapshot["options"]][i] if snapshot else "rejected"
                    )
                    confusion[f"{digit}->{answer}"] += 1
            ids = [r["frame_id"] for r in group.get("compact", rows)]
            groups.append(
                dict(
                    configuration=group["configuration"],
                    positive=len(positive),
                    correct=sum(matches(r, expected_for(r)) for r in positive),
                    recorded_pre_oracle_mismatches=sum(not r["correct"] for r in positive),
                    wrong_matched=sum(
                        r["result"]["status"] == "MATCHED" and not matches(r, expected_for(r))
                        for r in rows
                    ),
                    negative=len(negative),
                    negative_accepted=[
                        dict(
                            label=r["label"],
                            correct=r["correct"],
                            frame_id=r["frame_id"],
                            snapshot=r["result"]["snapshot"],
                        )
                        for r in negative
                        if r["result"]["snapshot"]
                    ],
                    statuses=dict(Counter(r["result"]["status"] for r in rows)),
                    expired=sum(r["expired"] for r in rows),
                    confusion=dict(confusion),
                    duplicate_frame_ids=len(ids) - len(set(ids)),
                    ocr_loaded=group.get("ocr_loaded"),
                    close=group.get("close"),
                    performance={
                        k: group[k]
                        for k in (
                            "elapsed",
                            "count",
                            "valid",
                            "valid_hz",
                            "dropped",
                            "interval",
                            "native_stats",
                            "diagnostic_correct",
                        )
                        if k in group
                    },
                )
            )
        summary[path.parent.name] = dict(
            mode=report["mode"],
            hybrid=report.get("hybrid", False),
            groups=groups,
            cleanup=report.get("cleanup"),
            preserved=report.get("preexisting_targets_preserved"),
        )
    for path in root.glob("*-monitor/process.json"):
        summarize(path)
    (root / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
