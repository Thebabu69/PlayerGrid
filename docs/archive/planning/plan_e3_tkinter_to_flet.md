Plan: E3 — Replace tkinter dialogs with Flet AlertDialog / FilePicker

STATUS: Step 1 (pick_local_files → FilePicker) implemented and verified. Completed changes archived in docs/archiv_tasks_done_20260710.md.

STAND 2026-07-16: Die tatsächliche Umsetzung weicht vom unten skizzierten
Callback-Muster ab — es wurde stattdessen die awaitbare Flet-API genutzt
(installierte Flet-Version 0.85.3 unterstützt das nativ):
- `ft.FilePicker` + `on_result`-Callback → `await picker.pick_files(...)` /
  `await picker.get_directory_path(...)`; betroffene Methoden sind jetzt
  `async def` (`player_dialogs_mixin.py::pick_local_files`,
  `player_recording_mixin.py::choose_download_directory`,
  `browser_actions.py::_choose_download_directory`).
- `page.overlay.append(picker)` → `page.services.append(picker)`.
- Manuelles `dlg.open = True; page.dialog = dlg; page.update()` →
  `page.show_dialog(dlg)` / `page.pop_dialog()`
  (`player_window_mixin.py::_show_dialog/_close_dialog`,
  `player_download_mixin.py`, `__main__.py`).
- Bekannte Testschuld: zwei Unit-Tests in `alt/archive/_verify_player_grid.py`
  ("dialogs: show marks dialog open ...", "dialogs: close clears active
  dialog ...") prüfen noch das alte manuelle Contract und schlagen fehl, weil
  `page` dort ein `MagicMock` ist und `show_dialog()`/`pop_dialog()` die alten
  Seiteneffekte (`dialog.open`, `page.dialog`) nicht mehr simuliert. App-Start
  und `py_compile` sind unauffällig; das ist vermutlich reine Testschuld, kein
  Laufzeitfehler — noch nicht behoben.

Ziel
- Entfernen aller synchronen tkinter-basierten Dialoge und Ersetzen durch asynchrone Flet-Dialoge (AlertDialog, FilePicker) ohne UI‑Regressions.

Scope (betroffene Bereiche)
- refactor/player/player_dialogs_mixin.py (pick_local_files, _prompt_single_line, _prompt_multi_line, _prompt_history_selection, _confirm_duplicate, _attach_text_context_menu)
- player_recording_mixin.py (calls into _confirm_duplicate / recording flow)
- player_download_mixin.py (uses _confirm_duplicate in synchronous flows)

Schritte (incremental)
1) Pick files → FilePicker (low risk)
   - Replace pick_local_files with ft.FilePicker + on_result callback.
   - Verify: python -m py_compile refactor/player/player_dialogs_mixin.py; run headless verifier; manual FilePicker smoke.

2) Single/Multi-line prompts → AlertDialog (medium)
   - Implement _prompt_single_line/_prompt_multi_line returning via callback/promise pattern.
   - Update call sites that expect sync return to accept callback or use continuation.
   - Verify: py_compile + headless verifier + UI smoke for dialogs.

3) History selection & context menu → AlertDialog / Flet built-ins (medium)
   - Replace _prompt_history_selection with AlertDialog containing selectable list.
   - Remove _attach_text_context_menu.

4) Confirm duplicate (high risk)
   - Split synchronous recording start flows into (a) pre-check and (b) continuation callback invoked after AlertDialog result.
   - Update player_recording_mixin._start_recording_process and player_download_mixin call sites to be continuation-friendly.
   - Add regression tests for recording start/stop control flow.

Verification & QA
- After each step run: python -m py_compile <changed files>; python .\alt\archive\_verify_player_grid.py (headless verifier); manual UI smoke where necessary.
- Add small unit tests where possible to lock behavior (e.g., dialog-to-callback wiring).

Rollout
- Implement each step in its own branch/PR, include CHANGELOG entry and reviewer checklist.
- Merge sequentially; do not batch the high-risk confirm-duplicate change with other steps.

Estimate
- Step 1: 1–2 hours
- Step 2–3: 4–8 hours total
- Step 4: 6–12 hours (architectural changes + tests)

Notes
- Preserve German UI copy in all dialog labels/buttons.
- Keep changes minimal and well-tested; prefer callback style over blocking wrappers.
