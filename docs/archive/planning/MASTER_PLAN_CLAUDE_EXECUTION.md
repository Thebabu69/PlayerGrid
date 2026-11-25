MASTER-Plan für Claude-Ausführung — detailliert
Stand: 2026-07-10 10:26 CET
Zweck: Vollständig-detaillierte, nicht-exekutive Ausführungsanleitung (Pseudocode, Befehle, Tests, PR-Vorlage) für die vier priorisierten Tasks. Alles ist als Plan — nichts darf automatisch ausgeführt werden ohne Freigabe.

Allgemeine Regeln (unbedingt einhalten)
- Sicherheit: NIEMALS externe Prozesse unmocked in Tests starten (kein yt-dlp, ffmpeg, no network). Tests müssen Mocks verwenden.
- Windows-Pfade: Backslashes verwenden (\). Setze PYTHONPATH='.' bei Testausführung.
- Commit-Trailer: Jeder Commit enthält Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>.
- PRs: Verwende vorgefertigte PR-Pläne in docs/PR_PLAN_*.md und PR-Drafts in docs/pr_draft_*.md.
- Schreibweise Branches: type/short-desc: feat/fix-dlcb-fallback, fix/download-target-validation, test/dl-cb-error-paths, infra/structured-download-logs.

Priorität (reihenfolge)
1) feat/fix-dlcb-fallback (hoch)
2) fix/download_target_validation (hoch)
3) test/dl_cb_error_paths (mittel) — DEPENDS ON 1
4) infra/structured_download_logs (niedrig-mittel) — can follow or run parallel after 1

Task 1: feat/fix-dlcb-fallback
- Ziel: Robustere Format-Fallback-Logik in refactor\runtime\dl_cb.py (oder download_strategy helper) + Unit-Test.
- Branch: feat/fix-dlcb-fallback
- Betroffene Dateien: refactor\runtime\dl_cb.py (primär), optional refactor\runtime\download_strategy.py, tests\test_dl_cb_fallback.py
- Detaillierte Implementation Steps:
  1. Analysiere vorhandene yt-dlp invocation: suche subprocess or yt-dlp wrapper call in dl_cb.py.
  2. Extrahiere/implementiere helper select_yt_dlp_format(preferred_formats: list[str], info: dict) -> str:
     - Versuchslogik: iterate preferred_formats:
         try: run format probe (in production call yt-dlp --list-formats or read info_dict['formats'] if available)
         except Exception as e: if "Requested format is not available" in str(e): continue
     - If none succeed: choose 'best' (default)
     - Return chosen_format string
  3. Integrate: Before invoking yt-dlp/runner, call helper to determine chosen_format; pass to invocation.
  4. Structured logging on fallback: when a preferred format missing and a fallback chosen, write JSON-line to DATA_DIR/download_errors.log with fields {ts, error_type:'format_fallback', source, attempted_format, chosen_format, runner:'dl_cb'} (atomic write recommended: write to tmp file then os.replace).
  5. UI contract: if fallback occurs, the worker returns a structured status. If unrecoverable, worker returns structured error dict: {'error_type': 'format_unavailable', 'message': 'Format nicht verfügbar', 'source': src}
- Tests (tests/test_dl_cb_fallback.py):
  - Mock the yt-dlp invocation function to raise an Exception("Requested format is not available") on first format, then succeed on fallback with a fake success payload.
  - Mock file writes to capture structured log content and assert expected fields.
  - Assert helper returns chosen_format and worker proceeds to success path.
- Commands to run locally (validation only):
  - $env:PYTHONPATH='.'; python -m py_compile refactor\runtime\dl_cb.py refactor\runtime\download_strategy.py tests\test_dl_cb_fallback.py
  - PYTHONPATH='.' pytest -q tests\test_dl_cb_fallback.py
- Expected outputs: Tests pass, one JSON-line written (mocked) with 'format_fallback' when simulated.
- Estimate: 3–6 hours
- Risks: touching runner code may affect download naming; keep changes minimal and unit-tested.
- Rollback: revert commit or reset branch and force-push.

Task 2: fix/download_target_validation
- Ziel: Dialog liefert Default-Downloaddir und verhindert Blocking-Fehler.
- Branch: fix/download-target-validation
- Dateien: refactor\player\player_download_mixin.py, refactor\runtime\settings.py, refactor\player\player_settings_mixin.py, tests\test_download_dialog_defaults.py
- Implementation Steps:
  1. Find the download dialog builder (search for open_download_dialog/_build_download_dialog in player_download_mixin.py).
  2. Set initial target_dir = provided value or load_download_dir() from refactor.runtime.settings.
  3. If load_download_dir() returns non-existent path, attempt to create dir (os.makedirs(..., exist_ok=True)); if creation fails, present chooser fallback (in UI-coded path only; in tests, mock the chooser and assert save_download_dir called).
  4. On confirm: save_download_dir(resolved_path)
  5. Add inline validation: if field empty, set ui_message "Bitte Zielverzeichnis auswählen" and block acceptance until non-empty.
- Tests (tests/test_download_dialog_defaults.py):
  - monkeypatch load_download_dir to return tmp path; assert dialog initial value = tmp path.
  - simulate missing dir + mocked FolderPicker selection; assert save_download_dir called with chosen path.
- Commands to run locally:
  - python -m py_compile refactor\player\player_download_mixin.py refactor\runtime\settings.py tests\test_download_dialog_defaults.py
  - PYTHONPATH='.' pytest -q tests\test_download_dialog_defaults.py
- Estimate: 2–4 hours
- Risks: UI behavior must remain German; tests must not open real Flet pickers.

Task 3: test/dl_cb_error_paths
- Ziel: Add parametrized tests for dl_cb error situations (missing format, ffmpeg missing, write IO error).
- Branch: test/dl-cb-error-paths
- Files: tests\test_dl_cb_errors.py (new), small refactor in dl_cb.py if needed to expose runner function for mocking.
- Steps:
  1. Identify code units in dl_cb that call yt-dlp and ffmpeg; if inline, refactor minimally to expose run_yt_dlp() and run_ffmpeg() wrappers.
  2. Implement tests for cases:
     a) missing format — mock run_yt_dlp to raise Exception("Requested format is not available") then assert fallback or structured error.
     b) ffmpeg missing — mock run_ffmpeg to raise FileNotFoundError -> assert worker returns structured error and returncode non-zero.
     c) IO/write error — mock open/write to raise OSError -> assert failed state and structured log.
  3. Tests must assert structured log outputs (mock fs) or returned dicts.
- Commands:
  - python -m py_compile refactor\runtime\dl_cb.py tests\test_dl_cb_errors.py
  - PYTHONPATH='.' pytest -q tests\test_dl_cb_errors.py
- Estimate: 3–6 hours
- Dependencies: Depends on Task 1 if tests assume fallback API.

Task 4: infra/structured_download_logs
- Ziel: Append JSON-lines for critical download errors from dl_cb and hls_download.
- Branch: infra/structured-download-logs
- Files: refactor\runtime\logging_helpers.py (new) or add helpers in settings.py, modify dl_cb.py and hls_download.py, tests\test_structured_download_logs.py
- Steps:
  1. Implement helper in refactor\runtime\logging_helpers.py:
     - def write_download_error_log(payload: dict): ensure DATA_DIR exists; write JSON+"\n" atomically or append (tests mock os.replace).
  2. Insert calls in dl_cb/hls_download error handlers to call helper with schema:
     {"ts":"...","error_type":"...","source":"...","attempted_format":...,"runner":"dl_cb/hls_download","returncode":int|null,"message":"..."}
  3. Tests: mock file IO and assert that write_download_error_log called with correct schema.
- Commands:
  - python -m py_compile refactor\runtime\logging_helpers.py refactor\runtime\dl_cb.py refactor\runtime\hls_download.py tests\test_structured_download_logs.py
  - PYTHONPATH='.' pytest -q tests\test_structured_download_logs.py
- Estimate: 2–4 hours
- Notes: Consider log rotation later; not in scope now.

Orchestrations-Plan (sequencing + commands)
- Preparation:
  - Ensure working tree clean (no uncommitted changes). Commit or stash before starting.
  - Use branch: feature branches per above.
- Execution Steps (for each PR):
  1. git checkout -b <branch>
  2. Edit files per PR_PLAN + prompts
  3. python -m py_compile <changed files> ; fix syntax errors
  4. PYTHONPATH='.' pytest -q tests/<new_test>.py
  5. git add <files>; git commit -m "<subject>" -m "<long body>\n\nCo-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
  6. git push -u origin <branch>
  7. Open PR with prefilled PR template from docs/pr_draft_*.md

Verification & Gates (per PR)
- Syntax: python -m py_compile
- Unit: targeted pytest for new test(s) pass
- Regression: run headless verifier if touching player core (optional, run archive verify if available)
- Logs: new structured log entries present (mocked assertion in tests)
- UI: German text preserved in any user-facing message

PR Review Checklist
- Changes minimal and localized
- Tests exist and pass
- No real subprocesses invoked in tests
- Commit message + Co-authored-by trailer present
- PR description contains commands to reproduce checks

Deliverables (for each PR)
- Patch/diff
- New/updated tests
- py_compile + pytest output snippet (as proof)
- PR opened with template

Appendix — Exact commands snippets (PowerShell)
- Set env and run single test:
  $env:PYTHONPATH='.'; python -m py_compile <files>; PYTHONPATH='.' pytest -q tests\test_xxx.py -q

- Commit example:
  git add <files>
  git commit -m "Fix dl_cb: fallback to available yt-dlp format; add unit test\n\nCo-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"

- Push & PR: git push -u origin <branch>

Konservativer Zeitplan (empfohlen)
- T0 (0–1h): Review PR_PLAN and prompts; ensure tests skeleton present
- T1 (3–6h): Implement feat/fix-dlcb-fallback + tests + local validation
- T2 (2–4h): fix/download_target_validation + tests
- T3 (3–6h): test/dl_cb_error_paths implementing parametrized tests
- T4 (2–4h): infra structured logging and small doc updates

Abschluss
- Nach erfolgreichem Merge: update TODOs (mark done) and append short verification note to docs/archiv_tasks_done_20260710.md

Wenn du möchtest, kann ich jetzt eine Checkliste-Datei erzeugen (docs/CLAUDE_EXECUTION_CHECKLIST.md) mit den exakten Datei-/Zeilen-Hinweisen pro Patch und die Test-Assertions, damit Claude bei Ausführung nichts übersieht. Soll ich das anlegen? (Antwort: Ja/Nein)