"""Windows-only owned Quiz screenshot isolation and installed CLI view-size recording."""

import asyncio
import base64
import ctypes
import json
import sys
import threading
import time
from pathlib import Path

from bca.core.browser import BrowserSession
from bca.lite.quiz_assets import quiz_html, quiz_vision_bundle
from bca.lite.quiz_page import serve_quiz
from examples.browser_end_to_end import evaluate

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def windows(parent=None):
    out = []

    def cb(h, _):
        name = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, name, 256)
        title = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(h, title, 256)
        r = (ctypes.c_long * 4)()
        u.GetWindowRect(h, r)
        out.append(dict(hwnd=h, cls=name.value, title=title.value, rect=list(r)))
        return True

    c = CB(cb)
    if parent:
        u.EnumChildWindows(ctypes.c_void_p(parent), c, 0)
    else:
        u.EnumWindows(c, 0)
    return out


async def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    s = BrowserSession("http://127.0.0.1:9341")
    await s.connect()
    target = None
    report = []
    try:
        with quiz_vision_bundle() as bundle:
            async with serve_quiz(quiz_html(bundle)) as url:
                target = (
                    await s.connection.send("Target.createTarget", {"url": url, "newWindow": True})
                )["targetId"]
                await s.bind(target)
                await evaluate(s, "document.title='BCA-flicker-isolation'")
                await s.send("Page.bringToFront")
                await asyncio.sleep(1)
                top = next(x for x in windows() if "BCA-flicker-isolation" in x["title"])
                hwnd = top["hwnd"]
                modes = (
                    ("native",)
                    if "--native" in sys.argv
                    else ("idle", "surface", "window", "matched")
                )
                for mode in modes:
                    params = dict(width=960, height=640, deviceScaleFactor=2, mobile=False)
                    if mode == "matched":
                        # Windows native scale of this owned browser window.
                        dpi = u.GetDpiForWindow(ctypes.c_void_p(hwnd)) / 96
                        params.update(scale=2 / dpi, dontSetVisibleSize=True)
                    await s.send("Emulation.setDeviceMetricsOverride", params)
                    if mode == "native":
                        from bca.lite.cli_session import configure_quiz_view

                        await s.send("Emulation.clearDeviceMetricsOverride")
                        native_dpr = await configure_quiz_view(s)
                        params = dict(
                            native_dpr=native_dpr, width=960, height=640, deviceScaleFactor=0
                        )
                    if mode == "matched":
                        await s.send(
                            "Emulation.setVisibleSize",
                            {"width": int(960 * 2 / dpi), "height": int(640 * 2 / dpi)},
                        )
                    await asyncio.sleep(0.5)
                    samples = []
                    stop = threading.Event()

                    def poll(stop=stop, samples=samples):
                        while not stop.is_set():
                            samples.append({"t": time.perf_counter(), "windows": windows(hwnd)})
                            time.sleep(0.005)

                    thread = threading.Thread(target=poll)
                    thread.start()
                    events = []
                    try:
                        for i in range(5):
                            t = time.perf_counter()
                            if mode != "idle":
                                response = await s.send(
                                    "Page.captureScreenshot",
                                    {
                                        "format": "png",
                                        "fromSurface": mode != "window",
                                        "captureBeyondViewport": False,
                                    },
                                )
                                (out / f"{mode}-{i}.png").write_bytes(
                                    base64.b64decode(response["data"])
                                )
                            events.append([t, time.perf_counter()])
                            await asyncio.sleep(0.75)
                    finally:
                        stop.set()
                        thread.join()
                    report.append(
                        dict(
                            mode=mode,
                            params=params,
                            top=top,
                            samples=samples,
                            events=events,
                            geometry=await evaluate(
                                s, "({w:innerWidth,h:innerHeight,dpr:devicePixelRatio})"
                            ),
                        )
                    )
                    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    finally:
        if target:
            await s.connection.send("Target.closeTarget", {"targetId": target})
        await s.close()


async def cli():
    from tests.lite.quiz_cli_probe import run

    output = Path(sys.argv[1])
    existing = {w["hwnd"] for w in windows()}
    samples = []
    stop = threading.Event()

    def poll():
        while not stop.is_set():
            for w in windows():
                if w["hwnd"] not in existing and w["cls"] == "Chrome_WidgetWin_1":
                    for child in windows(w["hwnd"]):
                        if child["cls"] == "Chrome_RenderWidgetHostHWND":
                            samples.append(dict(t=time.perf_counter(), **child))
            time.sleep(0.005)

    thread = threading.Thread(target=poll)
    thread.start()
    try:
        await run(output)
    finally:
        stop.set()
        thread.join()
        (output / "render-window.json").write_text(json.dumps(samples), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(cli() if "--cli" in sys.argv else main())
