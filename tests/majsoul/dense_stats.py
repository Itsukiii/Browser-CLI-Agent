"""Regenerate aggregate metrics from the checked-in sanitized traces."""

import json
import math
from pathlib import Path
from statistics import mean, median

OUT = Path("docs/evidence/LITE-05/live-p1-dense")


def load(name):
    return json.loads((OUT / name).read_text())["rows"]


def stats(values):
    v = sorted(values)
    return [round(x, 3) for x in (mean(v), median(v), v[math.ceil(0.95 * len(v)) - 1], max(v))]


def summarize():
    summary = {}
    for start, end in [(236, 259), (260, 262), (263, 271), (272, 297)]:
        frames = [r for r in load("profile.json") if start <= r["seq"] <= end]
        phases = {}
        for r in frames:
            for seat, index, unknown, _horiz, _size, _cause, jobs in r["objects"]:
                for phase, _, status, ms in jobs:
                    for k in (phase, status):
                        bucket = phases.setdefault(k, {})
                        key = r["seq"], seat, index, unknown
                        bucket.setdefault(key, []).append(ms)
        result = summary[str(start)] = {}
        result["phase"] = {
            k: [
                len({t[0] for t in b}),
                len(b),
                sum(map(len, b.values())),
                round(sum(map(sum, b.values())), 2),
                sum(t[3] for t in b),
            ]
            for k, b in phases.items()
        }
        result["causes"] = {}
        classes = {}
        for r in frames:
            for seat, index, unknown, horizontal, _size, cause, jobs in r["objects"]:
                group = result["causes"].setdefault(seat, {})
                group[cause] = group.get(cause, 0) + 1
                kind = (
                    "fallback"
                    if any(j[0] == "fallback" for j in jobs)
                    else "horizontal"
                    if horizontal
                    else "ordinary"
                )
                bucket = classes.setdefault(seat + "." + kind, [0, 0, 0, 0, [r["seq"], index]])
                bucket[0] += 1
                bucket[1] += unknown
                bucket[2] += len(jobs)
                bucket[3] += sum(j[-1] for j in jobs)
        result["classes"] = dict(sorted(classes.items(), key=lambda kv: -kv[1][3]))
        result["top"] = sorted(
            [
                (round(sum(j[-1] for j in jobs), 2), r["seq"], seat, index, len(jobs))
                for r in frames
                for seat, index, *_, jobs in r["objects"]
            ],
            reverse=True,
        )[:5]
        for i in range(5):
            d = [r["live"][i] for r in frames]
            result[str(i)] = {k: stats(t[k] for t in d) for k in d[0]}
            result[str(i)]["other"] = stats(t["check_ms"] - t["native_ms"] for t in d)
        rows = [
            r for r in load("paired.json") if isinstance(r["i"], int) and start <= r["i"] <= end
        ]
        for k in ("old", "new", "fresh"):
            sample = [r[k] for r in rows if k in r]
            result[k] = {
                m: stats(r[m] for r in sample) for m in ("ms", "jobs", "cpu", "rss", "decode")
            }
            result[k]["seats"] = [
                [
                    round(
                        sum(r["domains"][i][j] for r in sample) / (len(sample) / len(frames)),
                        3,
                    )
                    for j in range(9)
                ]
                for i in range(5)
            ]
        result["by_change"] = {}
        for kind in ("stable", "append", "resync"):
            a = [
                r["new"]
                for r in rows
                if (
                    "resync"
                    if any(d[-1] for d in r["new"]["domains"])
                    else "append"
                    if any(d[5] for d in r["new"]["domains"])
                    else "stable"
                )
                == kind
            ]
            if a:
                result["by_change"][kind] = [len(a), stats(r["ms"] for r in a)]
    (OUT / "stats.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    summarize()
