# Owned Quiz click evidence · 2026-12-04

Base: lite@473a8bede60aaffc031673832a718f5181b446a3. Single main Agent; serial Edge/Maa instances.

## Actual invocation (PowerShell)

```powershell
$env:BCA_CDP_ENDPOINT='http://127.0.0.1:9341'
$env:BCA_OCR_MODEL=(Resolve-Path .maa-models/ppocr-v3-en).Path
$env:BCA_QUIZ_OWNED_CLICK_EXPERIMENT='1'
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-owned-click/first-process -- .venv/Scripts/python.exe -m tests.lite.quiz_scoped_click_probe docs/evidence/LITE-04/04.2-owned-click/first docs/evidence/LITE-04/04.2-action-streamlining
```

Exit 1 is preserved: 80% nonraw actual size outside admitted profile. No retry, no later flow. Existing output paths deliberately cannot be reused.
`first/report.json` and 21 PNGs are raw evidence; `first-process` records stdout, stderr and per-PID CPU/RSS. `analysis.json` and `click-trace.json` are derived, not replacement evidence. Native Job `status` string is the Binding object's repr; `succeeded` is the actual native boolean. Job IDs/order and CDP confirmation are retained separately and paired in click-trace.

## Checks actually run

```powershell
.venv/Scripts/python.exe -m pytest tests/lite/test_quiz_click_gate.py -q
.venv/Scripts/python.exe -m pytest -m 'not browser_integration'
# Then set BCA_OCR_MODEL explicitly as above (without Edge tests):
.venv/Scripts/python.exe -m pytest tests/lite/test_vision_native.py tests/lite/test_cli_config.py -m 'not browser_integration'
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check src tests examples plugins
.venv/Scripts/mypy.exe
.venv/Scripts/python.exe -m build
```

Full offline: 990 passed, 37 skipped (explicit model absent), 74 deselected, 1 historical xfail. The model follow-up: 82 passed, including all 37 skips. Final gate: 33 passed (one missing-file guard test added after full regression). Static/build passed. These are separate runs, not an invented aggregate full-suite count. No new Edge experiment followed the stop.

Development-only corrections before the live experiment: initial gate unit run 2 failed/30 passed from manifest CRLF normalization mismatch; second run 1 failed/31 passed from report hashes still using raw CRLF. Corrected canonical LF hashing for JSON, unchanged binary PNG hashes; third run 32 passed. Early lint formatting issues corrected by Ruff format. No baseline evidence was changed. Earlier tool-console development outputs were not captured as standalone raw logs; this note records them explicitly.
