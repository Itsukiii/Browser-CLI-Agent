
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

src = Path(sys.argv[1])
dst = src.with_name("resource_index.json")

with src.open("r", encoding="utf-8-sig") as f:
    har = json.load(f)

resources = []

for i, entry in enumerate(har["log"]["entries"]):
    req = entry.get("request", {})
    res = entry.get("response", {})
    content = res.get("content", {})
    url = urlsplit(req.get("url", ""))

    if req.get("method") != "GET":
        continue

    resources.append({
        "index": i,
        "url": f"{url.scheme}://{url.netloc}{url.path}",
        "status": res.get("status"),
        "size": content.get("size"),
        "mime": content.get("mimeType"),
        "has_content": bool(content.get("text")),
        "encoding": content.get("encoding"),
        "type": entry.get("_resourceType")
    })

with dst.open("w", encoding="utf-8") as f:
    json.dump(resources, f, ensure_ascii=False, indent=2)

print(f"Total resources: {len(resources)}")
print(f"Original: {src.stat().st_size / 1024**2:.2f} MB")
print(f"Output:   {dst.stat().st_size / 1024:.2f} KB")
print(f"Saved to: {dst}")
