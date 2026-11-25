PR Draft: test/dl-cb-error-paths

Commands (PowerShell)
$env:PYTHONPATH = '.'
# 1. Create branch
git checkout -b test/dl-cb-error-paths

# 2. Implement tests (see docs/PR_PLAN_test_dl_cb_error_paths.md and docs/prompts/test_dl_cb_error_paths.txt)

# 3. Syntax check
python -m py_compile tests\test_dl_cb_errors.py refactor\runtime\dl_cb.py

# 4. Run tests
PYTHONPATH='.' pytest -q tests\test_dl_cb_errors.py -q

# 5. Commit & push
git add tests\test_dl_cb_errors.py
git commit -m "Add dl_cb error-path tests

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
git push -u origin test/dl-cb-error-paths

PR Template
Title: Add dl_cb error-path tests

Body:
- Add parametrized tests for missing format, ffmpeg missing, IO errors. Tests use mocks and are deterministic.
- How to run: PYTHONPATH='.' pytest -q tests\test_dl_cb_errors.py

Notes: If dl_cb needs tiny refactor to expose runner function for mocking, include it in same branch as minimal change.