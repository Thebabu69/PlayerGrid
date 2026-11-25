Release notes — Recent work

Date: 2026-07-10

Highlights
- Core fixes applied and merged (PR #31): removed duplicate _find_entry and hardened download-refresh loop to survive transient exceptions.
- Automation: run_plan.ps1 added/extended to run Claude prompts as background jobs with centralized logging to docs/claude_responses.
- run_tasks_parallel.bat unified to use run_plan.ps1 (central runner) for consistent logging and background handling.
- Multiple Claude prompts and responses recorded in docs/prompts and docs/claude_responses (G3, G6, T16-6, E1, E2, E3, consolidate).
- Prompt for DVR handoff (dvr-hand-off) added and marked in-progress in the task DB for future implementation.

Notes
- All edited files were py_compile checked where applicable.
- Branch fix/core-e1-e2 was merged and remote branch deleted.

Next recommended steps
1. Review E3 (Tkinter→Flet) changes and run the headless verifier.
2. Decide on implementing the DVR handoff module (T16-6).
