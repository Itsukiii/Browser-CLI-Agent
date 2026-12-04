"""Owned-window setup only; actual fresh capture remains the admission authority."""

import asyncio
import math

from bca.lite.vision_types import VisionError
from tests.lite.test_real_addendum import metrics


async def restore_baseline_window(session, target, trace):
    if session.page_id != target:
        raise VisionError("window target mismatch")
    before = await session.connection.send("Browser.getWindowForTarget", {"targetId": target})
    trace["before"] = dict(window=before, metrics=await metrics(session))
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
