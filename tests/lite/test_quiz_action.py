"""Step contracts and fail-closed semantics; native evidence is in quiz_action_probe."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from bca.lite.quiz import QuizPlugin
from bca.lite.quiz_action import QuizActionVision
from bca.lite.vision_resources import ResourceSpec
from bca.lite.vision_types import Candidate, OCRRequest, RecognitionResult
from bca.lite.vision_types import RecognitionStatus as S


def sample(tmp_path, step="pre_confirm"):
    action = QuizActionVision(QuizPlugin(ResourceSpec(tmp_path)))
    rows = []
    texts = dict(
        round="000123",
        score="-20",
        question="3",
        digit_A="1",
        digit_B="3",
        digit_C="7",
        digit_D="9",
    )
    for request in action.plan_step(step, (960, 640)):
        key = request.key.split(":")[-1]
        x, y, _, _ = request.roi
        box = (x + 1, y + 1, 10, 10)
        hit = True
        if "_tpl_" in key:
            field, digit = key.split("_tpl_")
            hit = texts[field] == digit
        if key.endswith(("_selected", "_neutral")):
            letter, style = key.split("_")
            hit = (letter == "B") == (style == "selected")
        if key in ("id", "id_guard"):
            box = (626, 556, 64, 32)
        if key in ("ready", "ready_guard"):
            box = (790, 556, 64, 32)
        c = Candidate(box, 0.99 if hit else 0.3, texts.get(key))
        rows.append(
            RecognitionResult(
                request.key,
                "OCR" if isinstance(request, OCRRequest) else "TemplateMatch",
                S.MATCHED if hit else S.NOT_FOUND,
                (c,) if hit else (),
                (c,),
            )
        )
    batch = SimpleNamespace(
        results=tuple(rows),
        completed_at=10.5,
        source_current=True,
        expired=False,
        capture=SimpleNamespace(
            width=960,
            height=640,
            source_ref=SimpleNamespace(observed_at=10, frame=SimpleNamespace(frame_id="fresh")),
        ),
    )
    return action, batch


@pytest.mark.parametrize(
    "step,count,targets",
    [
        ("pre_select", 65, 4),
        ("post_select", 10, 0),
        ("pre_confirm", 14, 1),
        ("settlement", 13, 0),
        ("score", 1, 0),
    ],
)
def test_step_plan(tmp_path, step, count, targets):
    action, batch = sample(tmp_path, step)
    assert len(batch.results) == count
    result = action.observe_step(
        step,
        batch,
        expected_round="000123" if step != "score" else None,
        expected_selected="B" if step in ("post_select", "pre_confirm") else None,
        now=11,
    )
    assert result.state.status == S.MATCHED
    assert result.snapshot.score == -20 and len(result.state.targets) == targets
    assert all(t.request_key.startswith(f"quiz.action.v1:{step}:") for t in result.state.targets)


@pytest.mark.parametrize(
    "fault",
    [
        "expired",
        "late",
        "noncurrent",
        "missing_expectation",
        "round_changed",
        "selection_changed",
        "score_changed",
        "wrong_plan",
        "duplicate_key",
        "native_error",
        "duplicate",
        "misplaced",
        "disabled",
        "guard_disagreement",
        "nan",
        "wrong_algorithm",
        "missing_candidate",
    ],
)
def test_confirmation_rejects(tmp_path, fault):
    action, batch = sample(tmp_path)
    kwargs = dict(expected_round="000123", expected_selected="B", expected_score=-20, now=11)
    rows = list(batch.results)
    index = next(i for i, r in enumerate(rows) if r.request_key.endswith(":id"))
    result = rows[index]
    if fault == "expired":
        batch.expired = True
    elif fault == "late":
        kwargs["now"] = 12.1
    elif fault == "noncurrent":
        batch.source_current = False
    elif fault == "missing_expectation":
        kwargs["expected_round"] = None
    elif fault == "round_changed":
        kwargs["expected_round"] = "000122"
    elif fault == "selection_changed":
        kwargs["expected_selected"] = "A"
    elif fault == "score_changed":
        kwargs["expected_score"] = -19
    elif fault == "wrong_plan":
        rows[index] = replace(result, request_key="quiz.monitor.templates.v1:question:3")
    elif fault == "duplicate_key":
        rows[index] = rows[0]
    elif fault == "native_error":
        rows[index] = replace(result, status=S.ERROR)
    elif fault == "duplicate":
        rows[index] = replace(result, status=S.AMBIGUOUS, candidates=result.candidates * 2)
    elif fault == "misplaced":
        rows[index] = replace(result, candidates=(Candidate((400, 400, 64, 32), 0.99),))
    elif fault == "disabled":
        j = next(i for i, r in enumerate(rows) if r.request_key.endswith(":ready_guard"))
        rows[j] = replace(rows[j], status=S.NOT_FOUND, candidates=())
    elif fault == "guard_disagreement":
        rows[index] = replace(result, candidates=(Candidate((629, 556, 60, 32), 0.99),))
    elif fault == "nan":
        rows[index] = replace(
            result, candidates=(Candidate(result.candidates[0].box, float("nan")),)
        )
    elif fault == "wrong_algorithm":
        rows[index] = replace(result, algorithm="OCR")
    elif fault == "missing_candidate":
        rows[index] = replace(result, candidates=())
    batch.results = tuple(rows)
    observed = action.observe_step("pre_confirm", batch, **kwargs)
    assert observed.snapshot is None and not observed.state.targets


def test_action_digit_conflict_not_highest_score(tmp_path):
    action, batch = sample(tmp_path, "pre_select")
    rows = list(batch.results)
    i = next(i for i, r in enumerate(rows) if r.request_key.endswith(":question"))
    rows[i] = replace(rows[i], candidates=(replace(rows[i].candidates[0], text="7"),))
    batch.results = tuple(rows)
    result = action.observe_step("pre_select", batch, now=11)
    assert result.snapshot is None and not result.state.targets


@pytest.mark.xfail(
    strict=True, reason="R1 blocked: real zoom-guards/0007 duplicate is below native filter"
)
def test_known_real_zoom_duplicate_must_reject(tmp_path):
    action, batch = sample(tmp_path)
    rows = list(batch.results)
    for key, rival_score in (("id", 0.870514), ("ready", 0.865173)):
        i = next(i for i, r in enumerate(rows) if r.request_key.endswith(":" + key))
        rows[i] = replace(
            rows[i],
            all_candidates=(*rows[i].candidates, Candidate((618, 287, 64, 32), rival_score)),
        )
    batch.results = tuple(rows)
    result = action.observe_step(
        "pre_confirm", batch, expected_round="000123", expected_selected="B", now=11
    )
    assert not result.state.targets
