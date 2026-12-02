"""Original code-drawn visual protocol, not derived from test screenshots."""

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw


def generate():
    root = Path("src/bca/lite/resources/quiz")
    for name, background in (("id", "#162541"), ("ready", "#08733f"), ("blocked", "#69798e")):
        image = Image.new("RGB", (64, 32), background)
        draw = ImageDraw.Draw(image)
        draw.rectangle((1, 1, 62, 30), outline="white", width=2)
        if name == "id":
            draw.rectangle((8, 7, 23, 24), outline="white", width=3)
            draw.line((32, 7, 32, 24, 52, 24, 52, 7), fill="white", width=4)
            draw.rectangle((40, 7, 44, 14), fill="#f9bc26")
        elif name == "ready":
            draw.line((10, 16, 20, 24, 34, 8), fill="white", width=5)
            draw.rectangle((44, 8, 54, 23), fill="#f9bc26")
        else:
            draw.line((12, 8, 28, 24), fill="white", width=4)
            draw.line((28, 8, 12, 24), fill="white", width=4)
        image.save(root / f"image/confirm-{name}.png")
    manifest = json.loads((root / "glyphs.json").read_text(encoding="utf-8"))
    for name in ("id", "ready", "blocked"):
        path = root / f"image/confirm-{name}.png"
        manifest["sha256"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    (root / "glyphs.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    generate()
