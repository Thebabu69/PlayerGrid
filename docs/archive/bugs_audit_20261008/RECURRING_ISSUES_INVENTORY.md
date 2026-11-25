# Recurring Issues Inventory (P1–P9)

This inventory lists recurring bugs, their FA IDs, current status, and recommended next steps. Additions only; do not overwrite existing active files.

| ID | FA / Tag | Short description | Status | Notes / Next action |
|----|----------|-------------------|--------|---------------------|
| P1 | FA-DL-09 | Orphaned ffmpeg processes after app exit (taskkill fallback) | done (needs manual verify) | Tests green; manual verification with real ffmpeg required. Acceptance: Task Manager screenshot + ffprobe of final files.
| P2 | FA-UI-01 | Grid shrink/duplicate video cards after closing players | open | Repro case and Red-test needed. Suspect _remove_entry_from_layout/grid.update mismatch.
| P3 | FA-DL-10 | Download panel refresh stalls intermittently | open | Likely linked to P2/P4. Add logging and Red-test.
| P4 | FA-DL-08 | Duplicate recorders for same room | open | Ensure _find_active_download canonicalization and test for single recorder per room.
| P5 | FA-WEB-01 | Web UI window-size POST 400 due to rapid events | open | Debounce and minimum size checks; Playwright test required.
| P6 | FA-WEB-02 | Raw HTML appears in subject/description | open | Server-side strip_html required; Playwright content check.
| P7 | DOC-01 | Documentation mismatch: queue removal vs code | open (decision: remove queue) | Align docs or change code. Decision recorded in UMSETZUNGSPLAN.
| P8 | DOC-02 | Leftover archive docs, missing alt/README, docstrings | open | Move select verification docs into docs/active/archive and add README in alt/.
| P9 | TEST-01 | Tests green but some are tautological or insufficient (T1–T9) | open | Fix tautologies, add Red-before-Green tests, clarify headless vs manual acceptance.
| P10 | FA-UI-02 | Player progress bar shows incorrect initial/updated values | open | Set slider initial value to 0 and ensure _update_player_card_progress_ui called after card creation; add Red-test and UI verification.

Notes:
- This file is additive and intended to live in docs/active. It mirrors the checklist from the consolidation audit and should be updated when a P# transitions state.
- For manual acceptance steps, reference docs/active/ACCEPTANCE_CRITERIA_ADDITIONS.md.
