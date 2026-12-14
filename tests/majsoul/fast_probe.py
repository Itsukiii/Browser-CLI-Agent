"""Manual offline paired probe. No browser, no claims of online frequency."""

import json
import time
from pathlib import Path

import numpy as np
from majsoul.live_worker import LiveWorker
from PIL import Image

from bca.lite.vision_resources import OCRModelSpec, ResourceSpec


def collections(s):
    groups = {"hand": s["self"]["hand"], "dora": s["dora_indicators"]}
    groups.update(
        {
            seat + "." + key: p[key]
            for seat, p in s["players"].items()
            for key in ("discards", "melds")
        }
    )
    return groups


def main():
    worker = LiveWorker(
        ResourceSpec(
            Path("plugins/majsoul/res").resolve(),
            OCRModelSpec(
                Path(".maa-models/MaaCommonAssets/OCR/ppocr_v3/zh_cn"),
                Path("docs/lite/models/ppocr-v3-zh.json"),
            ),
        )
    )
    rec = worker.recognizer
    rows = []
    try:
        for sid in ("01", "05", "08", "12", "13", "15"):
            rgb = np.array(Image.open(f"tests/majsoul/data/pc/{sid}.png").convert("RGB"))
            for screened in (False, True):
                rec.screen_candidates = screened
                start = time.perf_counter()
                cpu = time.process_time()
                jobs = worker.vision.jobs
                state = rec.recognize(rgb, sid)
                row = dict(
                    sample=sid,
                    screened=screened,
                    elapsed_ms=(time.perf_counter() - start) * 1000,
                    cpu_ms=(time.process_time() - cpu) * 1000,
                    jobs=worker.vision.jobs - jobs,
                    groups={},
                )
                for name, field in collections(state).items():
                    row["groups"][name] = dict(
                        metrics=field["performance"],
                        status=field["status"],
                        tiles=[
                            [
                                t[k]
                                for k in (
                                    "value",
                                    "status",
                                    "local_box",
                                    "orientation",
                                    "horizontal",
                                    "confidence",
                                )
                            ]
                            for t in field["value"]
                        ],
                    )
                rows.append(row)
            print(
                sid,
                [(r["jobs"], round(r["elapsed_ms"])) for r in rows[-2:]],
                [
                    k
                    for k, g in rows[-1]["groups"].items()
                    if g["tiles"] != rows[-2]["groups"][k]["tiles"]
                ],
                flush=True,
            )
    finally:
        close = worker.close()
    print(json.dumps(close))
    Path("docs/evidence/LITE-05/fast-observer/paired.json").write_text(
        json.dumps(rows), encoding="utf8"
    )


if __name__ == "__main__":
    main()
