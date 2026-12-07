"""Quiz command boundary, fresh steps and failure/no-replay contracts."""

import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest

from bca.lite.cli_config import load, parser
from bca.lite.observation import InputUncertainError
from bca.lite.plugin import BusinessState, VisualTarget
from bca.lite.quiz_flow import QuizAnswerFlow
from bca.lite.vision_types import RecognitionStatus as Status
from bca.lite.vision_types import VisionError


def setup_flow(*, outcome="confirmed", fail_step=None, delta=1, after_round="000002"):
    plugin = NS(quiz=None, check=lambda batch: None)
    facade = NS(recognize=AsyncMock(), click=AsyncMock(return_value=outcome))
    coordinator = NS(latest=NS(state=NS(interaction_revision="000001")))

    async def exclusive(operation):
        return await operation(facade)

    coordinator.run_exclusive = exclusive
    flow = QuizAnswerFlow(coordinator, plugin)
    batches = []
    calls = []

    async def recognize(plan):
        step = plan((1080, 720))
        batch = NS(step=step, capture=NS(source_ref=NS(observed_at=__import__("time").monotonic())))
        batches.append(batch)
        return batch

    facade.recognize.side_effect = recognize

    def observe(step, batch, expected_round=None, expected_selected=None):
        calls.append((step, expected_round, expected_selected))
        if step == fail_step:
            return NS(
                snapshot=None,
                state=BusinessState(Status.AMBIGUOUS, None, None, diagnostic="round_changed"),
                frame_id=str(len(batches)),
            )
        score = delta if step == "settlement" else 0
        snapshot = NS(
            round_mark=after_round if step == "settlement" else "000001",
            score=score,
            question=8 if step == "settlement" else 3,
            options=(3, 4, 5, 6),
        )
        targets = (
            (VisualTarget("option_A", "choice"),)
            if step == "pre_select"
            else ((VisualTarget("confirm", "confirm"),) if step == "pre_confirm" else ())
        )
        return NS(
            snapshot=snapshot,
            state=BusinessState(Status.MATCHED, None, None, targets=targets),
            frame_id=str(len(batches)),
        )

    flow.action = NS(plan_step=lambda step, size: step, observe_step=observe)
    return flow, facade, batches, calls


def test_answer_lowercase_two_distinct_fresh_authorizations():
    flow, f, batches, calls = setup_flow()
    result = asyncio.run(flow.execute_text("a"))
    assert "delta=+1" in result
    assert [c[0] for c in calls] == ["pre_select", "post_select", "pre_confirm", "settlement"]
    assert f.click.call_args_list[0].args[0] is batches[0]
    assert f.click.call_args_list[1].args[0] is batches[2]
    assert calls[1:3] == [("post_select", "000001", "A"), ("pre_confirm", "000001", "A")]


@pytest.mark.parametrize("step,count", [("pre_select", 0), ("post_select", 1), ("pre_confirm", 1)])
def test_changed_round_or_ambiguous_step_blocks_remaining_input(step, count):
    flow, f, _, _ = setup_flow(fail_step=step)
    with pytest.raises(VisionError):
        asyncio.run(flow.execute_text("A"))
    assert f.click.call_count == count


def test_unknown_selection_never_retries_or_confirms():
    flow, f, _, calls = setup_flow(outcome="unknown")
    with pytest.raises(InputUncertainError):
        asyncio.run(flow.execute_text("A"))
    assert f.click.call_count == 1 and len(calls) == 1


@pytest.mark.parametrize(
    "kwargs", [{"delta": 0}, {"delta": 2}, {"after_round": "000003"}, {"fail_step": "settlement"}]
)
def test_unattributed_settlement_is_unknown_without_click_retry(kwargs):
    flow, f, _, calls = setup_flow(**kwargs)
    assert "Unknown settlement" in asyncio.run(flow.execute_text("A"))
    assert f.click.call_count == 2
    assert len([c for c in calls if c[0] == "settlement"]) <= 3


def test_each_query_reads_a_new_frame_without_input():
    async def run():
        flow, f, batches, _ = setup_flow()
        one = await flow.execute_text("?")
        two = await flow.execute_text("?")
        assert one != two and len(batches) == 2
        f.click.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("command", ["", "E", "AB", "click 1"])
def test_invalid_command_never_observes(command):
    flow, f, _, _ = setup_flow()
    with pytest.raises(ValueError):
        asyncio.run(flow.execute_text(command))
    f.recognize.assert_not_called()


@pytest.mark.parametrize(
    "extra",
    [["--target", "abc"], ["--create-fixture"], ["--max-frame-age", "3"], ["--interval", "2"]],
)
def test_quiz_cli_rejects_unsupported_ownership_and_limits(extra):
    with pytest.raises(ValueError):
        load(parser().parse_args(["--plugin", "quiz", "--create-quiz", *extra]))


def test_quiz_explicit_mode():
    assert load(parser().parse_args(["--plugin", "quiz", "--create-quiz"])).plugin == "quiz"
    with pytest.raises(ValueError):
        load(parser().parse_args(["--plugin", "quiz"]))


@pytest.mark.parametrize(
    "fault",
    [None, "raw", "maa", "geometry", "document", "binding", "age", "expired", "crop", "dpr"],
)
@pytest.mark.parametrize("dpr", [1, 1.25, 1.5, 2])
def test_owned_quiz_capture_guard(fault, dpr):
    import time

    from bca.lite.quiz_flow import QuizSessionPlugin

    plugin = object.__new__(QuizSessionPlugin)
    plugin.binding = ("target", "session", 2)
    plugin.document = "owned"
    plugin.native_dpr = dpr
    v = NS(
        width=960,
        height=640,
        capture_width=960,
        capture_height=640,
        capture_x=0,
        capture_y=0,
        scroll_x=0,
        scroll_y=0,
    )
    g = NS(width=960, height=640, dpr=dpr, zoom=1, document=("owned", 1), scroll_x=0, scroll_y=0)
    frame = NS(
        width=round(960 * dpr),
        height=round(640 * dpr),
        page_id="target",
        session_id="session",
        viewport=v,
    )
    ref = NS(frame=frame, geometry=g, observed_at=time.monotonic())
    c = NS(binding=plugin.binding, width=1080, height=720, source_ref=ref)
    batch = NS(capture=c, source_current=True, expired=False)
    if fault == "raw":
        frame.width += 1
    if fault == "dpr":
        g.dpr += 0.1
    if fault == "maa":
        c.width = 1081
    if fault == "geometry":
        g.zoom = 0.8
    if fault == "document":
        g.document = ("foreign", 1)
    if fault == "binding":
        c.binding = ("target", "session", 3)
    if fault == "age":
        ref.observed_at -= 3
    if fault == "expired":
        batch.expired = True
    if fault == "crop":
        v.capture_x = 1
    if fault:
        with pytest.raises(VisionError):
            plugin.check(batch)
    else:
        plugin.check(batch)


def test_exclusive_unknown_retires_and_cancel_closes():
    from bca.lite.observation import ObservationCoordinator
    from bca.lite.vision_types import CloseReport

    async def scenario(cancel):
        resources = object()
        facade = NS(
            resources=resources,
            connected=True,
            aclose=AsyncMock(return_value=CloseReport(True, None, (), ())),
            invalidate=lambda: None,
        )
        plugin = NS(resources=resources, close=lambda: None)
        c = ObservationCoordinator(facade, plugin)
        c._running = True
        entered = asyncio.Event()

        async def operation(f):
            entered.set()
            if cancel:
                await asyncio.Event().wait()
            raise InputUncertainError("unknown")

        task = asyncio.create_task(c.run_exclusive(operation))
        await entered.wait()
        if cancel:
            task.cancel()
        with pytest.raises(asyncio.CancelledError if cancel else InputUncertainError):
            await task
        with pytest.raises(VisionError):
            await c.run_exclusive(operation)
        await c.aclose()
        assert facade.aclose.call_count == 1

    asyncio.run(scenario(False))
    asyncio.run(scenario(True))


def test_exclusive_operations_serialize_and_stopped_rejects():
    from bca.lite.observation import ObservationCoordinator

    async def run():
        resource = object()
        f = NS(resources=resource, connected=True)
        p = NS(resources=resource)
        c = ObservationCoordinator(f, p)
        c._running = True
        entered = asyncio.Event()
        release = asyncio.Event()
        events = []

        async def first(f):
            events.append("first")
            entered.set()
            await release.wait()
            events.append("end")

        async def second(f):
            events.append("second")

        one = asyncio.create_task(c.run_exclusive(first))
        await entered.wait()
        two = asyncio.create_task(c.run_exclusive(second))
        await asyncio.sleep(0)
        assert events == ["first"]
        release.set()
        await asyncio.gather(one, two)
        assert events == ["first", "end", "second"]
        c._running = False
        with pytest.raises(VisionError):
            await c.run_exclusive(second)

    asyncio.run(run())


def test_owned_http_page_unique_origin_and_close():
    from urllib.parse import urlsplit

    from bca.lite.quiz_page import serve_quiz

    async def run():
        async with serve_quiz("<title>quiz</title>") as first:
            async with serve_quiz("second") as second:
                assert urlsplit(first).hostname != urlsplit(second).hostname
            port = urlsplit(first).port
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(b"GET / HTTP/1.1\r\nHost: local\r\n\r\n")
            await writer.drain()
            assert b"<title>quiz</title>" in await reader.read()
            writer.close()
            await writer.wait_closed()
        with pytest.raises(OSError):
            await asyncio.open_connection("127.0.0.1", port)

    asyncio.run(run())
