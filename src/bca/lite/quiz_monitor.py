"""Quiz-only read observation. No action targets, authorization or cached values."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, replace
from typing import Literal

from .quiz import quiz_roi
from .vision_types import (
    OCRRequest,
    RecognitionBatch,
    RecognitionRequest,
    RecognitionStatus,
    TemplateRequest,
)

_PLAN: Literal["quiz.monitor.templates.v1"] = "quiz.monitor.templates.v1"
_FIELDS = ("question", "A", "B", "C", "D")


@dataclass(frozen=True)
class QuizMonitorSnapshot:
    question: int
    options: tuple[int, int, int, int]


@dataclass(frozen=True)
class QuizMonitorResult:
    status: RecognitionStatus
    snapshot: QuizMonitorSnapshot | None
    # Trace identity only: never retain the ObservationRef or candidate coordinates.
    frame_id: str
    valid_until: float
    diagnostic: str | None = None
    plan_id: Literal["quiz.monitor.templates.v1", "quiz.monitor.hybrid.v1"] = _PLAN


class QuizMonitor:
    """Explicit 50-request plan, intentionally not the writable BusinessPlugin protocol."""

    def plan_monitor(self, image_size: tuple[int, int]) -> tuple[TemplateRequest, ...]:
        height = round(60 * min(image_size[0] / 960, image_size[1] / 640))
        if not 15 <= height <= 240:
            raise ValueError("Quiz monitor image scale outside prepared templates")
        boxes = [(455, 141, 50, 68)] + [(125 + i * 220, 328, 50, 72) for i in range(4)]
        return tuple(
            TemplateRequest(
                f"{_PLAN}:{field}:{digit}",
                f"digit-{digit}-{height}.png",
                quiz_roi(image_size, box),
                threshold=0.9,
            )
            for field, box in zip(_FIELDS, boxes, strict=True)
            for digit in range(10)
        )

    def observe_monitor(
        self, batch: RecognitionBatch, *, now: float | None = None
    ) -> QuizMonitorResult:
        capture = batch.capture
        deadline = capture.source_ref.observed_at + 2
        frame_id = capture.source_ref.frame.frame_id

        def fail(status: RecognitionStatus, diagnostic: str) -> QuizMonitorResult:
            return QuizMonitorResult(status, None, frame_id, deadline, diagnostic)

        current_time = time.monotonic() if now is None else now
        if (
            not batch.source_current
            or batch.expired
            or current_time > deadline
            or batch.completed_at > deadline
        ):
            return fail(RecognitionStatus.NOT_FOUND, "stale_monitor_frame")
        plan = self.plan_monitor((capture.width, capture.height))
        if (
            len(batch.results) != len(plan)
            or {r.request_key for r in batch.results} != {r.key for r in plan}
            or any(r.algorithm != "TemplateMatch" for r in batch.results)
        ):
            return fail(RecognitionStatus.ERROR, "wrong_monitor_plan")
        results = {r.request_key: r for r in batch.results}
        if any(
            not math.isfinite(c.score)
            for r in batch.results
            for c in (*r.candidates, *r.all_candidates)
        ):
            return fail(RecognitionStatus.ERROR, "invalid_monitor_score")
        if any(r.status == RecognitionStatus.ERROR for r in batch.results):
            return fail(RecognitionStatus.ERROR, "native_monitor_error")
        if any(r.status == RecognitionStatus.AMBIGUOUS for r in batch.results):
            return fail(RecognitionStatus.AMBIGUOUS, "multiple_digit_candidates")
        digits = []
        for field in _FIELDS:
            candidates = [results[f"{_PLAN}:{field}:{digit}"] for digit in range(10)]
            hits = [n for n, r in enumerate(candidates) if r.status == RecognitionStatus.MATCHED]
            if not hits:
                return fail(RecognitionStatus.NOT_FOUND, "missing_digit")
            if len(hits) != 1 or len(candidates[hits[0]].candidates) != 1:
                return fail(RecognitionStatus.AMBIGUOUS, "nonunique_digit")
            winner = hits[0]
            best = candidates[winner].candidates[0]
            rival = max(
                (
                    c.score
                    for n, r in enumerate(candidates)
                    if n != winner
                    for c in r.all_candidates
                ),
                default=0.0,
            )
            if best.score < 0.9 or best.score - rival < 0.15:
                return fail(RecognitionStatus.AMBIGUOUS, "insufficient_digit_margin")
            request = next(r for r in plan if r.key == candidates[winner].request_key)
            assert request.roi is not None
            x, y, w, h = request.roi
            a, b, c, d = best.box
            if not (x <= a and y <= b and c > 0 and d > 0 and a + c <= x + w and b + d <= y + h):
                return fail(RecognitionStatus.ERROR, "digit_outside_monitor_roi")
            digits.append(winner)
        question, a, b, c, d = digits
        options = (a, b, c, d)
        if len(set(options)) != 4 or options.count(question) != 1:
            return fail(RecognitionStatus.AMBIGUOUS, "inconsistent_monitor_digits")
        return QuizMonitorResult(
            RecognitionStatus.MATCHED, QuizMonitorSnapshot(question, options), frame_id, deadline
        )


class QuizHybridMonitor:
    """The single bounded fallback: five same-image only_rec agreement guards."""

    def plan_monitor(self, image_size: tuple[int, int]) -> tuple[RecognitionRequest, ...]:
        templates = QuizMonitor().plan_monitor(image_size)
        return (
            *templates,
            *(
                OCRRequest(
                    f"quiz.monitor.hybrid.v1:{field}:ocr",
                    templates[i * 10].roi,
                    threshold=0,
                    only_rec=True,
                )
                for i, field in enumerate(_FIELDS)
            ),
        )

    def observe_monitor(
        self, batch: RecognitionBatch, *, now: float | None = None
    ) -> QuizMonitorResult:
        capture = batch.capture
        expected = self.plan_monitor((capture.width, capture.height))

        def fail(status: RecognitionStatus, diagnostic: str) -> QuizMonitorResult:
            return QuizMonitorResult(
                status,
                None,
                capture.source_ref.frame.frame_id,
                capture.source_ref.observed_at + 2,
                diagnostic,
                "quiz.monitor.hybrid.v1",
            )

        if len(batch.results) != len(expected) or {r.request_key for r in batch.results} != {
            r.key for r in expected
        }:
            return fail(RecognitionStatus.ERROR, "wrong_hybrid_monitor_plan")
        base = QuizMonitor().observe_monitor(
            replace(
                batch,
                results=tuple(r for r in batch.results if r.request_key.startswith(_PLAN + ":")),
            ),
            now=now,
        )
        base = replace(base, plan_id="quiz.monitor.hybrid.v1")
        if base.snapshot is None:
            return base
        digits = (base.snapshot.question, *base.snapshot.options)
        results = {r.request_key: r for r in batch.results}
        for field, digit in zip(_FIELDS, digits, strict=True):
            result = results[f"quiz.monitor.hybrid.v1:{field}:ocr"]
            if result.status == RecognitionStatus.ERROR:
                return fail(RecognitionStatus.ERROR, "native_monitor_ocr_error")
            if (
                result.algorithm != "OCR"
                or result.status != RecognitionStatus.MATCHED
                or len(result.candidates) != 1
                or result.candidates[0].text != str(digit)
            ):
                return fail(RecognitionStatus.AMBIGUOUS, "monitor_ocr_conflict_or_missing")
        return base
