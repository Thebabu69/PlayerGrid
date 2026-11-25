# Task Assignment: Worker M1 (Core Remediation Implementation)

**Your Working Directory**: `E:\Projekte\PlayerGrid\.agents\teamwork\worker_m1`
**Your Role**: teamwork_preview_worker
**Authoritative User Request**: `E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md` (You MUST read this first!)
**Project Scope Document**: `E:\Projekte\PlayerGrid\.agents\teamwork\orchestrator_1\PROJECT.md`

## Input Reports (Read these first!)
1. `E:\Projekte\PlayerGrid\.agents\teamwork\explorer_m1_1\report.md` (GAP-TK-01 fix details)
2. `E:\Projekte\PlayerGrid\.agents\teamwork\explorer_m1_2\report.md` (GAP-TK-02 fix details)
3. `E:\Projekte\PlayerGrid\.agents\teamwork\explorer_m1_3\report.md` (GAP-DL-01 fix details)

## Exclusively Owned Files for Modification
- `src/player/player_grid.py`
- `src/ui/player_render_mixin.py`
- `src/runtime/settings.py`
- `tests/player/test_keyboard_hover_controls.py`
- `tests/runtime/test_settings_session_restore.py` (and/or dedicated regression test file under `tests/`)

## Task Details
1. **Fix GAP-TK-01** (`src/player/player_grid.py:679`):
   Change `self._toggle_download_panel()` to `self.toggle_download_panel()`.
   Update `tests/player/test_keyboard_hover_controls.py` so it asserts the real method `toggle_download_panel` without dummy monkeypatching.
2. **Fix GAP-TK-02** (`src/ui/player_render_mixin.py`):
   In `_toggle_window_fullscreen()` and fullscreen status handling (lines 534-540, 1232), use `window.full_screen` (the native Flet 0.85/0.86 property) instead of `window.fullscreen`.
   Ensure `player_grid.py:681` (`getattr(self.page.window, "full_screen", False)`) and `Escape` operate smoothly.
3. **Fix GAP-DL-01** (`src/runtime/settings.py`):
   In `_normalize_completed_download_entry()`, normalize and preserve `duration_seconds` and `log_file` in the returned dictionary. Add helper `_parse_duration_seconds()` and ensure `duration_seconds` is float/int/None and `log_file` is clean string.
   Add regression tests in `tests/runtime/test_settings_session_restore.py` (or `test_settings_history_normalization.py`).
4. **Run Verification Commands** using `.\.venv\Scripts\python.exe`:
   - `.\.venv\Scripts\python.exe -m pytest tests/`
   - `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py`
   - `.\.venv\Scripts\python.exe .\tests\check_flet_api.py`
   - `.\.venv\Scripts\python.exe -m pytest tests/ui/test_nonblocking_ui_handlers.py`
   Ensure 100% PASS with 0 failures!

## Mandatory Constraints & Rules
- Python executable: ALWAYS `.\.venv\Scripts\python.exe`
- Active code ONLY in `src/` (NEVER touch `alt/` or root scripts)
- German UI copy only
- Single state store: `src/runtime/settings.py`
- DO NOT run `build_player_exe.ps1`
- MANDATORY INTEGRITY WARNING:
  DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Write your report to `E:\Projekte\PlayerGrid\.agents\teamwork\worker_m1\report.md`.
Write `handoff.md` in your working directory and notify parent via `send_message`.


## 2026-10-08T21:23:10Z
[Message from parent eaa29b8f-5e7c-4c8d-9591-5b7121e37d8d]
You are Worker M1.
Your working directory is: E:\Projekte\PlayerGrid\.agents\teamwork\worker_m1
Your task instructions are in: E:\Projekte\PlayerGrid\.agents\teamwork\worker_m1\DISPATCH.md
Authoritative User Request is in: E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md (You MUST read this first!)
Project Scope is in: E:\Projekte\PlayerGrid\.agents\teamwork\orchestrator_1\PROJECT.md

INPUT REPORTS:
- E:\Projekte\PlayerGrid\.agents\teamwork\explorer_m1_1\report.md (GAP-TK-01)
- E:\Projekte\PlayerGrid\.agents\teamwork\explorer_m1_2\report.md (GAP-TK-02)
- E:\Projekte\PlayerGrid\.agents\teamwork\explorer_m1_3\report.md (GAP-DL-01)

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

EXCLUSIVE WRITE OWNERSHIP:
- src/player/player_grid.py
- src/ui/player_render_mixin.py
- src/runtime/settings.py
- tests/player/test_keyboard_hover_controls.py
- tests/runtime/test_settings_session_restore.py (and/or regression tests in tests/)

OBJECTIVE:
Implement the 3 fixes and their regression tests, then run the test suites using .\.venv\Scripts\python.exe to verify 100% pass:
- .\.venv\Scripts\python.exe -m pytest tests/
- .\.venv\Scripts\python.exe .\tests\verify_player_grid.py
- .\.venv\Scripts\python.exe .\tests\check_flet_api.py
- .\.venv\Scripts\python.exe -m pytest tests/ui/test_nonblocking_ui_handlers.py

Document your implementation and verification in E:\Projekte\PlayerGrid\.agents\teamwork\worker_m1\report.md and handoff.md, then notify parent via send_message.
