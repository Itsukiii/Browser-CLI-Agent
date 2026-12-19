"""Loopback-only, read-only diagnostic viewer. Native work stays on the main thread."""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import base64
import hashlib
import io
import json
import re
import traceback
import webbrowser
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import cv2 as cv
import numpy as np
from majsoul.fast import FastRecognizer
from majsoul.geometry import rectify, symbol
from majsoul.live_worker import LiveWorker
from PIL import Image

from bca.lite.vision_resources import ResourceSpec

cv.setNumThreads(1)
home = Path(__file__).resolve().parent
root = home.parents[1]
res = root / "plugins/majsoul/res"
FRAME_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}


def inputs(folder):
    manifest = folder / "frames.json"
    if manifest.is_file() and (folder / "majsoul-private.zip").is_file():
        return json.loads(manifest.read_text(encoding="utf-8")), folder / "majsoul-private.zip"
    return [
        dict(
            file="frames/" + p.name,
            time=datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat(),
        )
        for p in sorted(folder.iterdir())
        if p.suffix.lower() in FRAME_FORMATS and not p.is_symlink() and p.is_file()
    ], None


def png(x):
    return (
        "data:image/png;base64,"
        + base64.b64encode(
            cv.imencode(".png", cv.cvtColor(x, cv.COLOR_RGB2BGR) if x.ndim == 3 else x)[1]
        ).decode()
    )


def stages(crop):
    # Mirror geometry.symbol and check final output against the actual function.
    h, w = crop.shape[:2]
    i = max(2, round(h * 0.025))
    j = max(2, round(w * 0.025))
    a = crop[i:-i, j:-j].astype(np.float32)
    a = np.clip(a + 245 - np.percentile(a.reshape(-1, 3), 85, axis=0), 0, 255).astype(np.uint8)
    _, labels, stats, _ = cv.connectedComponentsWithStats((a.min(2) < 170).astype(np.uint8))
    keep = (labels > 0) & (stats[labels, cv.CC_STAT_AREA] >= 3)
    glyph, occ = symbol(crop)
    y, x = np.where(keep)
    check = (
        cv.resize(a[y.min() : y.max() + 1, x.min() : x.max() + 1], (48, 72))
        if len(x) >= 5
        else np.full_like(glyph, 245)
    )
    assert np.array_equal(check, glyph)
    return a, keep.astype("uint8") * 255, glyph, occ


class Viewer:
    def __init__(self, folder, tile_backend="maa", refine_sides=False):
        self.folder = folder
        self.rows, archive = inputs(folder)
        if not self.rows:
            raise SystemExit(f"No PNG or JPEG frames found in {folder}")
        self.names = [r["file"].rsplit(".", 1)[0] for r in self.rows]
        self.z = zipfile.ZipFile(archive) if archive else None
        self.w = LiveWorker(ResourceSpec(res), tile_backend=tile_backend, refine_sides=refine_sides)
        self.last = -1
        self.tiles = []

    def close(self):
        if self.z:
            self.z.close()
        return self.w.close()

    def load(self, n):
        self.data = None
        self.tiles = []
        names = self.names
        group = names[n].split("/")[0]
        if self.last < 0 or n <= self.last or not names[self.last].startswith(group + "/"):
            self.last = next(i for i, v in enumerate(names) if v.startswith(group + "/")) - 1
            self.w.fast = FastRecognizer(self.w.recognizer)
        for k in range(self.last + 1, n + 1):
            row = self.rows[k]
            data = (
                self.z.read(row["file"])
                if self.z
                else (self.folder / Path(row["file"]).name).read_bytes()
            )
            if self.z and hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise ValueError("hash")
            expected = FRAME_FORMATS[Path(row["file"]).suffix.lower()]
            with Image.open(io.BytesIO(data), formats=(expected,)) as image:
                if k == n:
                    self.mime = image.get_format_mimetype()
                    self.raw = np.array(image.convert("RGB"))
            f = SimpleNamespace(
                frame_id=str(k),
                page_id="local",
                session_id="local",
                captured_at=datetime.fromisoformat(row["time"]),
                data=data,
            )
            s = self.w.fast_scan(f, (group, "local", 1, 0, 0))[0]
            if not self.w.vision.native.tasker.clear_cache():
                raise RuntimeError("cache")
            self.last = k
        self.data = data
        self.fields = []
        r = self.w.recognizer
        fields = [("hand", s["self"]["hand"])] + [
            ("discards." + seat, p["discards"]) for seat, p in s["players"].items()
        ]
        for key, field in fields:
            self.fields.append(
                dict(key=key, quad=r.layout.box(r.boxes[key]), status=field["status"])
            )
            for t in field["value"]:
                source = int(t["classification_source_frame_id"])
                self.tiles.append((key, t, source))
        out = []
        for key, t, src in self.tiles:
            score = t["confidence"]
            box = t["local_box"]
            out.append(
                dict(
                    key=key,
                    q=t["quad"],
                    box=box,
                    num=t["visible_index"] + 1,
                    code=t["value"],
                    score=score,
                    reason=t["reason"],
                    angle=t["orientation"],
                    side=t["horizontal"],
                    source=names[src],
                    cached=src != n,
                    low=abs(score - r.config["tile_threshold"]) < 0.04,
                )
            )
        edges = []
        if r.layout.profile == "pc":
            from majsoul.side_geometry import gradients

            for key in ("discards.left", "discards.right"):
                box = r.boxes[key]
                gx, gy = gradients(r.layout.image, box)
                rgb = np.stack([np.abs(gx), np.abs(gy), np.zeros_like(gy)], axis=2)
                edges.append(
                    dict(quad=r.layout.box(box), png=png(np.clip(rgb * 4, 0, 255).astype(np.uint8)))
                )
        return dict(
            edges=edges,
            refined=r.refine_sides,
            n=n,
            names=names,
            items=out,
            fields=self.fields,
            threshold=r.config["tile_threshold"],
            margin=r.config["tile_margin"],
            size=self.raw.shape[:2][::-1],
            stamp=row["time"],
        )

    def detail(self, index, rank):
        key, t, src = self.tiles[index]
        r = self.w.recognizer
        hand = key == "hand"
        q = np.array(t["quad"])
        lo = np.maximum(0, np.floor(q.min(0)).astype(int) - 8)
        hi = np.ceil(q.max(0)).astype(int) + 9
        raw = self.raw[lo[1] : hi[1], lo[0] : hi[0]]
        marked = raw.copy()
        cv.polylines(marked, [np.rint(q - lo).astype("int32")], True, (0, 255, 170), 1, cv.LINE_AA)
        face = rectify(r.layout.image, t["local_quad"], t["orientation"], hand)
        a, m, g, occ = stages(face)
        pics = [raw, marked, rectify(r.layout.image, t["local_quad"], 0, hand), face, a, m, g]
        cs = t["candidates"]
        info = {}
        if cs:
            c = cs[rank]
            temp = r.templates["hand" if hand else "table_face"][c["code"]]
            if c.get("preprocessing"):
                g = cv.GaussianBlur(g, (0, 0), 1)
                temp = cv.GaussianBlur(temp, (0, 0), 1)
            padded = cv.copyMakeBorder(g, 4, 4, 4, 4, cv.BORDER_CONSTANT, value=(245, 245, 245))
            resp = cv.matchTemplate(padded, temp, cv.TM_CCOEFF_NORMED)
            _, score, _, (x, y) = cv.minMaxLoc(resp)
            aligned = padded[y : y + 72, x : x + 48]
            delta = cv.absdiff(aligned, temp).max(2)
            heat = cv.cvtColor(cv.applyColorMap(delta, cv.COLORMAP_INFERNO), cv.COLOR_BGR2RGB)
            u = aligned.min(2) < 170
            v = temp.min(2) < 170
            overlay = np.full_like(temp, 23)
            overlay[u & v] = 235
            overlay[u & ~v] = [8, 205, 191]
            overlay[v & ~u] = [255, 104, 94]
            pics.extend([aligned, temp, heat, overlay])
            info = dict(offset=[x - 4, y - 4], cv=score)
        return dict(images=list(map(png, pics)), candidates=cs, occ=occ, **info)


def encode(x):
    return json.dumps(x, default=lambda y: y.item(), allow_nan=False).encode()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(2)
        super().setup()

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Host") != self.server.host or self.headers.get(
            "Sec-Fetch-Site", "none"
        ) not in ("none", "same-origin"):
            return self.send_error(403)
        try:
            v = self.server.viewer
            mime = "application/json"
            if self.path == "/":
                mime = "text/html; charset=utf-8"
                body = (home / "index.html").read_bytes()
            elif self.headers.get("X-Viewer") != "local":
                return self.send_error(403)
            elif (m := re.fullmatch("/frame/([0-9]{1,9})", self.path)) and int(m[1]) < len(v.rows):
                body = encode(v.load(int(m[1])))
            elif (m := re.fullmatch("/tile/([0-9]+)/([0-9]+)/([0-9]+)", self.path)) and int(
                m[1]
            ) == v.last:
                body = encode(v.detail(int(m[2]), int(m[3])))
            elif self.path == f"/png/{v.last}" and v.last >= 0 and v.data is not None:
                mime = v.mime
                body = v.data
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                "img-src data: blob:; frame-ancestors 'none'",
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            self.send_error(500)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=root / "tests/majsoul/data/pc")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--check", action="store_true", help="Replay all frames without HTTP")
    parser.add_argument("--opencv", action="store_true", help="Use R1 tile verification")
    parser.add_argument(
        "--edges", action="store_true", help="Experimental PC side-river refinement"
    )
    args = parser.parse_args()
    backend = "opencv" if args.opencv else "maa"
    if args.check:
        viewer = Viewer(args.folder.resolve(), backend, args.edges)
        count = 0
        try:
            for n in range(len(viewer.rows)):
                result = viewer.load(n)
                encode(result)
                for i in range(len(result["items"])):
                    encode(viewer.detail(i, 0))
                    count += 1
            print(f"{len(viewer.rows)} frames, {count} tiles")
        finally:
            print(viewer.close())
        raise SystemExit(0)
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.viewer = Viewer(args.folder.resolve(), backend, args.edges)
        server.host = "127.0.0.1:" + str(server.server_port)
        url = "http://" + server.host + "/"
        print(url, flush=True)
        try:
            if not args.quiet:
                webbrowser.open(url)
            server.timeout = 900
            server.handle_timeout = lambda: setattr(server, "done", True)
            while not getattr(server, "done", False):
                server.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            print(server.viewer.close())
