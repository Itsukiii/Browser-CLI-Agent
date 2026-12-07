# Controlled 80% window evidence · 2026-12-07

Base lite@d1e77b1. Predeclared outer bounds: A1240×1152, B1060×1152. No third geometry. A stopped before resize/native due foreign foreground. B initial screen had an experimental caller bug (expected_selected passed to settlement); fixed only expectations, retained old records and performed one corrected screen of the same B geometry. Corrected B12/12, independent matrix20/20. One actual click-run preparation then failed foreground verification before Ctrl+0; no Quiz input, no click retry.

## Commands

```powershell
$env:BCA_CDP_ENDPOINT='http://127.0.0.1:9341'
$env:BCA_OCR_MODEL=(Resolve-Path .maa-models/ppocr-v3-en).Path
$env:BCA_QUIZ_OWNED_CLICK_EXPERIMENT='1'
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-zoom80-controlled/candidate-a-process -- .venv/Scripts/python.exe -m tests.lite.quiz_controlled_probe docs/evidence/LITE-04/04.2-zoom80-controlled/candidate-a a
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-zoom80-controlled/candidate-b-process -- .venv/Scripts/python.exe -m tests.lite.quiz_controlled_probe docs/evidence/LITE-04/04.2-zoom80-controlled/candidate-b b
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-zoom80-controlled/candidate-b-corrected-process -- .venv/Scripts/python.exe -m tests.lite.quiz_controlled_probe docs/evidence/LITE-04/04.2-zoom80-controlled/candidate-b-corrected b
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-zoom80-controlled/matrix-live-process -- .venv/Scripts/python.exe -m tests.lite.quiz_controlled_probe docs/evidence/LITE-04/04.2-zoom80-controlled/matrix b --matrix
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-zoom80-controlled/clicks-process -- .venv/Scripts/python.exe -m tests.lite.quiz_scoped_click_probe docs/evidence/LITE-04/04.2-zoom80-controlled/clicks docs/evidence/LITE-04/04.2-action-streamlining --controlled
```

All output folders refuse overwrite. Historical source snapshots candidate-a-probe.py.txt / candidate-b-probe.py.txt / candidate-b-corrected-probe.py.txt distinguish the corrections and staged extension. Current final-source snapshots include the matrix entry and added click gate; they are not claimed as the earlier executed source.

An extra launch typo before matrix-live used `.venv/Scripts.python.exe`, which does not exist. Monitor subprocess creation raised FileNotFoundError (WinError2) before any child/Edge experiment; `matrix-process` contains empty stdout/stderr, no process.json. Console stack was not separately redirected; this note preserves the error and exact typo. It was not a second matrix execution.

Read-only B rows all use fixture-only test clock/selection; real click entry uses real clock, but never reached capture or input. Existing SCENARIOS has 12 ordinary positives, 7 unsafe negatives and 1 allowed off-ROI-duplicate control; all20 pass. Do not mislabel all8 confirmation variants as unsafe/rejected. New fixed manifest `tests/lite/controlled_click_evidence.json` pins 66 files (corrected screen + matrix); old242-file manifest unchanged.

Raw reports include full source geometry, native job/candidates, frame IDs, requested/actual bounds, step age/native timings, fixture oracle, cleanup. Per-frame JSON/PNG written after native close to avoid measuring evidence serialization as recognition time. `analysis.json` is derived. Original failures remain unchanged.

## Validation commands

```powershell
.venv/Scripts/python.exe -m pytest tests/lite/test_quiz_controlled_probe.py tests/lite/test_quiz_zoom80_geometry.py tests/lite/test_quiz_click_gate.py tests/lite/test_quiz_action.py tests/lite/test_vision_native.py tests/lite/test_cli_config.py -m 'not browser_integration'
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check src tests examples plugins
.venv/Scripts/mypy.exe
.venv/Scripts/python.exe -m build
```

176 passed,1 historical xfail in17.08s. Ruff/format/mypy/build passed. No full offline suite, clean-wheel install or public CLI integration claimed. No subagents used. Edge/Maa and native tests serial. SHA256.json canonicalizes text CRLF to LF, binary PNG bytes unchanged.
