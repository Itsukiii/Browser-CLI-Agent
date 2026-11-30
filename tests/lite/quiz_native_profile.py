"""P1/P2: replay immutable images; native algorithms only, no production changes."""

import asyncio
import dataclasses
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import pytest
from PIL import Image

import bca.lite._native_vision as adapter
from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_assets import quiz_vision_bundle
from bca.lite.vision import MaaVisionFacade
from bca.lite.vision_resources import ResourceSpec
from bca.lite.vision_types import OCRRequest, TemplateRequest
from tests.lite.quiz_perf_lab import environment, stats
from tests.lite.test_vision_native import model_spec
from tests.lite.vision_fixture import bridge_for


def category(key):
    if key in ("round", "time", "score"):
        return "multi_ocr"
    if "_tpl_" in key:
        return "digit_templates"
    if key == "question" or key.startswith("digit_"):
        return "single_ocr"
    return "state_templates"


def inside(box, roi):
    x, y, w, h = box
    a, b, c, d = roi
    return a <= x and b <= y and x + w <= a + c and y + h <= b + d


async def run(output, mode, paths, bundle):
    output.mkdir(parents=True, exist_ok=False)
    report = dict(mode=mode, environment=environment(), samples=[])
    with pytest.MonkeyPatch.context() as patch:
        with Image.open(paths[0]) as src:
            first = src.convert("RGB")
        bridge, capture, _, _ = bridge_for(patch, first, max_frame_age=2)
        spec = ResourceSpec(bundle, model_spec())
        plugin = QuizPlugin(spec)
        facade = MaaVisionFacade(bridge, spec)
        try:
            await facade.start()
        except BaseException as exc:
            report["startup_error"] = repr(exc)
            report["close"] = (
                dataclasses.asdict(facade.close_report) if facade.close_report else None
            )
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            if report["close"] and not report["close"]["released"]:
                os._exit(3)
            raise
        native = facade._native
        timing = {}
        normalize_original, template_original = adapter.normalize, adapter.template_path
        post_original = native.tasker.post_recognition

        def normalize(*args):
            t = time.monotonic()
            try:
                return normalize_original(*args)
            finally:
                timing["normalize"] = time.monotonic() - t

        def template(*args):
            t = time.monotonic()
            try:
                return template_original(*args)
            finally:
                timing["template_verify"] = time.monotonic() - t

        def post(*args):
            t = time.monotonic()
            job = post_original(*args)
            timing["submit"] = time.monotonic() - t
            wait_original = job.wait

            def wait():
                t = time.monotonic()
                try:
                    return wait_original()
                finally:
                    timing["wait"] = time.monotonic() - t

            job.wait = wait
            return job

        patch.setattr(adapter, "normalize", normalize)
        patch.setattr(adapter, "template_path", template)
        patch.setattr(native.tasker, "post_recognition", post)

        def one(request, image):
            timing.clear()
            t = time.monotonic()
            result = native.recognize(request, image)
            total = time.monotonic() - t
            return dict(
                request=dataclasses.asdict(request),
                result=dataclasses.asdict(result),
                category=category(request.key),
                total=total,
                **timing,
            )

        try:
            for path in paths:
                with Image.open(path) as src:
                    capture.image = src.convert("RGB")
                batch = await facade.recognize((OCRRequest("warm", threshold=0),))
                image = batch.capture.image
                requests = plugin.plan((batch.capture.width, batch.capture.height))
                sample = dict(
                    source=str(path),
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    size=[batch.capture.width, batch.capture.height],
                    frame=batch.capture.source_ref.frame.frame_id,
                    runs=[],
                )
                for repeat in range(5 if mode == "profile" else 2):
                    records = await facade._submit(
                        lambda image=image, requests=requests: [one(r, image) for r in requests]
                    )
                    row = dict(repeat=repeat, A=records)
                    if mode == "batch":
                        digit_requests = [r for r in requests if "_tpl_" in r.key]
                        rois = {r.key.split("_tpl_")[0]: r.roi for r in digit_requests}
                        left = min(r[0] for r in rois.values())
                        top = min(r[1] for r in rois.values())
                        right = max(r[0] + r[2] for r in rois.values())
                        bottom = max(r[1] + r[3] for r in rois.values())
                        wide = (left, top, right - left, bottom - top)
                        b = tuple(
                            TemplateRequest(
                                f"batch_tpl_{n}",
                                digit_requests[n].template,
                                wide,
                                threshold=float(os.environ.get("BCA_BATCH_THRESHOLD", "0.9")),
                                unique=False,
                            )
                            for n in range(10)
                        )
                        candidate_records = await facade._submit(
                            lambda image=image, b=b: [one(r, image) for r in b]
                        )
                        row["B"] = candidate_records
                        comparison = []
                        for a in records:
                            if "_tpl_" not in a["request"]["key"]:
                                continue
                            field, digit = a["request"]["key"].split("_tpl_")
                            ca = a["result"]["all_candidates"]
                            cb = [
                                c
                                for c in candidate_records[int(digit)]["result"]["all_candidates"]
                                if inside(c["box"], rois[field])
                            ]
                            comparison.append(
                                dict(
                                    field=field,
                                    digit=digit,
                                    a_peak=max((c["score"] for c in ca), default=0),
                                    b_peak=max((c["score"] for c in cb), default=None),
                                    a_hits=len(a["result"]["candidates"]),
                                    b_candidates=cb,
                                )
                            )
                        row["comparison"] = comparison
                    sample["runs"].append(row)
                report["samples"].append(sample)
        finally:
            report["close"] = dataclasses.asdict(await facade.aclose())
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            if not report["close"]["released"]:
                os._exit(3)  # Keep dependencies/context alive; process teardown owns failed native.
    records = [r for sample in report["samples"] for run in sample["runs"] for r in run["A"]]
    report["summary"] = {
        c: {
            k: stats([r.get(k, 0) for r in records if r["category"] == c])
            for k in ("total", "template_verify", "submit", "wait", "normalize")
        }
        for c in ("multi_ocr", "single_ocr", "digit_templates", "state_templates")
    }
    report["unmeasured"] = (
        "native internal copy/template decode/inference unknown; "
        "submit includes buffer+JSON; wait includes scheduling"
    )
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), sys.argv[2], [Path(p) for p in sys.argv[3:]], bundle))
