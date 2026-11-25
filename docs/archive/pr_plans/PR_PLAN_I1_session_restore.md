PR Plan: I1_session_restore — Session restore for player cards

Summary:
- Persist active player cards into .session_cards.json via refactor/runtime/settings.py
- Restore on app start when no CLI initial_sources given

Subtasks:
1. I1_step1_add_settings_load_save: add load_session_cards()/save_session_cards()
2. I1_step2_serialize_session_cards: implement serialization in player_settings_mixin
3. I1_step3_restore_on_start: call restore in PlayerGridFlet init when appropriate
4. I1_step4_tests_and_pycompile: py_compile and small headless test

Branch: feat/session-restore
Tests: py_compile + small unit to assert load/save + restore call
Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
