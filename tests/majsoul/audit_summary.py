"""Recompute aggregate measurements from the sanitized JSON alone."""

import json
from math import ceil
from pathlib import Path
from statistics import mean, median

root = Path("docs/evidence/LITE-05/maa-audit")


def read(name):
    return json.loads((root / f"{name}.json").read_text(encoding="utf8"))


def stats(values):
    x = sorted(values)
    return dict(
        n=len(x), median=median(x), mean=mean(x), p95=x[ceil(0.95 * len(x)) - 1], maximum=max(x)
    )


def main():
    out = {}
    for name, mode in [("replay", "cached"), ("bank", "bank")]:
        a = read(name)
        assert a["close"]["released"]
        rows = a["rows"]
        cold = [r for r in rows if not r["iteration"]]
        assert len(cold) == 84 and len(rows) == 124
        q = out[name] = dict(
            objects=sum(r["base"]["detected"] for r in cold),
            changed=sum(len(r["delta"]) for r in rows),
            job_changes=sum(r["base"]["jobs"] != r[mode]["jobs"] for r in rows),
        )
        for prefix in ["01-", "02-004", "02-002", "02-001"]:
            group = [r for r in rows if r["iteration"] and r["sample"].startswith(prefix)]
            assert len(group) == 10
            q[prefix] = {
                m: {
                    k: stats(i[m][k] for i in group)
                    for k in ["ms", "cpu", "rss", "jobs", "recognition_ms"]
                }
                for m in ["base", mode]
            }
    c = read("contention")
    assert all(i["released"] for i in c["close"])
    out["contention"] = {}
    for f in [False, True]:
        for d in [False, True]:
            group = [r for r in c["rows"] if r["i"] and r["full"] == f and r["debug"] == d]
            assert len(group) == 10 and all(i["equal"] for i in group)
            out["contention"][f"full={f} debug={d}"] = {
                k: stats(i[k] for i in group) for k in ["ms", "cpu", "rss_after", "publish"]
            }
    api = read("api")
    out["api"] = {
        k: stats(sum(i[:2]) for i in v["samples"][1:])
        for k, v in api.items()
        if isinstance(v, dict) and "samples" in v
    }
    for key in ["single_ms", "merged_ms"]:
        out["api"][key] = stats(i[key] for group in api["real"] for i in group[1:])
    profile = read("profile")
    dense = [r for r in profile["rows"] if r["iteration"] and r["sample"].startswith("01-")]
    out["dense_profile"] = {
        k: stats(i["exclusive"].get(k, 0) for i in dense)
        for k in set().union(*(i["exclusive"] for i in dense))
    }
    (root / "summary.json").write_text(json.dumps(out, sort_keys=True), encoding="utf8")


if __name__ == "__main__":
    main()
