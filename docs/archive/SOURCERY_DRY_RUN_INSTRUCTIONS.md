Sourcery dry-run instructions

Purpose
- Run Sourcery in dry-run to collect refactor suggestions for refactor/ and review before applying.

Prereqs
- Python & pip installed
- Optional: virtualenv (recommended)

Commands (local)
1. Install
   pip install sourcery-cli

2. Dry-run scan (preview)
   sourcery refactor --dry-run refactor/ > sourcery_report.txt

3. Review the report
   - Inspect suggested changes, file lists and categories.
   - Run py_compile and tests after applying suggestions.

4. Apply (only after review)
   sourcery refactor refactor/ --apply

Post-apply checklist
- python -m py_compile refactor/**/*.py
- Run headless verifier: python alt\archive\_verify_player_grid.py
- Run targeted pytest tests
- Commit changes on feature branch and open PR for review

Notes
- Use .sourcery.yaml to exclude legacy/docs/.venv
- Always run on a feature branch and require code review
- If Sourcery offers many large diffs, prefer incremental per-module changes

Report template (create after dry-run)
- total_files_checked:
- suggestions_count:
- high_priority_changes: list
- potential_semantic_risks: list
- next_steps:
