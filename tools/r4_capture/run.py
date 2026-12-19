"""R4 local, read-only PNG/JPEG recorder. Run with Python 3.12+."""

import argparse
import asyncio
import base64
import hashlib
import json
import math
import random
import shutil
import sys
import threading
import time
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


HELP = "start 开始/恢复 | pause 暂停 | hz 2 | jitter 10 | mark 标签 | status 状态 | quit"
MIB = 1024**2


def number(v, low, high):
    n = float(v)
    if not low <= n <= high:
        raise ValueError
    return n


def options(argv=None):
    p = argparse.ArgumentParser(description="雀魂 R4 本地采样")
    p.add_argument("--port", type=int, default=9341)
    p.add_argument("--list", action="store_true")
    p.add_argument("--target", help="精确 Target ID，省略时按序号选择")
    p.add_argument("--out", type=Path, default=ROOT.parent / "R4-private")
    p.add_argument("--hz", type=float, default=2)
    p.add_argument("--jitter", type=float, default=0, help="周期抖动百分比 0–50")
    p.add_argument("--seconds", type=int, default=120, help="首次开始后的总秒数，含暂停")
    p.add_argument("--mib", type=int, default=512, help="图片总容量上限")
    p.add_argument("--format", choices=("png", "jpeg"), default="png")
    p.add_argument("--fast-png", action="store_true", help="快速无损 PNG，文件通常更大")
    p.add_argument("--quality", type=int, help="JPEG 质量 1–100，默认 95")
    p.add_argument("--frames", type=int, default=1000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--auto", action="store_true", help="指定 --target 后自动开始，按限制结束")
    p.add_argument("--game-only", action="store_true", help="仅允许雀魂中文服页面")
    a = p.parse_args(argv)
    if not (
        0 < a.port < 65536
        and 0.1 <= a.hz <= 30
        and 0 <= a.jitter <= 50
        and min(a.seconds, a.frames, a.mib) > 0
    ):
        p.error("检查端口、采样率 0.1–30、抖动 0–50 及正整数上限")
    if a.auto and not a.target:
        p.error("--auto 需要 --target")
    if a.fast_png and a.format != "png":
        p.error("--fast-png 仅适用于 PNG")
    if a.format == "jpeg" and a.quality is None:
        a.quality = 95
    if a.quality is not None and (a.format != "jpeg" or not 1 <= a.quality <= 100):
        p.error("--quality 仅适用于 JPEG，取值 1–100")
    if a.out.resolve().is_relative_to(ROOT):
        p.error("请把私有原图保存在仓库外")
    return a


def save(path, data):
    tmp = path.with_suffix(".part")
    try:
        tmp.write_bytes(data)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return hashlib.sha256(data).hexdigest()


class RecordedJPEG(NamedTuple):
    frame_id: str
    captured_at: datetime
    data: bytes
    width: int
    height: int


def verify_jpeg(encoded, geo, quality):
    """Keep Edge's original bytes unless the surface includes scrollbars."""
    from PIL import Image

    if not isinstance(encoded, str) or len(encoded) > 16_000_000:
        raise ValueError("missing or oversized screenshot")
    data = base64.b64decode(encoded, validate=True)
    if not data.startswith(b"\xff\xd8\xff") or not data.endswith(b"\xff\xd9"):
        raise ValueError("incomplete JPEG")
    with Image.open(BytesIO(data), formats=("JPEG",)) as pixels:
        w, h = pixels.size
        if w * h > 16_000_000 or getattr(pixels, "n_frames", 1) != 1:
            raise ValueError("invalid screenshot dimensions or frame count")
        pixels.load()
        sw, sh = geo.surface_size
        width = min(w, math.floor(geo.width * w / sw + 1e-9))
        height = min(h, math.floor(geo.height * h / sh + 1e-9))
        if min(width, height) <= 0:
            raise ValueError("empty content viewport")
        cropped = (width, height) != (w, h)
        if cropped:
            buf = BytesIO()
            with pixels.crop((0, 0, width, height)) as content:
                content.save(buf, "JPEG", quality=quality, subsampling=0)
            data = buf.getvalue()
    return data, width, height, cropped


async def capture_jpeg(session, target, quality):
    """Recorder-only CDP experiment. It cannot supply observations to the executor."""
    from bca.core.browser.geometry import measure_geometry

    generation = session.generation

    def check():
        if not session.is_ready or session.page_id != target or session.generation != generation:
            raise RuntimeError("capture binding changed")

    async with asyncio.timeout(10):
        check()
        t0 = time.perf_counter()
        pre, post = {}, {}
        before = await measure_geometry(session, timings=pre)
        check()
        t1 = time.perf_counter()
        response = await session.send(
            "Page.captureScreenshot",
            {
                "format": "jpeg",
                "quality": quality,
                "fromSurface": True,
                "captureBeyondViewport": False,
            },
        )
        captured_at = datetime.now(UTC)
        t2 = time.perf_counter()
        check()
        data, width, height, cropped = await asyncio.to_thread(
            verify_jpeg, response.get("data"), before, quality
        )
        check()
        t3 = time.perf_counter()
        after = await measure_geometry(session, timings=post)
        check()
        if before != after:
            raise RuntimeError("document or viewport changed during screenshot")
        timings = dict(
            geometry_rpc_count=4,
            layout_rpc_ms=pre["layout_rpc_ms"] + post["layout_rpc_ms"],
            runtime_rpc_ms=pre["runtime_rpc_ms"] + post["runtime_rpc_ms"],
            geometry_before_ms=(t1 - t0) * 1000,
            screenshot_rpc_ms=(t2 - t1) * 1000,
            jpeg_validate_crop_ms=(t3 - t2) * 1000,
            geometry_after_ms=(time.perf_counter() - t3) * 1000,
            crop_reencoded=cropped,
        )
        frame = RecordedJPEG(str(uuid4()), captured_at, data, width, height)
        return frame, (frame.frame_id, before, timings)


async def record(a, session, provider, initial, folder, log, interactive=True):
    loop = asyncio.get_running_loop()
    rng = random.Random(a.seed)
    wake = asyncio.Event()
    start = time.monotonic()
    generation = session.generation
    deadline = math.inf
    next_at = start
    active = False
    reason = ""
    epoch = count = size = 0
    first = last = None
    jpeg = a.format == "jpeg"
    suffix = "jpg" if jpeg else "png"
    limit_reason = "image_limit" if jpeg else "png_limit"

    def emit(event, **data):
        print(
            json.dumps(
                dict(
                    event=event, ms=round((time.monotonic() - start) * 1000, 3), epoch=epoch, **data
                ),
                ensure_ascii=False,
            ),
            file=log,
            flush=True,
        )

    def status():
        hz = (count - 1) / (last - first) if count > 1 and last > first else 0
        print(
            f"{'采集中' if active else '暂停'} | {count} 帧 | {size / MIB:.1f} MiB "
            f"| 目标 {a.hz:g} Hz | 全程含暂停 {hz:.2f} Hz",
            flush=True,
        )
        if count:
            avg = size / count
            print(
                f"平均 {avg / 1024:.0f} KiB/帧   ·   "
                f"按目标频率约 {avg * a.hz * 60 / MIB:.1f} MiB/分钟",
                flush=True,
            )

    def command(line):
        nonlocal epoch, next_at, active, deadline, reason
        if reason:
            return
        cmd, _, v = line.strip().partition(" ")
        now = time.monotonic()
        try:
            if cmd in ("start", "resume") and not active:
                active = True
                epoch += 1
                next_at = now
                deadline = min(deadline, now + a.seconds)
            elif cmd in ("pause", "stop") and active:
                active = False
                epoch += 1
            elif cmd == "quit":
                reason = "quit"
            elif cmd == "hz":
                a.hz = number(v, 0.1, 30)
                next_at = now + 1 / a.hz
            elif cmd == "jitter":
                a.jitter = number(v, 0, 50)
            elif cmd == "mark" and v.strip():
                emit("mark", label=v.strip()[:100], previous=count)
                print("已标记", count, flush=True)
                return
            elif cmd == "status":
                status()
                return
            else:
                raise ValueError
        except ValueError:
            print(HELP, flush=True)
            return
        emit(cmd, hz=a.hz, jitter=a.jitter)
        wake.set()
        status()

    def reader():
        for line in sys.stdin:
            if loop.is_closed():
                return
            loop.call_soon_threadsafe(command, line)
            if line.strip() == "quit":
                return
        if not a.auto and not loop.is_closed():
            loop.call_soon_threadsafe(command, "quit")

    emit(
        "config",
        schema="r4-capture-v2" if jpeg else "r4-capture-v1",
        format=a.format,
        fast_png=a.fast_png,
        quality=a.quality,
        hz=a.hz,
        jitter=a.jitter,
        seed=a.seed,
        seconds=a.seconds,
        mib=a.mib,
        frames=a.frames,
    )
    print(folder, HELP, sep="\n", flush=True)
    if a.fast_png:
        print("快速 PNG · 无损，文件通常更大，请留意容量上限", flush=True)
    if a.auto:
        command("start")
    if interactive:
        threading.Thread(target=reader, daemon=True).start()
    try:
        while not reason:
            now = time.monotonic()
            if now >= deadline:
                reason = "duration"
                break
            if not active or now < next_at:
                wake.clear()
                try:
                    await asyncio.wait_for(
                        wake.wait(), min(deadline, next_at if active else math.inf) - now
                    )
                except TimeoutError:
                    pass
                continue
            if shutil.disk_usage(folder).free < 512 * MIB + size / max(count, 1):
                reason = "free_space"
                break
            ticket = epoch
            begin = time.monotonic()
            interval = (1 + rng.uniform(-1, 1) * a.jitter / 100) / a.hz
            next_at = begin + interval
            if jpeg:
                f, evidence = await capture_jpeg(session, a.target, a.quality)
            else:
                f = await provider.capture(a.target)
                evidence = provider.last_evidence
            end = time.monotonic()
            fid, geo, timings = evidence
            if (
                fid != f.frame_id
                or geo.document != initial.document
                or session.generation != generation
            ):
                reason = "document_changed"
                break
            if ticket != epoch or reason or end >= deadline:
                emit(
                    "discard",
                    cause=reason or ("duration" if end >= deadline else "control"),
                    capture_epoch=ticket,
                )
                continue
            if size + len(f.data) > a.mib * MIB:
                reason = limit_reason
                break
            if shutil.disk_usage(folder).free < 512 * MIB + len(f.data):
                reason = "free_space"
                break
            name = f"{count + 1:07d}.{suffix}"
            save_started = time.perf_counter()
            digest = save(folder / name, f.data)
            save_ms = (time.perf_counter() - save_started) * 1000
            count += 1
            size += len(f.data)
            first = first or begin
            last = begin
            emit(
                "frame",
                file=name,
                format=a.format,
                fast_png=a.fast_png,
                quality=a.quality,
                sha256=digest,
                frame_id=fid,
                time=f.captured_at.isoformat(),
                start_ms=(begin - start) * 1000,
                end_ms=(end - start) * 1000,
                interval_ms=interval * 1000,
                capture_ms=(end - begin) * 1000,
                save_ms=save_ms,
                bytes=len(f.data),
                width=f.width,
                height=f.height,
                dpr=geo.dpr,
                zoom=geo.zoom,
                **timings,
            )
            if a.game_only or count == 1 or count % 10 == 0:
                status()
            if count >= a.frames:
                reason = "frames"
            elif size >= a.mib * MIB:
                reason = limit_reason
            await asyncio.sleep(0)
    except BaseException as exc:
        reason = type(exc).__name__
        raise
    finally:
        emit("end", reason=reason, count=count, image_bytes=size, png_bytes=0 if jpeg else size)
        status()
        print("结束", reason, flush=True)


async def main(a):
    from bca.core.browser import BrowserCaptureProvider, BrowserSession
    from bca.core.browser.geometry import measure_geometry

    session = BrowserSession(f"http://127.0.0.1:{a.port}")
    provider = BrowserCaptureProvider(session, fast_png=a.fast_png)
    try:
        await session.connect()
        pages = [
            p
            for p in await session.list_targets()
            if p.type == "page" and urlsplit(p.url).scheme in ("http", "https")
        ]
        for i, p in enumerate(pages, 1):
            print(i, urlsplit(p.url).hostname, p.target_id)
        if a.list:
            return
        if not pages:
            raise ValueError("没有可采集的网页")
        if not a.target:
            i = int(input("选择游戏页面序号，输入 0 取消 > "))
            if not i:
                return
            if not 1 <= i <= len(pages):
                raise ValueError("无效序号")
            a.target = pages[i - 1].target_id
        page = next((p for p in pages if p.target_id == a.target), None)
        if not page:
            raise ValueError("目标不在当前页面列表中")
        if a.game_only and not page.url.startswith("https://game.maj-soul.com/"):
            raise ValueError("请重新选择雀魂页面")
        await session.bind(a.target)
        await provider.start()
        initial = await measure_geometry(session)
        if initial.document[0] != page.url:
            raise RuntimeError("页面已变化")
        folder = a.out.resolve() / (datetime.now(UTC).strftime("%Y%m%d-%H%M%SZ-") + uuid4().hex[:8])
        folder.mkdir(parents=True, exist_ok=False)
        with (folder / "events.jsonl").open("x", encoding="utf8") as log:
            await record(a, session, provider, initial, folder, log)
    finally:
        await provider.close()
        await session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main(options()))
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print("采集停止", type(e).__name__, "请检查调试端口、页面选择和输出目录。", file=sys.stderr)
        sys.exit(1)
