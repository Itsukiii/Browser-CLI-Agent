"""Owned-window setup only; actual fresh capture remains the admission authority."""

import asyncio
import ctypes
import math
import time

from bca.lite.vision_types import VisionError
from examples.browser_end_to_end import evaluate
from tests.lite.test_real_addendum import TITLE, desktop_key, metrics


async def restore_baseline_window(session, target, trace, *, expected_window=None):
    if session.page_id != target:
        raise VisionError("window target mismatch")
    before = await session.connection.send("Browser.getWindowForTarget", {"targetId": target})
    trace["before"] = dict(window=before, metrics=await metrics(session))
    if expected_window is not None and before["windowId"] != expected_window:
        raise VisionError("window changed since zoom readback")
    # The historical baseline was desktop-sized. Maximize only this owned
    # window AFTER desktop_key (which restores a window before sending keys).
    request = dict(windowId=before["windowId"], bounds=dict(windowState="maximized"))
    trace["request"] = request
    await session.connection.send("Browser.setWindowBounds", request)
    await asyncio.sleep(0.4)
    after = await session.connection.send("Browser.getWindowForTarget", {"targetId": target})
    trace["after"] = dict(window=after, metrics=await metrics(session))
    if after["windowId"] != before["windowId"] or session.page_id != target:
        raise VisionError("window identity changed")


def validate_zoom(trace):
    """Caller persists raw measurements first; reject without issuing more keys."""
    baseline, actual = trace["baseline"], trace["actual"]
    ratio = actual["runtime"]["dpr"] / baseline["runtime"]["dpr"]
    before = baseline["layout"]["cssVisualViewport"]["zoom"]
    after = actual["layout"]["cssVisualViewport"]["zoom"]
    if not (
        math.isfinite(ratio)
        and abs(ratio - 0.8) < 0.01
        and math.isclose(before, 1.0, abs_tol=1e-6)
        and math.isclose(after, 0.8, abs_tol=1e-6)
    ):
        raise VisionError(
            f"desktop zoom mismatch: ratio={ratio}, baseline={before}, actual={after}"
        )


def foreground_identity():
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = ctypes.c_void_p
    hwnd = u.GetForegroundWindow()
    title = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(ctypes.c_void_p(hwnd), title, 512)
    return dict(hwnd=hwnd, title=title.value, owned=title.value.startswith(TITLE))


async def settle_zoom80(session, target, document_url, trace, *, samples=20, interval=0.1):
    """One dispatch per step; bounded passive sampling, no key or action retry."""
    if not 2 <= samples <= 20 or not 0 <= interval <= 0.1:
        raise VisionError("invalid readback bounds")
    binding = (session.page_id, session.session_id, session.generation)
    trace.update(target=target, binding=list(binding), steps=[])

    async def read(item):
        item.update(at=time.monotonic(), foreground=foreground_identity())
        item["window"] = await session.connection.send(
            "Browser.getWindowForTarget", {"targetId": target}
        )
        item["metrics"] = await metrics(session)
        item["document"] = await evaluate(session, "location.href")
        item["binding"] = [session.page_id, session.session_id, session.generation]
        return item

    def identity(item, window_id):
        if (
            (session.page_id, session.session_id, session.generation) != binding
            or tuple(item["binding"]) != binding
            or binding[0] != target
            or item["window"]["windowId"] != window_id
            or item["document"] != document_url
            or not item["foreground"]["owned"]
        ):
            raise VisionError("zoom readback identity drift")

    def values(item):
        m = item["metrics"]
        dpr, zoom = m["runtime"]["dpr"], m["layout"]["cssVisualViewport"]["zoom"]
        if any(type(v) not in (float, int) or not math.isfinite(v) or v <= 0 for v in (dpr, zoom)):
            raise VisionError("non-finite/invalid zoom readback")
        return dpr, zoom

    try:
        async with asyncio.timeout(3):
            trace["initial"] = {}
            await read(trace["initial"])
        initial = trace["initial"]
        window_id = initial["window"]["windowId"]
        identity(initial, window_id)
        dpr, zoom = values(initial)
        base_dpr = dpr / zoom
        for key, expected in ((0x30, 1.0), (0xBD, 0.9), (0xBD, 0.8)):
            step = dict(key=key, expected=expected, samples=[], sent=False)
            trace["steps"].append(step)
            identity(trace.get("last", initial), window_id)
            step["dispatch_at"] = time.monotonic()
            step["dispatch"] = desktop_key(key)
            step["sent"] = True
            consecutive = 0
            previous = None
            async with asyncio.timeout(3):
                for _ in range(samples):
                    item = {}
                    step["samples"].append(item)
                    await read(item)
                    identity(item, window_id)
                    current_dpr, current_zoom = values(item)
                    item["ratio"] = current_dpr / base_dpr
                    item["matches"] = (
                        math.isclose(current_zoom, expected, abs_tol=1e-6)
                        and abs(item["ratio"] - expected) < 0.01
                    )
                    signature = (
                        current_dpr,
                        current_zoom,
                        item["window"]["bounds"],
                        item["metrics"]["layout"]["cssLayoutViewport"],
                    )
                    consecutive = (
                        (consecutive + 1 if signature == previous else 1) if item["matches"] else 0
                    )
                    item["consecutive"] = consecutive
                    previous = signature
                    if consecutive >= 2:
                        step["settled"] = True
                        trace["last"] = item
                        if expected == 1:
                            base_dpr = current_dpr
                            trace["baseline"] = item["metrics"]
                        break
                    await asyncio.sleep(interval)
                else:
                    raise VisionError(f"zoom readback exhausted at {expected}: {samples} samples")
        trace["actual"] = trace["last"]["metrics"]
        validate_zoom(trace)
    except BaseException as exc:
        trace["error"] = dict(type=type(exc).__name__, message=str(exc))
        raise
