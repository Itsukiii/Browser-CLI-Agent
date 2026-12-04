# Zoom80 geometry attempt · 2026-12-05 (Asia/Shanghai)

Base lite@9f4cab9. Route A only; no new configuration was admitted. One real read-only attempt, exit 1; no retry or subsequent real click run.

## Exact live command

```powershell
$env:BCA_CDP_ENDPOINT='http://127.0.0.1:9341'
$env:BCA_OCR_MODEL=(Resolve-Path .maa-models/ppocr-v3-en).Path
$env:BCA_QUIZ_OWNED_CLICK_EXPERIMENT='1'
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-zoom80-click/geometry-process -- .venv/Scripts/python.exe -m tests.lite.quiz_scoped_click_probe docs/evidence/LITE-04/04.2-zoom80-click/geometry docs/evidence/LITE-04/04.2-action-streamlining --zoom80-baseline --geometry-only
```

`geometry-process` retains stdout/stderr and per-PID telemetry. `geometry/report.json` records the failure and complete cleanup. No PNG or per-frame JSON exists because zoom setup failed before the first recognition. No Quiz click jobs or CDP click confirmations occurred. Ctrl+0/Ctrl+- setup shortcuts did occur, guarded by the owned window title.

`executed-probe.py.txt` and `executed-window-helper.py.txt` are the exact executed source snapshots. After failure, final source was changed ONLY for diagnostic persistence and explicit zoom validation, tested offline. The old assert executed before saving baseline/actual metrics; consequently those measurements and window bounds are unavailable for this failure. They cannot be reconstructed. Final source now records window bounds before shortcuts, zoom metrics before validation, and absolute plus relative zoom in the error. It was NOT rerun on Edge.

`geometry-comparison.json` extracts the historical baseline and previous rejected geometry, with old outer window bounds explicitly null (not recorded). No historical report or 242-file admission manifest was modified.

## Regression commands

```powershell
$env:BCA_OCR_MODEL=(Resolve-Path .maa-models/ppocr-v3-en).Path
.venv/Scripts/python.exe -m pytest tests/lite/test_quiz_zoom80_geometry.py tests/lite/test_quiz_click_gate.py tests/lite/test_quiz_action.py tests/lite/test_vision_native.py tests/lite/test_cli_config.py -m 'not browser_integration'
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check src tests examples plugins
.venv/Scripts/mypy.exe
.venv/Scripts/python.exe -m build
```

150 passed, one unchanged historical xfail. Ruff/format/mypy/build passed; 240 Python files formatted, 111 mypy source files. Initial setup+gate unit tests before Edge: 36 passed (console output); final regression includes 7 setup/zoom tests and 33 gate tests. No full offline suite or clean wheel installation was run this round.

SHA256.json hashes text after CRLF-to-LF normalization and binary files unchanged. Raw failure logs and executed source snapshots remain immutable.
