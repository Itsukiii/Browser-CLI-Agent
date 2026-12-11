# PC semantic completion evidence

Final user-confirmed source-rule outputs: `accepted-rule/{01,05,08,12,13,15}`.
Each contains annotated.png, state.json, report.md. Prior-stage baseline is
`../05.1-pc/after/`; do not overwrite it. All six are development samples this round.
`comparison.json` contains pre-source-confirmation object candidates and group evidence;
`comparison.md` records final source interpretation. `diagnostics` contains real crops,
all native blur experiment candidates and sanitized HUD/dora inspection sheets.
`performance.json` contains alternating old/new wheel three-process measurements.
`logs/source-rule-*` are final build/install/pytest/CLI evidence. Earlier logs preserve
intermediate results and the slow 08 run. No independent accuracy claim.

Commands: `python -m pytest tests/majsoul -q`; `python -m pytest -q`;
`python -m ruff check .`; `python -m mypy`; `python -m build`;
`python -m venv <clean-env>`; `<clean-env>/Scripts/python -m pip install <wheel>[majsoul]`.
Full offline command is in the handoff. Native tests and CLI runs were serial.
