# Task Assignment: Challenger M1-1 (Desktop Shortcuts & Fullscreen Stress Test)

**Your Working Directory**: `E:\Projekte\PlayerGrid\.agents\teamwork\challenger_m1_1`
**Your Role**: teamwork_preview_challenger
**Authoritative User Request**: `E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md` (You MUST read this first!)
**Project Scope Document**: `E:\Projekte\PlayerGrid\.agents\teamwork\orchestrator_1\PROJECT.md`
**Worker Handoff**: `E:\Projekte\PlayerGrid\.agents\teamwork\worker_m1\handoff.md`

## Objective
Empirically verify and stress-test the correctness and robustness of GAP-TK-01 and GAP-TK-02 fixes:
1. Write a standalone test script/oracle to stress-test `_on_keyboard_event` in `src/player/player_grid.py` and `_toggle_window_fullscreen` in `src/ui/player_render_mixin.py`.
2. Test adversarial conditions:
   - Rapid alternating presses of `d`, `D`, `ESCAPE`, `F`, `F11`.
   - Keyboard events when `self.entries` is empty.
   - Keyboard events when `_active_dialog` is set (ensure only ESCAPE closes dialog, others blocked).
   - Fullscreen toggled via card button then exited via `Escape`, and vice versa.
   - Restoration of column count (`_pre_fullscreen_cols`).
3. Run your stress tests using `.\.venv\Scripts\python.exe`.
4. Document findings, test scripts, and verdict (`CONFIRMED CORRECT` or `FAILED`) in `handoff.md`.


## 2026-10-08T21:36:54Z
You are Challenger M1-1.
Your working directory is: E:\Projekte\PlayerGrid\.agents\teamwork\challenger_m1_1
Your task instructions are in: E:\Projekte\PlayerGrid\.agents\teamwork\challenger_m1_1\DISPATCH.md
Authoritative User Request is in: E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md (You MUST read this first!)
Project Scope is in: E:\Projekte\PlayerGrid\.agents\teamwork\orchestrator_1\PROJECT.md
Worker Handoff is in: E:\Projekte\PlayerGrid\.agents\teamwork\worker_m1\handoff.md

Write adversarial stress tests and oracles for GAP-TK-01 and GAP-TK-02 (Shortcuts D, Escape, Fullscreen toggle state machine).
Run stress tests using .\.venv\Scripts\python.exe.
Document results, test scripts, and verdict in handoff.md, then notify parent via send_message.
