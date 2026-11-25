PR Plan: fix/download-target-validation

Sicherheitsheader: Dieser Plan liefert nur Patches, Tests und Instruktionen. Keine UI-Pickers in Tests öffnen; alle UI interactions müssen gemockt werden.

Ziel
- Download-Dialog liefert sinnvolles Default-Download-Verzeichnis und verhindert Blocking-Validierung "Bitte Zielpfad angeben.".

Branch
- fix/download-target-validation

Betroffene Dateien
- refactor\player\player_download_mixin.py
- refactor\runtime\settings.py (nur falls helper anpassung nötig)
- refactor\player\player_settings_mixin.py (save_app_settings usage)
- tests\test_download_dialog_defaults.py
- docs\prompts\fix_download_target_validation.txt

Detaillierte Schritte (für Claude)
1) Branch
   - git checkout -b fix/download-target-validation
2) Implementation
   - In player_download_mixin.open_download_dialog (or builder): set initial target_dir = provided value or load_download_dir() from refactor.runtime.settings
   - If load_download_dir() returns non-existent path, try to create candidate dir (os.makedirs(..., exist_ok=True)) before showing dialog OR open a FolderPicker fallback (mocked in tests)
   - On dialog confirmation, call save_download_dir(resolved_path) so next dialog defaults to it
   - On empty/invalid input, show inline ft.Text message "Bitte Zielverzeichnis auswählen" and focus the picker control (UI code only)
3) Tests
   - tests/test_download_dialog_defaults.py: monkeypatch load_download_dir to return a temp path; simulate dialog open and assert initial value set; simulate missing dir and assert save_download_dir called after chooser selection (mock chooser)
   - Keep tests headless: do not invoke real Flet controls; mock the functions that build dialogs and pickers.
4) Verification
   - python -m py_compile refactor\player\player_download_mixin.py refactor\runtime\settings.py tests\test_download_dialog_defaults.py
   - PYTHONPATH='.' pytest -q tests\test_download_dialog_defaults.py
5) Commit & PR
   - Commit message: "Fix download dialog: default target and validation"
   - Include Co-authored-by trailer
   - PR description must include steps to manually test in UI (open dialog and observe default path), but tests must be mocked.

Akzeptanzkriterien
- Dialog defaults to APP settings download dir
- save_download_dir called on confirmation
- No silent blocking; inline message shown for invalid input (unit-testable behavior)

Rollback
- Revert commit or restore previous behavior
