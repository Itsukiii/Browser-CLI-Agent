# Zoom80 settling evidence · 2026-12-05

Base lite@3114463. One unavailable-endpoint attempt, followed by one real geometry-only attempt after the user started isolated Edge. No Quiz click attempt followed the real failure. Existing evidence/manifest unchanged.

## Exact commands

```powershell
$env:BCA_CDP_ENDPOINT='http://127.0.0.1:9341'
$env:BCA_OCR_MODEL=(Resolve-Path .maa-models/ppocr-v3-en).Path
$env:BCA_QUIZ_OWNED_CLICK_EXPERIMENT='1'
.venv/Scripts/python.exe -m tests.lite.stability_probe docs/evidence/LITE-04/04.2-zoom80-settling/geometry-live-process -- .venv/Scripts/python.exe -m tests.lite.quiz_scoped_click_probe docs/evidence/LITE-04/04.2-zoom80-settling/geometry-live docs/evidence/LITE-04/04.2-action-streamlining --zoom80-baseline --geometry-only
```

The earlier unavailable-endpoint command was identical except output directories `geometry-process` and `geometry`. Its exit 1 was before session connection; no Target, native instance or keys existed. The empty geometry directory is not tracked by Git; its process stderr and telemetry are retained. No preflight report was written because connection precedes the probe's cleanup try/finally.

Actual Edge attempt `geometry-live`: exit 1, three shortcuts each dispatched once; 100/90/80 reached after 3/2/2 passive samples, same owned window. Maximize returned a different geometry from the approved baseline. One Maa observation was current but expired and BusinessState refused it. No clicks, no score settlement. `geometry-live/report.json`, `01-01.json`, `01-01.png`, process stdout/stderr/telemetry are raw evidence. The three `.py.txt` files snapshot the exact real-run implementation; there was no post-live implementation correction.

`analysis.json` is derived from these records. Its offline dimension-only replay calls the existing guard with recorded Maa/raw dimensions and deliberately stops at its first rejection; it does not claim to replay native recognition, source freshness or remaining identity checks. Live `check_capture()` was not reached because the business stale guard failed earlier.

## Regression

```powershell
$env:BCA_OCR_MODEL=(Resolve-Path .maa-models/ppocr-v3-en).Path
.venv/Scripts/python.exe -m pytest tests/lite/test_quiz_zoom80_geometry.py tests/lite/test_quiz_click_gate.py tests/lite/test_quiz_action.py tests/lite/test_vision_native.py tests/lite/test_cli_config.py -m 'not browser_integration'
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe format --check src tests examples plugins
.venv/Scripts/mypy.exe
.venv/Scripts/python.exe -m build
```

Final related regression: 161 passed, 1 historical xfail in 11.40s (`regression-final.txt`). Prior `regression.txt`: 160 passed / 1 xfail before the final window-move test. `guards-final.txt`: 51 passed. Ruff/format/mypy/build passed (240 files formatted; 111 mypy source files). Final Ruff/format rerun follows the final test addition; mypy/build apply to the same unchanged implementation. No full offline suite, clean wheel install, or further real Edge experiment was performed.

Text SHA256 uses CRLF→LF normalization; PNG hashes raw bytes. Historical strict xfail, OpenCV failure and earlier zoom failures remain intact. Single primary Agent; native/Edge work serial.
