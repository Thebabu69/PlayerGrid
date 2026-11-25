PR Draft: infra/structured-download-logs

Commands (PowerShell)
$env:PYTHONPATH = '.'
# 1. Create branch
git checkout -b infra/structured-download-logs

# 2. Implement logging helper and insert calls (see docs/PR_PLAN_infra_structured_download_logs.md and docs/prompts/infra_structured_download_logs.txt)

# 3. Syntax check
python -m py_compile refactor\runtime\dl_cb.py refactor\runtime\hls_download.py refactor\runtime\settings.py

# 4. Run tests
PYTHONPATH='.' pytest -q tests\test_structured_download_logs.py -q

# 5. Commit & push
git add refactor\runtime\logging_helpers.py refactor\runtime\dl_cb.py refactor\runtime\hls_download.py tests\test_structured_download_logs.py
git commit -m "Add structured JSON error logging for download workers

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
git push -u origin infra/structured-download-logs

PR Template
Title: Add structured JSON error logging for download workers

Body:
- Adds DATA_DIR/download_errors.log JSON-lines with schema: ts, error_type, source, attempted_format, runner, returncode, message
- Tests mock file IO and assert schema
- How to run: pytest -q tests\test_structured_download_logs.py

Notes: Writes must be atomic; tests mock os.replace.