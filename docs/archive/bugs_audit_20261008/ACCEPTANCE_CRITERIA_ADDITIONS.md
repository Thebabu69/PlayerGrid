# Acceptance Criteria Additions for Manual Verification

This file adds explicit manual acceptance checks for critical functional areas that automated tests currently mock or simplify. Additions only — keep existing docs unchanged.

## FA-DL-09: Process termination and orphan ffmpeg
- Start 3 real recordings using real ffmpeg/yt-dlp sources.
- Close the app with active recordings using the close dialog options.
- Verify in Task Manager: no `ffmpeg.exe` or `yt-dlp` recorder processes remain after 30s.
- Run `ffprobe` on produced .mkv files and record `duration`, `size_bytes`, and `format` in a report.
- Accept when no orphaned processes, final files playable, and metadata persisted.

## FA-UI-01: Grid removal and card identity
- Load 6 distinct streams into the grid.
- Close 2 players via the UI close action.
- Verify: visible grid contains exactly 4 distinct players, no duplicate video content.
- Verify grid status bar counters match visible cards.
- Accept when grid visuals and internal `entries` list align across restarts.

## FA-DL-08: Duplicate recorder protection
- Start a recorder for room X via UI; attempt to start it again.
- Verify only one recorder process for room X in Task Manager.
- Attempt overlapping recorder starts (manual + auto) and verify single active recorder.

## Web UI: window-size and safe text
- Use Playwright script to rapidly resize window and ensure server receives fewer than 5 window-size POSTs in 1s and no 400 responses.
- Inspect rendered subject/description: no raw `<a href=` fragments visible; links must be rendered safely or sanitized text.

## General rules for manual acceptance
- Each acceptance entry must include: steps executed, exact commands, and evidence (screenshots, task manager PID lists, ffprobe output).
- If any automated test contradicts manual acceptance, prefer manual evidence and add a Red-test reproducer in `tests/`.

Reference: docs/active/UMSETZUNGSPLAN.md and docs/active/RECURRING_ISSUES_INVENTORY.md
