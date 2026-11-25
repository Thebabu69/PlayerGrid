PR Plan: I9_favorites_tab — Favorites tab in Player

Summary:
- Add favorite toggle per player card and a Favorites filter/tab in the player UI. Reuse roomcard_favorites in settings.

Subtasks:
1. I9_step1_reuse_settings_favorites: expose settings helpers
2. I9_step2_ui_tabs_filter: add ft.Tabs or filter toggle to player UI
3. I9_step3_per_card_toggle: add star button per card and wiring
4. I9_step4_tests: unit tests for toggle & persistence

Branch: feat/player-favorites
Tests: py_compile + unit tests
Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
