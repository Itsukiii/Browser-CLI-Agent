"""Aggregate redacted measurements. Recompute without access to private data."""

import json
from math import ceil
from pathlib import Path
from statistics import median

OUT = Path("docs/evidence/LITE-05/screening-refactor")


def stats(seq):
    values = sorted(seq)
    return dict(
        n=len(values),
        median=median(values),
        p95=values[ceil(0.95 * len(values)) - 1],
        maximum=values[-1],
    )


def summarize(stage):
    data = json.loads((OUT / f"{stage}.json").read_text())
    rows = data["rows"]
    assert len(rows) == 124 and data["close"]["released"]
    cold = [r for r in rows if not r["i"]]
    assert len(cold) == 84
    out = dict(init=data["init"], objects=sum(r["old"]["detected"] for r in cold), groups={})
    for label, part in [
        ("private", cold[:75]),
        ("final", cold[75:78]),
        ("public", cold[78:]),
        ("sparse", "02-002"),
        ("dense", "01-"),
        ("fourth", "02-004"),
        ("transition", "02-001"),
    ]:
        group = out["groups"][label] = {}
        if isinstance(part, str):
            prefix = part
            part = [r for r in rows if r["i"] and r["sample"].startswith(prefix)]
            assert len(part) == 10
        for mode in data["init"]:
            ms = [r[mode] for r in part]
            m = group[mode] = {
                k: stats(t[k] for t in ms)
                for k in ("ms", "cpu", "rss", "jobs", "recognition_ms", "native_ms")
            }
            for key in ("detected", "unknown", "rotations", "retries"):
                m[key] = sum(t[key] for t in ms)
            m["delta"] = sum(len(r["delta"].get(mode, [])) for r in part)
            m["job_diff"] = sum(r[mode]["jobs"] != r["old"]["jobs"] for r in part)
            m["counts"] = {
                k: sum(t["counts"].get(k, 0) for t in ms)
                for k in sorted(set().union(*(t["counts"] for t in ms)))
            }
            print(
                stage,
                label,
                mode,
                round(m["ms"]["median"]),
                round(m["ms"]["p95"]),
                round(m["cpu"]["median"]),
                m["delta"],
                m["job_diff"],
                m["counts"],
            )
    return out


def pressure():
    path = OUT / "pressure.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    assert len(data["close"]) == 2 and all(c["released"] for c in data["close"])
    groups = {}
    for busy in [False, True]:
        for debug in [False, True]:
            rows = [r for r in data["rows"] if r["i"] and r["full"] == busy and r["debug"] == debug]
            assert len(rows) == 10 and all(r["equal"] for r in rows)
            groups[f"full={busy},debug={debug}"] = {
                key: stats(r[key] for r in rows) for key in ("ms", "cpu", "ms_publish", "rss_after")
            }
    return groups


if __name__ == "__main__":
    result = {mode: summarize(mode) for mode in ("p0", "p1") if (OUT / f"{mode}.json").exists()}
    result["pressure"] = pressure()
    (OUT / "summary.json").write_text(json.dumps(result), encoding="utf8")
