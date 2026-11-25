PR Plan: feat/fix-dlcb-fallback

Sicherheitsheader: Dieser Plan liefert nur Patches, Tests und Instruktionen. Keine externen Prozesse ausführen. Tests müssen Mocks verwenden.

Ziel
- Robustere yt-dlp Format‑Fallback in refactor/runtime/dl_cb.py (oder download_strategy.py).

Branch
- feat/fix-dlcb-fallback

Betroffene Dateien (primär)
- refactor\runtime\dl_cb.py
- refactor\runtime\download_strategy.py (optional helper)
- tests\test_dl_cb_fallback.py
- docs\prompts\fix_dl_cb_format_fallback.txt (Referenz)

Detaillierte Schritte (für Claude)
1) Checkout & Setup
   - git checkout -b feat/fix-dlcb-fallback
   - Set PYTHONPATH='.' for tests.
2) Implement helper select_yt_dlp_format(preferred_formats, info) in download_strategy.py or dl_cb.py:
   - Try preferred_formats in order.
   - If yt-dlp raises an exception with message 'Requested format is not available', select next compatible format using a mapping (e.g., mp4 -> best[ext=mp4], webm fallback) or fall back to 'best'.
   - Keep logic minimal and unit-testable.
3) Add structured fallback logging
   - Use refactor.runtime.settings.DATA_DIR to write a JSON-line in DATA_DIR / 'download_errors.log' or append to existing dl_cb log path.
   - Format: {"ts": "ISO8601", "error_type": "format_fallback", "source": "<source>", "attempted_format": "<fmt>", "chosen_format": "<fmt>", "runner": "dl_cb"}
   - Use atomic write (tmp + os.replace) or simple append if tests mock file IO.
4) Ensure UI contract
   - On recoverable fallback, return chosen_format and status that caller can map to UI message (German): "Format nicht verfügbar — auf Format {chosen} zurückgefallen." If unrecoverable, raise a well-typed exception or return a dict with error info.
5) Tests
   - Add tests/test_dl_cb_fallback.py:
     * Mock the yt-dlp call to raise an exception on first attempt (msg contains 'Requested format is not available'), then return success on fallback.
     * Mock file writes to assert structured log line created.
     * Assert the function returns chosen_format and worker proceeds (or returns expected dict).
6) Verification
   - python -m py_compile refactor\runtime\dl_cb.py download_strategy.py tests\test_dl_cb_fallback.py
   - PYTHONPATH='.' pytest -q tests\test_dl_cb_fallback.py
7) Commit & PR
   - Commit message:
     "Fix dl_cb: fallback to available yt-dlp format; add unit test

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
   - Push branch and open PR with description: summary, files, test commands, verification steps, link to docs/prompts/fix_dl_cb_format_fallback.txt

Akzeptanzkriterien
- Neuer Unit-Test besteht
- py_compile erfolgreich
- Structured fallback log present in mocked write
- UI layer can display German message (if applicable)

Rollback
- git revert <commit> or reset branch and force-push
