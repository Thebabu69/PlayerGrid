# Task Assignment: Survey Explorer 3 (Bereich C & Test Baseline)

**Your Working Directory**: `E:\Projekte\PlayerGrid\.agents\teamwork\explorer_survey_3`
**Your Role**: teamwork_preview_explorer
**Authoritative User Request**: `E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md` (You MUST read this first!)

## Objective
Survey and extract the specification and feature inventory for:
- Bereich C: Roomcards Web-UI (FA-RC-01 bis FA-RC-30)
And execute and document the baseline state of all test suites.

## Primary Sources
1. `E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md`
2. `E:\Projekte\PlayerGrid\docs\active\FUNKTIONALE_ANFORDERUNGEN.md`
3. `E:\Projekte\PlayerGrid\docs\active\UMSETZUNGSPLAN.md`
4. Codebase in `src/web/`, `src/player.py` (`--roomcards-only`), `data/.active_players.json`
5. Test suites under `tests/`:
   - `.\.venv\Scripts\python.exe -m pytest tests\`
   - `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py`
   - `.\.venv\Scripts\python.exe .\tests\check_flet_api.py`
   - `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py`
   *(Execute with `.\.venv\Scripts\python.exe`! Never use bare `python`)*

## Deliverables
Write a structured report to `E:\Projekte\PlayerGrid\.agents\teamwork\explorer_survey_3\report.md` containing:
1. Complete list of all features FA-RC-01 .. FA-RC-30 with requirements, behaviors, edge cases (PID handling, sync, fMP4/MJPEG preview streamer guard).
2. Execution results of the 4 test suites:
   - Passed / failed counts
   - Exact failure details (if any)
3. Current implementation mapping in `src/web/` and discrepancies/gaps detected.
4. Recommendations for milestone boundaries and interface contracts.
Write `handoff.md` and send a completion message to parent when done.


## 2026-10-08T20:58:37Z
Sender: eaa29b8f-5e7c-4c8d-9591-5b7121e37d8d
Priority: MESSAGE_PRIORITY_HIGH
Content:
You are Survey Explorer 3.
Your working directory is: E:\Projekte\PlayerGrid\.agents\teamwork\explorer_survey_3
Your task instructions are in: E:\Projekte\PlayerGrid\.agents\teamwork\explorer_survey_3\DISPATCH.md
Authoritative User Request is in: E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md (You MUST read this first!)

SURVEY OBJECTIVE:
1. Map the full specification and feature inventory for:
- Bereich C: Roomcards Web-UI (FA-RC-01 bis FA-RC-30)
Consult docs/active/FUNKTIONALE_ANFORDERUNGEN.md, docs/active/UMSETZUNGSPLAN.md, and source code under src/web/ and src/player.py.
2. Run baseline verification commands using .\.venv\Scripts\python.exe:
- .\.venv\Scripts\python.exe -m pytest tests\
- .\.venv\Scripts\python.exe .\tests\verify_player_grid.py
- .\.venv\Scripts\python.exe .\tests\check_flet_api.py
- .\.venv\Scripts\python.exe .\tests\verify_web_ui.py
(Ensure you always use .\.venv\Scripts\python.exe on Windows!).
Enumerate all FA-RC requirements, map against src/web/, and record exact test execution results and baseline status.
Write your full report to E:\Projekte\PlayerGrid\.agents\teamwork\explorer_survey_3\report.md.
Write handoff.md in your working directory and notify parent via send_message with a concise summary.
