# Native QA handoff (not executed)
Run only in an already authorized clean checkout at the exact #757 candidate SHA, with main 6ae52ac473e0c0acb43f7a311b4ee36299a79072 available locally. No dependency installation or additional cost requested.

1. `node tools/gameplay/native-qa-r19.cjs <40-character candidate SHA>` — 26 explicit Node suites, 120s per suite, exact HEAD / clean tree / main object preflight, JSON stdout including failures. Save downgrade test PASS confirms reproduction of known loss, not release acceptance.
2. Existing Playwright+Chromium only: `python tests/battle/battle_lab_r19_browser.py` — actual local standalone bytes, desktop and touch emulation, command selection, three challenge modes and skip/reset. No browser policy workaround. This is smoke, not accuracy timing, real touch or Android qualification.
3. Actual Android and native input timing, full save/restore, owner #320 conflict resolution and independent review remain required. No main merge or deployment. Do not mark browser pass until actual execution evidence.
