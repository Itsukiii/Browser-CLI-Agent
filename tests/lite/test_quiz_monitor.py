"""Read-only monitor semantics, not evidence of native image accuracy."""

import dataclasses
from types import SimpleNamespace

import pytest

from bca.lite.quiz_monitor import QuizHybridMonitor, QuizMonitor
from bca.lite.vision_types import Candidate, RecognitionBatch, RecognitionResult
from bca.lite.vision_types import RecognitionStatus as S


def sample():
    monitor = QuizMonitor()
    results = []
    digits = (3, 1, 3, 7, 9)
    for i, request in enumerate(monitor.plan_monitor((960, 640))):
        matched = i % 10 == digits[i // 10]
        x, y, _, _ = request.roi
        candidate = Candidate((x + 1, y + 1, 20, 20), 1.0 if matched else 0.4)
        results.append(
            RecognitionResult(
                request.key,
                "TemplateMatch",
                S.MATCHED if matched else S.NOT_FOUND,
                (candidate,) if matched else (),
                (candidate,),
            )
        )
    capture = SimpleNamespace(
        width=960,
        height=640,
        source_ref=SimpleNamespace(observed_at=10, frame=SimpleNamespace(frame_id="frame-one")),
    )
    return monitor, SimpleNamespace(
        capture=capture,
        results=tuple(results),
        completed_at=10.5,
        source_current=True,
        expired=False,
    )


def test_read_only_plan_and_result():
    monitor, batch = sample()
    plan = monitor.plan_monitor((960, 640))
    assert len(plan) == 50 and all(r.method == 5 and r.threshold == 0.9 for r in plan)
    result = monitor.observe_monitor(batch, now=11)
    assert result.status == S.MATCHED and result.snapshot.question == 3
    assert result.snapshot.options == (1, 3, 7, 9)
    fields = dataclasses.asdict(result)
    assert not {"targets", "interaction_revision", "source_ref", "score", "round"} & fields.keys()
    assert not hasattr(monitor, "parse") and not hasattr(monitor, "observe")
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.snapshot.question = 7


@pytest.mark.parametrize(
    "change",
    [
        "expired",
        "noncurrent",
        "late",
        "wrong-plan",
        "duplicate-key",
        "missing",
        "native-error",
        "multi-hit",
        "native-ambiguous",
        "margin",
        "geometry",
        "nan",
        "inconsistent",
    ],
)
def test_fail_closed(change):
    monitor, batch = sample()
    rows = list(batch.results)
    if change == "expired":
        batch.expired = True
    elif change == "noncurrent":
        batch.source_current = False
    elif change == "late":
        batch.completed_at = 12.1
    elif change == "wrong-plan":
        rows[0] = dataclasses.replace(rows[0], request_key="question_tpl_0")
    elif change == "duplicate-key":
        rows[0] = rows[1]
    elif change == "missing":
        rows.pop()
    elif change == "native-error":
        rows[0] = dataclasses.replace(rows[0], status=S.ERROR)
    elif change == "native-ambiguous":
        rows[3] = dataclasses.replace(rows[3], status=S.AMBIGUOUS)
    elif change == "multi-hit":
        rows[1] = dataclasses.replace(rows[1], status=S.MATCHED, candidates=rows[1].all_candidates)
    elif change == "margin":
        rows[7] = dataclasses.replace(rows[7], all_candidates=(Candidate((1, 2, 3, 4), 0.86),))
    elif change == "geometry":
        rows[3] = dataclasses.replace(rows[3], candidates=(Candidate((0, 0, 20, 20), 1),))
    elif change == "nan":
        rows[3] = dataclasses.replace(
            rows[3], candidates=(Candidate((456, 142, 20, 20), float("nan")),)
        )
    elif change == "inconsistent":
        rows[31] = dataclasses.replace(
            rows[31], status=S.MATCHED, candidates=(Candidate(rows[31].all_candidates[0].box, 1),)
        )
        rows[37] = dataclasses.replace(
            rows[37], status=S.NOT_FOUND, candidates=(), all_candidates=()
        )
    batch.results = tuple(rows)
    result = monitor.observe_monitor(batch, now=11)
    assert result.status != S.MATCHED and result.snapshot is None


def test_delayed_publication_rejects_old_batch():
    monitor, batch = sample()
    assert monitor.observe_monitor(batch, now=12.1).snapshot is None


def test_diagnostic_oracle_crossing_round_and_serialization():
    from tests.lite.quiz_monitor_probe import diagnostic_matches

    before = dict(question=1, options=[1, 5, 8, 9])
    after = dict(question=3, options=[2, 0, 3, 7])
    assert diagnostic_matches(dict(question=3, options=(2, 0, 3, 7)), before, after)
    assert diagnostic_matches(dict(question=3, options=[2, 0, 3, 7]), before, after)
    assert not diagnostic_matches(dict(question=3, options=(1, 5, 8, 9)), before, after)
    assert not diagnostic_matches(None, before, after)


@pytest.mark.parametrize("conflict", [None, 0, 1, 2, 3, 4])
def test_hybrid_same_batch_agreement(conflict):
    _, fake = sample()
    monitor = QuizHybridMonitor()
    rows = list(fake.results)
    for i, (request, digit) in enumerate(
        zip(monitor.plan_monitor((960, 640))[50:], (3, 1, 3, 7, 9), strict=True)
    ):
        x, y, _, _ = request.roi
        candidate = Candidate(
            (x + 1, y + 1, 20, 20), 0.99, str((digit + 1) % 10 if i == conflict else digit)
        )
        rows.append(RecognitionResult(request.key, "OCR", S.MATCHED, (candidate,), (candidate,)))
    batch = RecognitionBatch(fake.capture, tuple(rows), 10.5, True, False)
    result = monitor.observe_monitor(batch, now=11)
    assert result.plan_id == "quiz.monitor.hybrid.v1"
    assert (result.snapshot is not None) == (conflict is None)
    assert not hasattr(result, "targets") and not hasattr(result, "source_ref")
    assert QuizMonitor().observe_monitor(batch, now=11).snapshot is None
    assert (
        monitor.observe_monitor(
            dataclasses.replace(batch, results=batch.results[:50]), now=11
        ).snapshot
        is None
    )
    assert monitor.observe_monitor(batch, now=12.1).snapshot is None
