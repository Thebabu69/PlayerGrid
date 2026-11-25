PR Draft: fix/download-target-validation

Commands (PowerShell)
$env:PYTHONPATH = '.'
# 1. Create branch
git checkout -b fix/download-target-validation

# 2. Implement changes (see docs/PR_PLAN_fix_download_target_validation.md and docs/prompts/fix_download_target_validation.txt)

# 3. Syntax check
python -m py_compile refactor\player\player_download_mixin.py refactor\runtime\settings.py

# 4. Run tests
PYTHONPATH='.' pytest -q tests\test_download_dialog_defaults.py -q

# 5. Commit & push
git add refactor\player\player_download_mixin.py refactor\runtime\settings.py tests\test_download_dialog_defaults.py
git commit -m "Fix download dialog: default target and validation

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
git push -u origin fix/download-target-validation

PR Template
Title: Fix download dialog: default target and validation

Body:
- Problem: dialogs can block with "Bitte Zielpfad angeben." when no default is filled.
- Changes: default to load_download_dir(), inline validation and chooser fallback, save_download_dir on confirm, tests.
- How to test: py_compile + targeted pytest

Notes: See docs/prompts/fix_download_target_validation.txt