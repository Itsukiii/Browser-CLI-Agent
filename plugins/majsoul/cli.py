"""Independent offline screenshot program, deliberately without CDP or input."""

import argparse
import hashlib
import json
import sys
import time
from dataclasses import asdict
from importlib.resources import as_file, files
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from bca.lite.vision_resources import OCRModelSpec, ResourceSpec

from .native import ImageVision
from .recognition import Recognizer


def fields(value, path=""):
    if isinstance(value, dict):
        if "status" in value and "source_id" in value:
            yield path, value
        for key, item in value.items():
            if key not in ("candidates",):
                yield from fields(item, path + "." + str(key))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from fields(item, path + f"[{i}]")


def render_outputs(rgb, state):
    image = Image.fromarray(rgb)
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", max(12, image.width // 100))
    except OSError:
        font = ImageFont.load_default()
    lines = [
        "# Mahjong Soul offline recognition",
        "",
        f"Stage: {state['acceptance']}; layout: {state['layout_version']}. Not user accepted.",
        "",
        f"Source SHA256: `{state['source']['id']}`",
        "",
        "Scores are algorithm similarity, not calibrated probabilities.",
        "",
        "| Field | Status | Value | Reason |",
        "| --- | --- | --- | --- |",
    ]
    for name, field in fields(state):
        value = field["value"]
        text = f"{len(value)} visible objects" if isinstance(value, list) else str(value)
        lines.append(f"| {name} | {field['status']} | {text} | {field.get('reason') or ''} |")
        quad = field.get("candidate_quad") or field.get("quad")
        if not quad:
            continue
        color = "lime" if field["status"] == "valid" else "orange"
        draw.line([tuple(p) for p in quad] + [tuple(quad[0])], fill=color, width=2)
        if not isinstance(value, list):
            label = str(value) if value is not None else "?"
            if "tile_indices" in field:
                group_id = name.rsplit("[", 1)[-1].rstrip("]")
                source = "?" if field["from_seat"] == "unknown" else field["from_seat"]
                label = f"G{group_id}:{field['type']}\nfrom:{source}"
            elif "local_box" not in field:
                label = name.split(".")[-1] + ":" + label
            x, y = min(p[0] for p in quad), min(p[1] for p in quad)
            label_y = max(p[1] for p in quad) + 4 if "tile_indices" in field else max(0, y - 16)
            draw.text(
                (x, label_y),
                label,
                fill=color,
                font=font,
                stroke_width=1,
                stroke_fill="black",
            )
    lines.extend(
        [
            "",
            "## Timing",
            "",
            "```json",
            json.dumps(state["timing_seconds"], indent=2),
            "```",
            "",
            "## Boundaries",
            "",
            "No hidden hands or disappeared discard history inferred. "
            "Meld grouping/source and riichi absence remain unknown without reliable evidence. "
            "Quads refer to original input pixels; local_box/local_quad use normalized layout; "
            "OCR candidate boxes use the explicitly named rotated ROI coordinate space. "
            "No click authority is emitted.",
        ]
    )
    return image, "\n".join(lines) + "\n"


def write_outputs(rgb, state, output):
    image, report = render_outputs(rgb, state)
    image.save(output / "annotated.png")
    (output / "state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output / "report.md").write_text(report, encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Mahjong Soul offline screenshot recognition")
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", type=Path, help="explicit Chinese OCR model directory")
    parser.add_argument("--manifest", type=Path, help="explicit OCR source/checksum manifest")
    args = parser.parse_args(argv)
    start = time.perf_counter()
    try:
        if bool(args.model) != bool(args.manifest):
            raise ValueError("--model and --manifest required together")
        if args.output.exists() and any(args.output.iterdir()):
            raise ValueError("output directory must be new or empty; evidence is not overwritten")
        raw = args.image.read_bytes()
        with Image.open(args.image) as source:
            if source.width * source.height > 16_000_000:
                raise ValueError("input exceeds 16 million pixels")
            rgb = np.array(ImageOps.exif_transpose(source).convert("RGB"))
        from maa.define import LoggingLevelEnum
        from maa.tasker import Tasker

        Tasker.set_stdout_level(LoggingLevelEnum.Off)
        with as_file(files("majsoul").joinpath("res")) as root:
            ocr = OCRModelSpec(args.model, args.manifest) if args.model else None
            with ImageVision(ResourceSpec(root.resolve(), ocr)) as vision:
                recognizer = Recognizer(root, vision)
                state = recognizer.recognize(rgb, hashlib.sha256(raw).hexdigest())
            state["native_close"] = asdict(vision.close_report)
        state["source"]["filename"] = args.image.name
        state["timing_seconds"]["including_initialization_and_close"] = time.perf_counter() - start
        args.output.mkdir(parents=True, exist_ok=True)
        write_outputs(rgb, state, args.output)
        counts = {}
        for _, f in fields(state):
            counts[f["status"]] = counts.get(f["status"], 0) + 1
        print(
            json.dumps(
                dict(
                    output=str(args.output),
                    status=counts,
                    timing=state["timing_seconds"],
                    native_released=state["native_close"]["released"],
                ),
                ensure_ascii=False,
            )
        )
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Recognition failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
