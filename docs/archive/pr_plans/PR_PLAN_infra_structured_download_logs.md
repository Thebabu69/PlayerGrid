PR Plan: infra/structured-download-logs

Sicherheitsheader: Only produce patches/tests/docs. Writes must be atomic in production; tests must mock file IO.

Ziel
- Add JSON-line structured error logging for download workers (dl_cb and hls_download).

Branch
- infra/structured-download-logs

Betroffene Dateien
- refactor\runtime\dl_cb.py
- refactor\runtime\hls_download.py
- refactor\runtime\settings.py (DATA_DIR)
- tests\test_structured_download_logs.py
- docs\prompts\infra_structured_download_logs.txt

Detaillierte Schritte (für Claude)
1) Branch
   - git checkout -b infra/structured-download-logs
2) Implement a small logging helper in refactor/runtime/settings.py or new module refactor/runtime/logging_helpers.py:
   - def write_download_error_log(payload: dict):
       * Ensure DATA_DIR exists
       * Use tmp file writing and os.replace to append atomically, or open append and write JSON+"\n"
       * Include fields: ts(ISO8601), error_type, source, attempted_format, runner, returncode, message
3) Insert calls at error catch sites in dl_cb and hls_download where exceptions occur. Do not remove existing plain-text logs — append JSON-lines additionally.
4) Tests
   - tests/test_structured_download_logs.py: monkeypatch file write to capture payload dict and assert fields and types
   - Ensure atomic write code path tested by mocking tmp file creation and os.replace
5) Verification
   - python -m py_compile refactor\runtime\dl_cb.py refactor\runtime\hls_download.py refactor\runtime\settings.py tests\test_structured_download_logs.py
   - PYTHONPATH='.' pytest -q tests\test_structured_download_logs.py
6) Commit & PR
   - Commit message: "Add structured JSON error logging for download workers"
   - Co-authored-by trailer
   - PR description: explain new log path, schema, and migration notes; update docs/RECENT_CHANGES.md or add docs/logging.md entry

Akzeptanzkriterien
- Tests validate JSON payload schema
- Worker error paths append JSON-line (mocked)
- No removal of existing logs

Operational notes
- New log file: DATA_DIR / 'download_errors.log' (recommended)
- Consider rotation/size limits in future work
