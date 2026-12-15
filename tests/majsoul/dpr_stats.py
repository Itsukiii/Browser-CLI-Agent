import json
from pathlib import Path

from dense_stats import stats

OUT = Path("docs/evidence/LITE-05/high-dpr")
rows = json.loads((OUT / "paired.json").read_text())["rows"]
summary = {}
for name, group in [
    ("sparse", [r for r in rows if isinstance(r["i"], int) and r["i"] <= 15]),
    ("dense", [r for r in rows if isinstance(r["i"], int) and 16 <= r["i"] <= 36]),
    ("low", [r for r in rows if str(r["i"]).startswith("low-") and int(r["i"][4:]) >= 272]),
]:
    result = summary[name] = {}
    for mode in ("old", "angle", "new"):
        a = [r[mode] for r in group if mode in r]
        result[mode] = {k: stats(t[k] for t in a) for k in a[0] if k != "domains"}
        result[mode]["scan"] = stats(t["decode"] + t["fast"] for t in a)
        result[mode]["domains"] = [
            [
                round(
                    sum(t["domains"][j][z] for t in a) / (len(a) / sum(r["n"] == 0 for r in group)),
                    2,
                )
                for z in range(7)
            ]
            for j in range(5)
        ]
    result["shape"] = [
        [stats(box[k] for r in group if not r["n"] for box in r["boxes"][i]) for k in range(2)]
        for i in range(2)
    ]
(OUT / "summary.json").write_text(json.dumps(summary, indent=1))
print("diff", [(r["i"], r["diff"]) for r in rows if r.get("diff")])
print("cache", sum(len(r.get("cache", [])) for r in rows))
print("objects", sum(d[0] for r in rows if not r["n"] for d in r["new"]["domains"]))
