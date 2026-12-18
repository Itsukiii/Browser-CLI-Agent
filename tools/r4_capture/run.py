"""R4 local, read-only PNG recorder. Run with Python 3.12+."""

import argparse
import asyncio
import hashlib
import json
import math
import random
import shutil
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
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
    p.add_argument("--mib", type=int, default=512, help="PNG 总容量上限")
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
        schema="r4-capture-v1",
        hz=a.hz,
        jitter=a.jitter,
        seed=a.seed,
        seconds=a.seconds,
        mib=a.mib,
        frames=a.frames,
    )
    print(folder, HELP, sep="\n", flush=True)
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
            f = await provider.capture(a.target)
            end = time.monotonic()
            fid, geo, timings = provider.last_evidence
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
                reason = "png_limit"
                break
            if shutil.disk_usage(folder).free < 512 * MIB + len(f.data):
                reason = "free_space"
                break
            name = f"{count + 1:07d}.png"
            digest = save(folder / name, f.data)
            count += 1
            size += len(f.data)
            first = first or begin
            last = begin
            emit(
                "frame",
                file=name,
                sha256=digest,
                frame_id=fid,
                time=f.captured_at.isoformat(),
                start_ms=(begin - start) * 1000,
                end_ms=(end - start) * 1000,
                interval_ms=interval * 1000,
                capture_ms=(end - begin) * 1000,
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
                reason = "png_limit"
            await asyncio.sleep(0)
    except BaseException as exc:
        reason = type(exc).__name__
        raise
    finally:
        emit("end", reason=reason, count=count, png_bytes=size)
        status()
        print("结束", reason, flush=True)


async def main(a):
    from bca.core.browser import BrowserCaptureProvider, BrowserSession
    from bca.core.browser.geometry import measure_geometry

    session = BrowserSession(f"http://127.0.0.1:{a.port}")
    provider = BrowserCaptureProvider(session)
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
