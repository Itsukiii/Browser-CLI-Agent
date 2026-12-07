"""Owned Quiz CLI: read-only monitor and fresh, serialized answer steps."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import time
from dataclasses import replace

from .observation import InputUncertainError, ObservationCoordinator
from .plugin import ActionIntent, BusinessState, Intent, ReadIntent
from .quiz import QuizPlugin
from .quiz_action import QuizActionResult, QuizActionVision, Step
from .quiz_monitor import QuizMonitor
from .vision import MaaVisionFacade
from .vision_resources import ResourceSpec
from .vision_types import RecognitionBatch, RecognitionRequest, RecognitionStatus, VisionError

logger = logging.getLogger(__name__)


class QuizSessionPlugin:
    plugin_id = "quiz"

    def __init__(
        self,
        resources: ResourceSpec,
        binding: tuple[str | None, str | None, int],
        document: str,
        *,
        native_dpr: float = 2.0,
    ):
        self.resources, self.binding, self.document = resources, binding, document
        self.native_dpr = native_dpr
        self.quiz = QuizPlugin(resources)
        self.monitor = QuizMonitor()

    def check(self, batch: RecognitionBatch) -> None:
        c = batch.capture
        ref = c.source_ref
        f, g = ref.frame, ref.geometry
        v = f.viewport
        if not (
            c.binding == self.binding
            and f.page_id == self.binding[0]
            and f.session_id == self.binding[1]
            and g.document[0] == self.document
            and (c.width, c.height) == (1080, 720)
            and (f.width, f.height) == (round(960 * self.native_dpr), round(640 * self.native_dpr))
            and (g.width, g.height) == (960, 640)
            and math.isclose(g.dpr, self.native_dpr, abs_tol=1e-6)
            and math.isclose(g.zoom, 1, abs_tol=1e-6)
            and (v.width, v.height, v.capture_width, v.capture_height) == (960, 640, 960, 640)
            and (v.capture_x, v.capture_y, v.scroll_x, v.scroll_y, g.scroll_x, g.scroll_y)
            == (0, 0, 0, 0, 0, 0)
            and batch.source_current
            and not batch.expired
            and 0 <= time.monotonic() - ref.observed_at <= 2
        ):
            logger.warning(
                "quiz_geometry_rejected %s",
                json.dumps(
                    dict(
                        binding=c.binding,
                        expected_binding=self.binding,
                        frame_binding=[f.page_id, f.session_id],
                        document_matches=g.document[0] == self.document,
                        maa=[c.width, c.height],
                        raw=[f.width, f.height],
                        viewport=[v.width, v.height, v.capture_width, v.capture_height],
                        geometry=[g.width, g.height, g.dpr, g.zoom],
                        offsets=[
                            v.capture_x,
                            v.capture_y,
                            v.scroll_x,
                            v.scroll_y,
                            g.scroll_x,
                            g.scroll_y,
                        ],
                        age=time.monotonic() - ref.observed_at,
                        current=batch.source_current,
                        expired=batch.expired,
                    )
                ),
            )
            raise VisionError("Quiz source/configuration changed or expired")

    def plan(self, size: tuple[int, int]) -> tuple[RecognitionRequest, ...]:
        round_request = next(r for r in self.quiz.plan(size) if r.key == "round")
        return (*self.monitor.plan_monitor(size), round_request)

    def observe(self, batch: RecognitionBatch) -> BusinessState:
        self.check(batch)
        result = self.monitor.observe_monitor(
            replace(batch, results=tuple(r for r in batch.results if r.request_key != "round"))
        )
        rounds = [r for r in batch.results if r.request_key == "round"]
        if result.snapshot is None:
            return BusinessState(result.status, None, None, diagnostic=result.diagnostic)
        if (
            len(rounds) != 1
            or rounds[0].status != RecognitionStatus.MATCHED
            or len(rounds[0].candidates) != 1
        ):
            return BusinessState(
                RecognitionStatus.AMBIGUOUS, None, None, diagnostic="round_not_unique"
            )
        mark = rounds[0].candidates[0].text or ""
        if not re.fullmatch(r"[0-9]{6}", mark):
            return BusinessState(
                RecognitionStatus.NOT_FOUND, None, None, diagnostic="invalid_round"
            )
        snap = result.snapshot
        payload = (mark, snap.question, snap.options)
        logger.info(
            "quiz_monitor %s",
            json.dumps(
                dict(
                    frame=result.frame_id,
                    round=mark,
                    question=snap.question,
                    options=snap.options,
                    completed=time.monotonic(),
                    age=time.monotonic() - batch.capture.source_ref.observed_at,
                )
            ),
        )
        return BusinessState(RecognitionStatus.MATCHED, payload, payload, mark)

    def format_state(self, state: BusinessState) -> str:
        if state.status != RecognitionStatus.MATCHED or not isinstance(state.payload, tuple):
            return f"Quiz {state.status}: {state.diagnostic}"
        mark, question, options = state.payload
        assert isinstance(options, tuple)
        return f"【题目已更新】题号 #{mark} 题目 {question} " + " ".join(
            f"{k}={v}" for k, v in zip("ABCD", options, strict=True)
        )

    def parse_command(self, text: str) -> Intent:
        if text.strip() == "?":
            return ReadIntent("score")
        raise ValueError("Quiz commands use A/B/C/D or ?")

    def resolve(self, intent: ActionIntent, current: BusinessState) -> str:
        raise VisionError("Monitor cannot authorize input")

    def close(self) -> None:
        self.quiz.close()


class QuizAnswerFlow:
    def __init__(self, coordinator: ObservationCoordinator, plugin: QuizSessionPlugin):
        self.coordinator, self.plugin = coordinator, plugin
        self.action = QuizActionVision(plugin.quiz)

    async def execute_text(self, text: str) -> str:
        command = text.strip().upper()
        if command not in ("A", "B", "C", "D", "?"):
            raise ValueError("Use A/B/C/D or ?")
        latest = self.coordinator.latest
        expected = latest.state.interaction_revision if latest else None

        async def operation(facade: MaaVisionFacade) -> str:
            start = time.monotonic()

            async def observe(
                step: Step, mark: str | None = None, selected: str | None = None
            ) -> tuple[RecognitionBatch, QuizActionResult]:
                batch = await facade.recognize(lambda size: self.action.plan_step(step, size))
                self.plugin.check(batch)
                result = self.action.observe_step(
                    step, batch, expected_round=mark, expected_selected=selected
                )
                logger.info(
                    "quiz_action %s",
                    json.dumps(
                        dict(
                            step=step,
                            frame=result.frame_id,
                            status=result.state.status,
                            diagnostic=result.state.diagnostic,
                            age=time.monotonic() - batch.capture.source_ref.observed_at,
                            completed=time.monotonic(),
                        )
                    ),
                )
                if result.snapshot is None or result.state.status != RecognitionStatus.MATCHED:
                    raise VisionError(f"{step}: {result.state.diagnostic}")
                return batch, result

            async def click(batch: RecognitionBatch, result: QuizActionResult, key: str) -> None:
                self.plugin.check(batch)
                if time.monotonic() - start >= 8:
                    raise VisionError("Quiz answer deadline exceeded")
                targets = [t for t in result.state.targets if t.key == key]
                if len(targets) != 1:
                    raise VisionError("Quiz target not unique")
                target = targets[0]
                outcome = await facade.click(batch, target.request_key, target.candidate_index)
                logger.info(
                    "quiz_input %s",
                    json.dumps(dict(target=key, frame=result.frame_id, outcome=outcome)),
                )
                if outcome != "confirmed":
                    raise InputUncertainError("Input unknown; session retired; no replay")

            if command == "?":
                _, result = await observe("score")
                assert result.snapshot is not None
                return f"Score: {result.snapshot.score} frame={result.frame_id} (fresh screenshot)"
            if expected is None:
                raise VisionError("Wait for a valid visible round")
            batch, before = await observe("pre_select", expected)
            assert before.snapshot is not None
            mark = before.snapshot.round_mark
            await click(batch, before, "option_" + command)
            await observe("post_select", mark, command)
            batch, confirm = await observe("pre_confirm", mark, command)
            assert confirm.snapshot is not None and confirm.snapshot.score is not None
            baseline = confirm.snapshot.score
            await click(batch, confirm, "confirm")
            for attempt in range(3):
                try:
                    _, after = await observe("settlement")
                except VisionError as exc:
                    return f"Unknown settlement after confirmed input: {exc}; no replay"
                assert after.snapshot is not None and after.snapshot.score is not None
                delta = after.snapshot.score - baseline
                if (
                    after.snapshot.round_mark != mark
                    and after.snapshot.question != before.snapshot.question
                    and delta in (-1, 1)
                ):
                    expected_delta = (
                        1
                        if before.snapshot.options["ABCD".index(command)]
                        == before.snapshot.question
                        else -1
                    )
                    if (
                        delta != expected_delta
                        or int(after.snapshot.round_mark or "0") != int(mark or "0") + 1
                    ):
                        return "Unknown settlement: score/round cannot be attributed; no replay"
                    result_text = (
                        f"{'回答正确' if delta == 1 else '回答错误'} "
                        f"score={baseline}->{after.snapshot.score} delta={delta:+d} "
                        f"round={mark}->{after.snapshot.round_mark} frame={after.frame_id} "
                        f"seconds={time.monotonic() - start:.3f}"
                    )
                    logger.info("quiz_settlement %s", result_text)
                    return result_text
                if delta != 0 or time.monotonic() - start >= 10:
                    break
                if attempt < 2:
                    await asyncio.sleep(0.1)
            return "Unknown settlement: pending or round changed; no replay"

        return await self.coordinator.run_exclusive(operation)
