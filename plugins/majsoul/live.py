"""Experimental read-only live CLI; no input provider or page mutation."""

import argparse
import asyncio
import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from urllib.parse import urlsplit

from bca.core.browser import BrowserCaptureProvider, BrowserSession
from bca.core.browser.geometry import measure_geometry
from bca.lite.vision_resources import OCRModelSpec, ResourceSpec


def endpoint(value):
    u = urlsplit(value)
    if (
        u.scheme not in ("http", "https")
        or u.hostname not in ("127.0.0.1", "localhost", "::1")
        or u.username
        or u.password
    ):
        raise argparse.ArgumentTypeError("CDP endpoint must be loopback HTTP(S)")
    return value


async def run(args):
    from .live_worker import LiveWorker

    session = BrowserSession(args.endpoint)
    capture = BrowserCaptureProvider(session)
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="majsoul-native")
    loop = asyncio.get_running_loop()
    worker = dashboard = None
    full_worker = None
    full_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="majsoul-full")
    full_future = None
    latest_full = None
    full_frame = None
    full_epoch = None
    next_full = 0.0
    quitting, enabled = asyncio.Event(), asyncio.Event()
    enabled.set()
    commands = None
    terminal = None
    control_epoch = 0
    if not args.scans and not args.list_targets:
        from bca.lite.terminal import PromptTerminal

        terminal = PromptTerminal()

    async def say(text):
        if terminal:
            await terminal.write(text)
        else:
            print(text, flush=True)

    async def read_commands():
        nonlocal control_epoch
        while not quitting.is_set():
            try:
                command = (await terminal.read("observe> ")).strip().lower()
            except (EOFError, KeyboardInterrupt):
                command = "quit"
            if command == "quit":
                quitting.set()
                enabled.set()
            elif command == "stop":
                control_epoch += 1
                enabled.clear()
                if dashboard:
                    dashboard.set_status("stopped")
                await say("Stopped; in-flight scan will drain without publishing.")
            elif command == "resume":
                enabled.set()
                if dashboard:
                    dashboard.set_status("running")
            else:
                await say("Read-only: stop | resume | quit")

    try:
        await session.connect()
        if args.list_targets:
            for t in await session.list_targets():
                if t.type == "page":
                    await say(json.dumps(dict(id=t.target_id, host=urlsplit(t.url).hostname)))
            return
        if not args.target or not args.model or not args.manifest:
            raise ValueError("exact --target, --model and --manifest required")
        await session.bind(args.target)
        await capture.start()
        spec = ResourceSpec(
            Path(str(files("majsoul").joinpath("res"))).resolve(),
            OCRModelSpec(args.model.resolve(), args.manifest.resolve()),
        )
        initialization = loop.run_in_executor(pool, LiveWorker, spec)
        try:
            worker = await asyncio.shield(initialization)
        except asyncio.CancelledError:
            worker = await initialization
            raise
        full_initialization = loop.run_in_executor(full_pool, LiveWorker, spec)
        try:
            full_worker = await asyncio.shield(full_initialization)
        except asyncio.CancelledError:
            full_worker = await full_initialization
            raise
        if args.debug_web:
            from .debug_web import Dashboard

            dashboard = Dashboard(port=args.debug_port)
            dashboard.start()
            dashboard.set_status("running")
            await say(f"Debug only / Read-only: http://127.0.0.1:{args.debug_port}")
        if terminal:
            commands = asyncio.create_task(read_commands())
        seq = 0
        failures = discarded = 0
        started = time.perf_counter()
        while not quitting.is_set():
            await enabled.wait()
            if quitting.is_set():
                break
            begin = time.perf_counter()
            scan_epoch = control_epoch
            generation = session.generation
            sample = await capture.capture_rgb(args.target)
            frame = sample.frame
            captured = time.perf_counter()
            evidence = capture.last_evidence
            if evidence is None or evidence[0] != frame.frame_id:
                raise RuntimeError("capture evidence identity missing")
            geometry = evidence[1]
            binding = (frame.page_id, frame.session_id, generation, geometry, scan_epoch)
            if scan_epoch != control_epoch or quitting.is_set():
                discarded += 1
                continue
            if full_epoch != (binding, control_epoch):
                latest_full = None
            if full_future is not None and full_future.done():
                full_state, _, full_timing, full_at = full_future.result()
                if full_epoch == (binding, control_epoch):
                    latest_full = dict(
                        state=full_state,
                        timing=full_timing,
                        frame_id=full_frame.frame_id,
                        captured_at=full_frame.captured_at.isoformat(),
                        recognized_at=full_at,
                    )
                full_future = None
            if full_future is None and time.perf_counter() >= next_full:
                full_frame, full_epoch = frame, (binding, control_epoch)
                full_future = loop.run_in_executor(full_pool, full_worker.scan, sample, False)
                next_full = time.perf_counter() + 10
            state, annotated, timing, recognized_at = await loop.run_in_executor(
                pool, worker.fast_scan, sample, binding
            )
            del sample
            timing.update(evidence[2])
            current = await measure_geometry(session)
            if generation != session.generation or current != geometry:
                raise RuntimeError("binding/document/geometry changed; completed frame discarded")
            if scan_epoch != control_epoch or not enabled.is_set() or quitting.is_set():
                discarded += 1
                continue
            seq += 1
            timing.update(
                capture_ms=(captured - begin) * 1000,
                publish_ms=None,
                end_to_end_ms=(time.perf_counter() - begin) * 1000,
                completed_hz=seq / (time.perf_counter() - started),
            )
            published_at = datetime.now(UTC).isoformat()
            for domain in state["domains"].values():
                domain["published_at"] = published_at
            geo = asdict(geometry)
            geo["document"] = hashlib.sha256(repr(geometry.document).encode()).hexdigest()
            snapshot = dict(
                scan_seq=seq,
                state=state,
                full=latest_full,
                timing=timing,
                status="running",
                counters=dict(success=seq, failed=failures, discarded=discarded, queued=0),
                source=dict(
                    frame_id=frame.frame_id,
                    target=frame.page_id,
                    session=frame.session_id,
                    generation=generation,
                    viewport=asdict(frame.viewport),
                    geometry=geo,
                ),
                captured_at=frame.captured_at.isoformat(),
                recognized_at=recognized_at,
                published_at=datetime.now(UTC).isoformat(),
            )
            publish_begin = time.perf_counter()
            if dashboard:
                if not dashboard.publish(snapshot, frame.data, annotated):
                    await say("Dashboard memory budget exceeded; snapshot not displayed")
            timing["publish_ms"] = (time.perf_counter() - publish_begin) * 1000
            timing["complete_s"] = time.perf_counter() - started
            timing["end_to_end_ms"] = (time.perf_counter() - begin) * 1000
            await say(
                json.dumps(
                    dict(
                        scan_seq=seq,
                        frame_id=frame.frame_id,
                        full_frame_id=latest_full["frame_id"] if latest_full else None,
                        rivers={
                            k: [t["value"] for t in p["discards"]["value"]]
                            for k, p in state["players"].items()
                        },
                        hand=[t["value"] for t in state["self"]["hand"]["value"]],
                        domains=state["domains"],
                        timing=timing,
                    )
                )
            )
            if args.scans and seq >= args.scans:
                break
    except Exception as exc:
        if dashboard:
            dashboard.set_status("error" if session.is_ready else "disconnected", str(exc))
        raise
    finally:
        if commands:
            commands.cancel()
            await asyncio.gather(commands, return_exceptions=True)
        # Executor FIFO drains any in-flight scan before closing on its owner thread.
        if worker:
            try:
                report = await asyncio.shield(loop.run_in_executor(pool, worker.close))
                await say("Native close: " + json.dumps(report))
            except BaseException as exc:
                print(f"Native release unconfirmed: {type(exc).__name__}; terminating", flush=True)
                os._exit(3)
        if full_worker:
            try:
                full_report = await asyncio.shield(
                    loop.run_in_executor(full_pool, full_worker.close)
                )
                await say("Full native close: " + json.dumps(full_report))
            except BaseException:
                os._exit(3)
        full_pool.shutdown(wait=True)
        if dashboard:
            dashboard.close()
        await capture.close()
        await session.close()
        pool.shutdown(wait=True)
        await say(f"CDP closed pending={session.connection.pending_count}; Target preserved")


def main(argv=None):
    p = argparse.ArgumentParser(description="Experimental Mahjong Soul read-only Observer")
    p.add_argument("--endpoint", type=endpoint, default="http://127.0.0.1:9341")
    p.add_argument("--list-targets", action="store_true")
    p.add_argument("--target")
    p.add_argument("--model", type=Path)
    p.add_argument("--manifest", type=Path)
    p.add_argument("--debug-web", action="store_true")
    p.add_argument("--debug-port", type=int, default=8765)
    p.add_argument(
        "--scans", type=int, default=0, help="bounded noninteractive scans; 0 is interactive"
    )
    args = p.parse_args(argv)
    if args.scans < 0 or not 0 < args.debug_port < 65536:
        p.error("invalid scan count or port")
    try:
        asyncio.run(run(args))
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print(f"Observer error: {type(exc).__name__}: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
