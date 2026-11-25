PR Draft: feat/fix-dlcb-fallback

Zweck: Ready-to-run Anleitung für Claude, um Branch zu erstellen, Patch anzuwenden, Tests auszuführen und PR zu öffnen.

Commands (PowerShell)
$env:PYTHONPATH = '.'
# 1. Create branch
git checkout -b feat/fix-dlcb-fallback

# 2. Implement changes (edit files as per docs/PR_PLAN_fix_dl_cb_fallback.md and docs/prompts/fix_dl_cb_format_fallback.txt)

# 3. Quick syntax check
python -m py_compile refactor\runtime\dl_cb.py refactor\runtime\download_strategy.py

# 4. Run the targeted tests
PYTHONPATH='.' pytest -q tests\test_dl_cb_fallback.py -q

# 5. Commit & push
git add refactor\runtime\dl_cb.py refactor\runtime\download_strategy.py tests\test_dl_cb_fallback.py
git commit -m "Fix dl_cb: fallback to available yt-dlp format; add unit test

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
git push -u origin feat/fix-dlcb-fallback

PR Template (paste into PR body)
Title: Fix dl_cb: fallback to available yt-dlp format

Body:
- Problem: yt-dlp sometimes fails with "Requested format is not available" causing download failures.
- Changes: implement fallback format selection, structured fallback logging, unit test.
- How to test: Set PYTHONPATH='.'; python -m py_compile ...; pytest -q tests/test_dl_cb_fallback.py
- Risks: minimal; tests mock yt-dlp calls. Rollback: git revert.

Notes:
- Use docs/prompts/fix_dl_cb_format_fallback.txt as authoritative prompt for implementation details.