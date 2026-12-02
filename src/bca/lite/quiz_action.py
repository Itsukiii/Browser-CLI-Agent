"""Experimental R1/R2 step observations, NOT approved for input authorization.

The scoped plan follows LITE-04.2_ACTION_SCOPE_DECISION_2026-12-02.
This module is deliberately not registered with the public CLI/Coordinator.
Only a separately validated, owned-page experiment may consume these proposals.
No execution, browser access or cached values.
"""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass, replace
from typing import Literal

from .plugin import BusinessState, VisualTarget
from .quiz import QuizPlugin, quiz_roi
from .quiz_monitor import QuizMonitor
from .vision_types import (
    Box,
    OCRRequest,
    RecognitionBatch,
    RecognitionRequest,
    RecognitionStatus,
    TemplateRequest,
)

Step = Literal["pre_select", "post_select", "pre_confirm", "settlement", "score"]


@dataclass(frozen=True)
class QuizActionSnapshot:
    step: Step
    round_mark: str | None
    score: int | None
    question: int | None = None
    options: tuple[int, ...] = ()
    selected: str | None = None


@dataclass(frozen=True)
class QuizActionResult:
    step: Step
    state: BusinessState
    snapshot: QuizActionSnapshot | None
    frame_id: str
    valid_until: float


def _prefix(step: Step) -> str:
    if step not in ("pre_select", "post_select", "pre_confirm", "settlement", "score"):
        raise ValueError("unknown Quiz action step")
    return f"quiz.action.v1:{step}:"


def _inside(box: Box, roi: Box) -> bool:
    x, y, w, h = box
    a, b, c, d = roi
    return w > 0 and h > 0 and a <= x and b <= y and x + w <= a + c and y + h <= b + d


class QuizActionVision:
    """Pure plan/parser; future caller must retain and authorize the exact fresh batch."""

    def __init__(self, plugin: QuizPlugin) -> None:
        self.plugin = plugin

    def plan_step(self, step: Step, image_size: tuple[int, int]) -> tuple[RecognitionRequest, ...]:
        prefix = _prefix(step)
        original = self.plugin.plan(image_size)
        keys = {"score"} if step in ("pre_confirm", "settlement", "score") else set()
        if step != "score":
            keys.add("round")
        if step == "settlement":
            keys.add("question")
            keys.update(f"question_tpl_{n}" for n in range(10))
        if step in ("pre_select", "post_select", "pre_confirm"):
            keys.update(
                f"{letter}_{style}" for letter in "ABCD" for style in ("neutral", "selected")
            )
        requests = [replace(r, key=prefix + r.key) for r in original if r.key in keys]
        if step == "pre_select":
            requests.extend(
                replace(r, key=prefix + "digits:" + r.key)
                for r in QuizMonitor().plan_monitor(image_size)
            )
        if step == "pre_confirm":
            size = round(32 * min(image_size[0] / 960, image_size[1] / 640))
            # The owned-page contract scopes uniqueness to the legal button, not the screen.
            requests.extend(
                TemplateRequest(
                    prefix + name,
                    f"confirm-{name}-{size}.png",
                    quiz_roi(image_size, (610, 510, 260, 90)),
                    threshold=0.9,
                    method=3,
                )
                for name in ("id", "ready")
            )
        return tuple(requests)

    def observe_step(
        self,
        step: Step,
        batch: RecognitionBatch,
        *,
        expected_round: str | None = None,
        expected_selected: str | None = None,
        expected_score: int | None = None,
        now: float | None = None,
    ) -> QuizActionResult:
        prefix = _prefix(step)
        capture = batch.capture
        size = (capture.width, capture.height)
        deadline = capture.source_ref.observed_at + 2

        def fail(
            reason: str, status: RecognitionStatus = RecognitionStatus.AMBIGUOUS
        ) -> QuizActionResult:
            return QuizActionResult(
                step,
                BusinessState(status, None, None, diagnostic=reason),
                None,
                capture.source_ref.frame.frame_id,
                deadline,
            )

        if (
            not batch.source_current
            or batch.expired
            or batch.completed_at > deadline
            or (time.monotonic() if now is None else now) > deadline
        ):
            return fail("stale_action_frame", RecognitionStatus.NOT_FOUND)
        plan = self.plan_step(step, size)
        if len(plan) != len(batch.results) or {r.key for r in plan} != {
            r.request_key for r in batch.results
        }:
            return fail("wrong_action_plan", RecognitionStatus.ERROR)
        results = {r.request_key[len(prefix) :]: r for r in batch.results}
        for request in plan:
            result = results[request.key[len(prefix) :]]
            if result.algorithm != ("OCR" if isinstance(request, OCRRequest) else "TemplateMatch"):
                return fail("wrong_action_algorithm", RecognitionStatus.ERROR)
            if result.status == RecognitionStatus.ERROR:
                return fail("native_action_error", RecognitionStatus.ERROR)
            if result.status == RecognitionStatus.AMBIGUOUS:
                return fail("multiple_action_candidates")
            if any(
                not math.isfinite(c.score) for c in (*result.candidates, *result.all_candidates)
            ):
                return fail("nonfinite_action_score", RecognitionStatus.ERROR)
            if result.status == RecognitionStatus.MATCHED:
                if len(result.candidates) != 1 or request.roi is None:
                    return fail("nonunique_action_candidate")
                candidate = result.candidates[0]
                if candidate.score < request.threshold or not _inside(candidate.box, request.roi):
                    return fail("invalid_action_candidate")

        def text(key: str) -> str:
            result = results[key]
            if result.status != RecognitionStatus.MATCHED or len(result.candidates) != 1:
                raise ValueError("missing_" + key)
            return result.candidates[0].text or ""

        def digit(key: str) -> int:
            value = text(key)
            hits = [
                n
                for n in range(10)
                if results[f"{key}_tpl_{n}"].status == RecognitionStatus.MATCHED
            ]
            if len(hits) != 1 or value != str(hits[0]):
                raise ValueError("digit_ocr_template_conflict")
            winner = hits[0]
            score = results[f"{key}_tpl_{winner}"].candidates[0].score
            rival = max(
                (
                    c.score
                    for n in range(10)
                    if n != winner
                    for c in results[f"{key}_tpl_{n}"].all_candidates
                ),
                default=0,
            )
            if score - rival < 0.15:
                raise ValueError("insufficient_digit_margin")
            return winner

        try:
            score = None
            if "score" in results:
                score_text = text("score")
                if not re.fullmatch(r"-?(0|[1-9][0-9]*)", score_text):
                    raise ValueError("invalid_score")
                score = int(score_text)
            mark = text("round") if step != "score" else None
            if mark is not None and (not re.fullmatch(r"[0-9]{6,}", mark) or int(mark) <= 0):
                raise ValueError("invalid_round")
            if expected_round is not None and mark != expected_round:
                raise ValueError("round_changed")
            if expected_score is not None and score != expected_score:
                raise ValueError("score_changed")
            if step in ("post_select", "pre_confirm") and (
                expected_round is None or expected_selected not in tuple("ABCD")
            ):
                raise ValueError("missing_step_expectation")
            question = digit("question") if step == "settlement" else None
            options: tuple[int, ...] = ()
            if step == "pre_select":
                # Reuse only R0's pure decoder and rules on THIS action screenshot.
                # Action keys are distinct; no monitor result/source is accepted as input.
                digit_prefix = prefix + "digits:"
                decoded = QuizMonitor().observe_monitor(
                    RecognitionBatch(
                        capture=batch.capture,
                        results=tuple(
                            replace(r, request_key=r.request_key.removeprefix(digit_prefix))
                            for r in batch.results
                            if r.request_key.startswith(digit_prefix)
                        ),
                        completed_at=batch.completed_at,
                        source_current=batch.source_current,
                        expired=batch.expired,
                    ),
                    now=now,
                )
                if decoded.snapshot is None:
                    return fail(decoded.diagnostic or "unproven_action_digits", decoded.status)
                question, options = decoded.snapshot.question, decoded.snapshot.options
            if options and (len(set(options)) != 4 or options.count(question) != 1):
                raise ValueError("inconsistent_options")
            selected = []
            targets = []
            if step in ("pre_select", "post_select", "pre_confirm"):
                for letter in "ABCD":
                    styles = [
                        s
                        for s in ("neutral", "selected")
                        if results[f"{letter}_{s}"].status == RecognitionStatus.MATCHED
                    ]
                    if len(styles) != 1:
                        raise ValueError("unproven_selection")
                    if styles[0] == "selected":
                        selected.append(letter)
                    if step == "pre_select":
                        targets.append(
                            VisualTarget(f"option_{letter}", prefix + f"{letter}_{styles[0]}")
                        )
                if len(selected) > 1:
                    raise ValueError("multiple_selected")
            selection = selected[0] if selected else None
            if expected_selected is not None and selection != expected_selected:
                raise ValueError("selection_changed")
            if step == "pre_confirm":
                for key, box in (("id", (624, 554, 68, 36)), ("ready", (788, 554, 68, 36))):
                    result = results[key]
                    if result.status != RecognitionStatus.MATCHED or not _inside(
                        result.candidates[0].box, quiz_roi(size, box)
                    ):
                        raise ValueError("confirm_identity_activation_or_geometry")
                targets.append(VisualTarget("confirm", prefix + "id"))
            if (time.monotonic() if now is None else now) > deadline:
                return fail("stale_action_frame", RecognitionStatus.NOT_FOUND)
            snapshot = QuizActionSnapshot(step, mark, score, question, options, selection)
            payload = (step, mark, score, question, options, selection)
            state = BusinessState(RecognitionStatus.MATCHED, payload, payload, mark, tuple(targets))
            return QuizActionResult(
                step, state, snapshot, capture.source_ref.frame.frame_id, deadline
            )
        except (ValueError, KeyError, IndexError) as exc:
            return fail(str(exc))
