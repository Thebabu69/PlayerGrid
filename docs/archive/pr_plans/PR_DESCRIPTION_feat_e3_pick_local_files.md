PR: Ensure FilePicker available in pick_local_files

Summary
- Ensure PlayerDialogsMixin.pick_local_files always has an ft.FilePicker available.
- build_app normally registers a FilePicker in page.overlay; this change makes pick_local_files resilient if that registration is missing by creating and appending a FilePicker at call time.

Changes
- refactor/player/player_dialogs_mixin.py: replace fallback message with on-demand FilePicker creation and robust error handling.

Testing
- python -m py_compile refactor/player/player_dialogs_mixin.py passed locally.

Notes
- No behavioral change when build_app already registers the FilePicker; adds safety for alternative embedding scenarios.

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
