# Sourcery Dry-Run Report

Use this file to summarize the output of a `sourcery --dry-run` scan for the refactor/ tree.
Fill the fields below after running:

Commands run
- sourcery refactor --dry-run refactor/ > sourcery_report.txt
- (optional) head -n 200 sourcery_report.txt

Summary
- date: 
- scanned_path: refactor/
- total_files_checked: 
- suggestions_count: 
- suggested_changes_files: []

High-level breakdown
- readability_changes: []
- idiomatic_python_changes: []
- complexity_reductions: []

High-priority suggestions (must-review)
1. File: <path>
   - description: <why high priority>
   - risk: <semantic risk if any>

Potential semantic risks (review carefully)
- <list potential risky suggestions>

Apply recommendation
- recommendation: (apply_all | apply_safe | do_manual)
- reason: 

Post-apply checklist
- [ ] python -m py_compile refactor/**/*.py
- [ ] Run headless verifier: python alt\archive\_verify_player_grid.py
- [ ] Run targeted pytest tests
- [ ] Code review + PR

Raw output
- sourcery_report.txt: (attach or paste relevant excerpts)

Notes & next steps
- reviewer: 
- follow-up tasks:
  - create PR branch rcw1/sourcery-apply if apply chosen
  - run CI + tests

