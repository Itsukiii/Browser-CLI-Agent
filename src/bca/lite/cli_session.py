"""Application ownership only: explicit target -> accepted Coordinator -> ordered close."""

from __future__ import annotations

import asyncio
import json
import sys
from contextlib import AsyncExitStack, ExitStack
from typing import TYPE_CHECKING
from urllib.parse import quote, urlsplit

from bca.core.browser import BrowserCaptureProvider, BrowserInputProvider, BrowserSession

from .cli_config import Settings

if TYPE_CHECKING:
    from .observation import ObservationCoordinator

# A release failure must not let Python destructors retry unknown native handles.
# The executable terminates this process with code 3; embedders must do likewise.
_RETAINED: list[object] = []


async def configure_quiz_view(session: BrowserSession) -> float:
    """Fix CSS size without overriding the platform DPR or input scale."""
    from bca.core.browser.geometry import measure_geometry

    initial = await measure_geometry(session)
    native_scale = initial.dpr / initial.zoom
    await session.send(
        "Emulation.setDeviceMetricsOverride",
        {"width": 960, "height": 640, "deviceScaleFactor": 0, "mobile": False},
    )
    # With native DPR, Chromium's surface capture uses dpfactor=1: its
    # temporary widget size/scale already equal the normal visible view.
    # Non-unit emulation scale would also alter CDP input hit testing.
    return native_scale


class UnreleasedNativeError(RuntimeError):
    """Dependencies retained; process termination is required, not normal loop shutdown."""


async def list_targets(settings: Settings) -> None:
    session = BrowserSession(settings.endpoint)
    try:
        await session.connect()
        for target in await session.list_targets():
            if target.type == "page":
                # Deliberately omit titles, URL paths/query and credentials.
                print(
                    json.dumps(
                        {
                            "id": target.target_id,
                            "type": target.type,
                            "host": urlsplit(target.url).hostname,
                        },
                        ensure_ascii=True,
                    )
                )
    finally:
        await session.close()


async def run(
    settings: Settings, *, check: bool, once: bool, create_fixture: bool, create_quiz: bool = False
) -> None:
    from .bridge import CDPBridge
    from .fixture import FixturePlugin, fixture_bundle, fixture_html
    from .observation import ObservationCoordinator
    from .plugin import BusinessPlugin
    from .quiz_assets import quiz_html, quiz_vision_bundle
    from .quiz_flow import QuizAnswerFlow, QuizSessionPlugin
    from .vision import MaaVisionFacade
    from .vision_resources import OCRModelSpec, ResourceSpec
    from .vision_types import RecognitionStatus

    stack = ExitStack()
    page_stack = AsyncExitStack()
    session = BrowserSession(settings.endpoint, request_timeout=settings.callback_timeout)
    capture, inputs = BrowserCaptureProvider(session), BrowserInputProvider(session)
    coordinator: ObservationCoordinator | None = None
    owned: str | None = None
    released = True
    try:
        bundle = stack.enter_context(
            quiz_vision_bundle() if settings.plugin == "quiz" else fixture_bundle()
        )
        if settings.model is None or settings.manifest is None:
            raise ValueError("plugin requires explicit --model and --manifest; no download")
        model = OCRModelSpec(settings.model, settings.manifest)
        await asyncio.to_thread(model.verify)
        resources = ResourceSpec(bundle, model)
        plugin: BusinessPlugin = FixturePlugin(resources, roi=settings.roi)
        quiz_plugin: QuizSessionPlugin | None = None
        document = ""
        quiz_dpr = 2.0
        if check:
            print(
                f"Config and {settings.plugin} resources valid; OCR provenance and SHA256 verified."
            )
            return
        terminal = None
        if not once:
            if not sys.stdin.isatty() or not sys.stdout.isatty():
                raise ValueError("interactive mode requires a terminal; use --once/--check")
            from .terminal import PromptTerminal

            terminal = PromptTerminal()
            # CLI owns this process. Native stdout bypasses the editable renderer;
            # normalized Coordinator/CloseReport diagnostics remain visible.
            from maa.define import LoggingLevelEnum  # type: ignore[import-untyped]
            from maa.tasker import Tasker  # type: ignore[import-untyped]

            if not await asyncio.to_thread(Tasker.set_stdout_level, LoggingLevelEnum.Off):
                raise RuntimeError("cannot configure native console logging")
        if not settings.target and not create_fixture and not create_quiz and terminal is None:
            raise ValueError("select an exact --target from --list-targets, or --create-fixture")
        await session.connect()
        target = settings.target
        if target is None and not create_fixture and not create_quiz and terminal is not None:
            pages = [t for t in await session.list_targets() if t.type == "page"]
            for page in pages:
                await terminal.write(f"Target {page.target_id} host={urlsplit(page.url).hostname}")
            target = (await terminal.read("Exact Target ID (blank cancels): ")).strip()
            if target not in {t.target_id for t in pages}:
                raise ValueError("no exact Target selected; no fallback")
        if create_fixture or create_quiz:
            document = "data:text/html;charset=utf-8," + quote(
                quiz_html(bundle) if create_quiz else fixture_html(bundle)
            )
            if create_quiz:
                from .quiz_page import serve_quiz

                document = await page_stack.enter_async_context(serve_quiz(quiz_html(bundle)))
            result = await session.connection.send(
                "Target.createTarget",
                {"url": document, "newWindow": True},
            )
            owned = target = str(result["targetId"])
        else:
            candidates = [
                t
                for t in await session.list_targets()
                if t.type == "page" and t.target_id == target
            ]
            if len(candidates) != 1:
                raise ValueError("selected page Target no longer exists; no fallback")
        assert target is not None
        await session.bind(target)
        if create_quiz:
            quiz_dpr = await configure_quiz_view(session)
        elif owned:
            await session.send(
                "Emulation.setDeviceMetricsOverride",
                {
                    "width": 960 if create_quiz else 640,
                    "height": 640 if create_quiz else 400,
                    "deviceScaleFactor": 2 if create_quiz else 1,
                    "mobile": False,
                },
            )
        if owned:
            await session.send("Page.bringToFront")
        await capture.start()
        await inputs.start()
        bridge = CDPBridge(
            loop=asyncio.get_running_loop(),
            session=session,
            capture=capture,
            input_provider=inputs,
            require_authorization=True,
            timeout=settings.callback_timeout,
            max_frame_age=settings.max_frame_age,
        )
        if create_quiz:
            quiz_plugin = QuizSessionPlugin(
                resources, bridge.binding, document, native_dpr=quiz_dpr
            )
            plugin = quiz_plugin
        coordinator = ObservationCoordinator(
            MaaVisionFacade(bridge, plugin.resources, raw_size=not create_quiz),
            plugin,
            interval=settings.interval,
        )
        await coordinator.start()
        if quiz_plugin is not None:
            initial = await coordinator.refresh()
            if initial.state.status != RecognitionStatus.MATCHED:
                raise ValueError(
                    f"Quiz startup visual validation failed: {initial.state.diagnostic}"
                )
        if terminal is None:
            observation = await coordinator.refresh()
            print(f"{plugin.format_state(observation.state)} expired={observation.expired}")
        else:
            from .interactive import interact

            await terminal.write(
                f"Bound Target {target}; plugin={settings.plugin} roi={settings.roi}"
            )
            if quiz_plugin is not None:
                flow = QuizAnswerFlow(coordinator, quiz_plugin)
                await interact(
                    coordinator,
                    terminal,
                    lambda: bridge.connected,
                    execute=flow.execute_text,
                    format_observation=lambda o: (
                        plugin.format_state(o.state)
                        + f" frame={o.source.frame.frame_id if o.source else 'none'}"
                    ),
                    help_text=(
                        "A/B/C/D (case insensitive) | ? fresh score | stop | resume | quit; "
                        "Ctrl+C/EOF exits"
                    ),
                )
            else:
                await interact(coordinator, terminal, lambda: bridge.connected)
    finally:
        # Cancellation of the caller cannot unwind dependencies while native work
        # is still draining. Keep resources alive if release cannot be established.
        async def close() -> None:
            nonlocal released
            close_errors: tuple[str, ...] = ()
            if coordinator is not None:
                report = await coordinator.aclose()
                for _ in range(2):
                    if report.released or report.stop_status == "quarantined":
                        break
                    await asyncio.sleep(0.1)
                    report = await coordinator.aclose()
                released = report.released
                close_errors = report.errors
                print(f"Close: released={report.released} errors={report.errors}")
                if create_quiz:
                    print(f"Quiz observations: {coordinator.stats}")
                if not released:
                    _RETAINED.extend((stack, page_stack, session, capture, inputs, coordinator))
                    raise UnreleasedNativeError("native release unconfirmed; dependencies retained")
            # Once native released, each remaining owner gets a cleanup attempt
            # even if another provider/Target is already gone.
            errors = list(close_errors)
            for operation in (inputs.close, capture.close):
                try:
                    await operation()
                except Exception as exc:
                    errors.append(f"{type(exc).__name__}: {exc}")
            try:
                if owned and session.connected:
                    if owned in {t.target_id for t in await session.list_targets()}:
                        await session.connection.send("Target.closeTarget", {"targetId": owned})
            except Exception as exc:
                errors.append(f"Target cleanup: {type(exc).__name__}")
            finally:
                await session.close()
                await page_stack.aclose()
                stack.close()
            print(
                f"CDP closed: pending={session.connection.pending_count} "
                f"reader={session.connection.reader_running}"
            )
            if errors:
                raise RuntimeError("cleanup diagnostics: " + "; ".join(errors))

        task = asyncio.create_task(close())
        cancelled = False
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                cancelled = True
        task.result()
        if cancelled:
            raise asyncio.CancelledError
