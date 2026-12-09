"""Reproducible gold-atlas vs OCR preparation experiment, not production arbitration."""

import argparse
import json
import time
from importlib.resources import files
from pathlib import Path

import cv2
import numpy as np
from majsoul.geometry import locate, region_box
from majsoul.native import ImageVision
from PIL import Image

from bca.lite.vision_resources import OCRModelSpec, ResourceSpec


def glyph(image):
    # Segmentation only; all character classification below uses native Maa.
    a = image.astype(float)
    mask = ((a[:, :, 0] > 150) & (a[:, :, 1] > 85) & (a[:, :, 0] > a[:, :, 2] * 1.35)).astype(
        np.uint8
    ) * 255
    return np.repeat(mask[:, :, None], 3, axis=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    root = files("majsoul").joinpath("res")
    config = json.loads((root / "layout.json").read_text(encoding="utf-8"))
    metadata = json.loads((root / "digits.json").read_text(encoding="utf-8"))
    templates = {
        e["character"]: cv2.resize(
            glyph(np.array(Image.open(root / e["path"]).convert("RGB"))), (24, 40)
        )
        for e in metadata["glyphs"]
    }
    layout = locate(np.array(Image.open(args.image).convert("RGB")))
    output = {"input": args.image.name, "scope": "preparation; no independent truth", "fields": {}}
    with ImageVision(ResourceSpec(root, OCRModelSpec(args.model, args.manifest))) as vision:
        for key in (
            "round",
            "honba",
            "remaining_tiles",
            "turn_timer",
            "score.self",
            "score.right",
            "score.opposite",
            "score.left",
        ):
            x, y, w, h = region_box(config["regions"][key])
            roi = layout.image[y : y + h, x : x + w]
            if key.startswith("score."):
                roi = np.rot90(roi, config["directions"][key.split(".")[1]] // 90).copy()
            start = time.perf_counter()
            ocr = vision.ocr(cv2.resize(roi, None, fx=2, fy=2), key)
            elapsed_ocr = time.perf_counter() - start
            start = time.perf_counter()
            mask = glyph(roi)
            contours, _ = cv2.findContours(
                mask[:, :, 0], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            boxes = sorted([cv2.boundingRect(c) for c in contours if cv2.contourArea(c) > 2])
            items = []
            for gx, gy, gw, gh in boxes:
                query = cv2.resize(mask[gy : gy + gh, gx : gx + gw], (24, 40))
                candidates = []
                for code, template in templates.items():
                    result = vision.match(query, template, code)
                    candidates.append(
                        {"text": code, "score": result.best.score if result.best else 0}
                    )
                candidates.sort(key=lambda c: -c["score"])
                good = (
                    candidates[0]["score"] >= 0.85
                    and candidates[0]["score"] - candidates[1]["score"] >= 0.08
                )
                items.append(
                    {
                        "box": [gx, gy, gw, gh],
                        "value": candidates[0]["text"] if good else None,
                        "candidates": candidates,
                    }
                )
            output["fields"][key] = {
                "ocr": [{"text": c.text, "score": c.score} for c in ocr.candidates],
                "ocr_seconds": elapsed_ocr,
                "glyphs": items,
                "template_seconds": time.perf_counter() - start,
            }
    output["released"] = vision.close_report.released
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
