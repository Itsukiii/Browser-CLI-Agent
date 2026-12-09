
import json
import base64
import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = src.parent / "extracted"
dst.mkdir(exist_ok=True)

targets = {
    34: "clientBundleSettings.json",
    36: "warehouseSettings.json",
    38: "bundle_hash.txt",
    40: "bundle_info_so.majset"
}

with src.open("r", encoding="utf-8-sig") as f:
    har = json.load(f)

entries = har["log"]["entries"]

for index, filename in targets.items():
    content = entries[index]["response"]["content"]
    data = content.get("text")

    if not data:
        print(f"[SKIP] {filename}: no content")
        continue

    if content.get("encoding") == "base64":
        data = base64.b64decode(data)
    else:
        data = data.encode("utf-8")

    path = dst / filename
    path.write_bytes(data)

    print(f"[OK] {filename}: {len(data)} bytes")
    print(f"     Header: {data[:32].hex(' ')}")

print(f"\nSaved to: {dst}")
