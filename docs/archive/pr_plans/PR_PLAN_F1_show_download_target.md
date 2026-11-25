PR Plan: F1_show_download_target — Show download target in dialog

> **STATUS: ARCHIVE (Done, Commit 7e365d5).** Pfadangabe „player_grid.py" ist vor-Refactoring; umgesetzt wurde es in `refactor/player/player_window_mixin.py` / `player_download_mixin.py`.

Summary:
- Add a small ft.Text control to download dialog showing current target directory.

Subtasks:
1. F1_step1_add_ui_element: add control in player_grid.py and layout
2. F1_step2_update_refresh_and_tests: update open_download_dialog and _refresh_download_dialog_state and py_compile

Branch: feat/show-download-target
Tests: py_compile + visual verification
Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
