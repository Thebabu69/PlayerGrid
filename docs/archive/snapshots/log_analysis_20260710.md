Log Analysis — 2026-07-10

Kurzfassung

- Quellen: logs/player_flow.log, logs/dl_cb_*.log
- Hauptbefunde:
  1. dl_cb worker frequently logs "Requested format is not available" (yt-dlp). This causes download failures and user-facing errors.
  2. Download dialog is sometimes blocked with "Bitte Zielpfad angeben." — users may not get a sensible default or the dialog validation is too strict.
  3. Many download player-handoff events are exercised and appear healthy; skipped handoffs occur when room already open (expected).
  4. Logs are JSON-lines for player_flow but dl_cb logs are plain yt-dlp output; error triage would benefit from more structured error entries.

Empfohlene Tasks

- fix/dl_cb_format_fallback: Improve dl_cb yt-dlp format selection and fallback strategy. When configured format is unavailable, auto-select a compatible format and surface a clear error message. Add unit test that simulates missing format.

- fix/download_target_validation: Ensure download dialog supplies/validates a sensible default download directory (APP_SETTINGS or DOWNLOAD_DIR_CONFIG). Prevent "Bitte Zielpfad angeben." blocking by auto-filling or showing an inline chooser.

- test/dl_cb_error_paths: Add tests that cover dl_cb error paths (format missing, ffmpeg missing, output write errors) and assert that the UI shows actionable messages.

- infra/structured_download_logs: Add structured JSON error logs in dl_cb and hls_download for machine-parsable triage; include fields: ts, error_type, source, attempted_format, runner, returncode, message.

Nächste Schritte

1. Erstelle die Todos (done by automation).
2. Priorität: fix/dl_cb_format_fallback, fix/download_target_validation.
3. Iteration: implement small patches + unit tests + targeted py_compile run + single-test pytest.

Anmerkung: Wenn gewünscht, kann ich jetzt Branches + minimal patches für die beiden Prioritäts-Fixes anlegen und Tests schreiben.
