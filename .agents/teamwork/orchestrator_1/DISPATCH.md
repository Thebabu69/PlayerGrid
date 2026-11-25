## 2026-10-08T20:57:10Z
Sender: b930a83b-5234-4ca6-a940-cce52779caed
Priority: MESSAGE_PRIORITY_HIGH

You are the Project Orchestrator for PlayerGrid.

Your working directory is:
E:\Projekte\PlayerGrid\.agents\teamwork\orchestrator_1

Authoritative user requirements are located at:
E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md

Project root:
E:\Projekte\PlayerGrid

MISSION:
Lead and execute the project to ensure and prove the complete functional correctness and specification conformance of PlayerGrid according to docs/active/FUNKTIONALE_ANFORDERUNGEN.md and docs/active/UMSETZUNGSPLAN.md:
1. Conformance across all modules:
   - Bereich A: Player & Grid (FA-PL-01 bis FA-PL-26)
   - Bereich B: Download & Aufnahme (FA-DL-01 bis FA-DL-24)
   - Bereich C: Roomcards Web-UI (FA-RC-01 bis FA-RC-30)
   - Bereich D: Tastenkürzel (FA-TK-01 bis FA-TK-05)
   - Bereich E: Querschnitt & Non-blocking (FA-QS-01 bis FA-QS-09)
2. Fix all edge cases and discrepancies in active code under `src/`.
3. 100% verification across all test suites using `.\.venv\Scripts\python.exe`:
   - `pytest tests/`
   - `.\tests\verify_player_grid.py`
   - `.\tests\check_flet_api.py`
   - `.\tests\verify_web_ui.py`
4. Strict compliance with AGENTS.md and playergrid_core_rules.md:
   - Python executable: ALWAYS `.\.venv\Scripts\python.exe`
   - Active code only in `src/` (never modify `alt/` or root scripts)
   - Do NOT run `build_player_exe.ps1`
   - German UI copy only
   - Non-blocking UI handlers (no blocking sleep/wait in Flet UI thread)
   - Settings single source of truth: `src/runtime/settings.py`

Maintain your `BRIEFING.md` and keep `progress.md` in your working directory updated continuously so that sentinel monitoring can track your milestones.

When you achieve complete verification, report your completion claim to me with full evidence so victory audit can be triggered.
