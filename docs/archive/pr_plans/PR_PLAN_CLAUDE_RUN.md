Claude Run Plan — Sequence & Orchestration

Ziel
- Reihenfolge und Befehle bereitstellen, damit Claude die vier PR-Aufgaben autonom ausführt und verifiziert.

Priorität & Reihenfolge
1) feat/fix-dlcb-fallback (höchste Priorität — Tests depend on this)
2) test/dl-cb-error-paths (tests depend on fallback refactor)
3) fix/download-target-validation (UI behavior)
4) infra/structured-download-logs (infra, can follow or run in parallel)

Für jeden PR (Standard-Checklist für Claude)
- git checkout -b <branch>
- Implement changes as per docs/prompts/<prompt>.txt and docs/PR_PLAN_*.md
- Add unit tests under tests/
- Run python -m py_compile <changed files>
- Set PYTHONPATH='.' and run pytest for the new tests only
- If tests pass: git add, git commit -m "<commit subject>\n\nCo-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
- git push -u origin <branch>
- Open PR with template (see PR template below)

PR Template (use for each PR)
Title: <short title from PR plan>

Body:
- Kurzbeschreibung des Problems
- Dateien geändert
- Tests hinzugefügt und wie sie laufen: PYTHONPATH='.' pytest -q tests/<file>.py
- Verifikations-Schritte (py_compile + pytest)
- Risiken & Rollback-Anleitung
- Links: docs/prompts/<prompt>.txt, docs/log_analysis_20260710.md

Commands (PowerShell snippets)
- Set repo root as current dir
- $env:PYTHONPATH = '.'; git checkout -b feat/fix-dlcb-fallback; # edit files; python -m py_compile ...; pytest -q tests\test_dl_cb_fallback.py; git add .; git commit -m "..."; git push -u origin feat/fix-dlcb-fallback

Notes for Claude
- Always include the Co-authored-by commit trailer
- Do not run long-running network/subprocess commands in tests; use mocks
- Keep German UI copy for messages
- If an attempted change touches packaging or bundled ffmpeg/yt-dlp, stop and request human approval

If you want, start with running feat/fix-dlcb-fallback now. Otherwise I create the branches & PR drafts locally (no push) for review.