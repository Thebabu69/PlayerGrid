# Handoff Report: GAP-TK-01 (Shortcut D Discrepancy)

**Agent**: Explorer M1-1 (`teamwork_preview_explorer`)  
**Type**: Hard Handoff (Investigation Complete)  
**Target Milestone**: M1 (Core Remediation & Gap Closure)  
**Date**: 2026-10-08  

---

## 1. Observation

1. In `src/player/player_grid.py:679`, the shortcut handler for key `D` executes:
   ```python
   elif key == "D":
       self._toggle_download_panel()
   ```
2. In `src/ui/player_window_mixin.py:222-228`, the method is implemented as:
   ```python
   def toggle_download_panel(self, _=None):
       """Schaltet download panel um."""
       self.download_panel_collapsed = not self.download_panel_collapsed
       self._save_app_settings(download_panel_collapsed=self.download_panel_collapsed)
       self._update_grid_height()
       self.page.update()
   ```
3. In `src/player/player_grid.py:494`, the UI toggle button connects directly to `self.toggle_download_panel`:
   ```python
   self.download_panel_toggle_button = ft.OutlinedButton(
       ...
       on_click=self.toggle_download_panel,
   )
   ```
4. Verbatim runtime execution using Python `.\.venv\Scripts\python.exe`:
   - Command:
     ```powershell
     .\.venv\Scripts\python.exe -c "from src.player.player_grid import _build_dist2_selftest_instance; inst = _build_dist2_selftest_instance(download_dir='data'); print('toggle_download_panel:', hasattr(inst, 'toggle_download_panel')); print('_toggle_download_panel:', hasattr(inst, '_toggle_download_panel'))"
     ```
   - Result:
     ```
     toggle_download_panel: True
     _toggle_download_panel: False
     ```
   - Invocation:
     ```powershell
     .\.venv\Scripts\python.exe -c "import types; from src.player.player_grid import _build_dist2_selftest_instance; inst = _build_dist2_selftest_instance(download_dir='data'); ev = types.SimpleNamespace(key='d', ctrl=False, shift=False, alt=False); inst._on_keyboard_event(ev)"
     ```
   - Verbatim Error Output:
     ```
     Traceback (most recent call last):
       File "<string>", line 1, in <module>
       File "E:\Projekte\PlayerGrid\src\player\player_grid.py", line 679, in _on_keyboard_event
         self._toggle_download_panel()
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^
     AttributeError: 'PlayerGridFlet' object has no attribute '_toggle_download_panel'. Did you mean: 'toggle_download_panel'?
     ```
5. In `tests/player/test_keyboard_hover_controls.py:181-188`, the existing unit test passes artificially because it monkeypatches the non-existent method onto the instance:
   ```python
   def test_d_key_toggles_download_panel(grid_app):
       """Taste D schaltet das Download-Panel um."""
       called = []
       grid_app._toggle_download_panel = lambda: called.append("panel")
       event = types.SimpleNamespace(key="d", ctrl=False, shift=False, alt=False)
       grid_app._on_keyboard_event(event)
       assert called == ["panel"]
   ```

---

## 2. Logic Chain

1. From **Observation 1 & 4**: `PlayerGridFlet` does not have any method named `_toggle_download_panel`. Dispatching key `D` or `d` directly crashes with `AttributeError`.
2. From **Observation 2 & 3**: `PlayerWindowMixin` provides `toggle_download_panel(self, _=None)`, which is already used by `download_panel_toggle_button` (`player_grid.py:494`) and verified in `tests/verify_player_grid.py:1603`.
3. From **Observation 5**: The unit test `test_d_key_toggles_download_panel` in `test_keyboard_hover_controls.py` created a false positive by attaching `_toggle_download_panel` at test time, thus masking the bug during automated test runs.
4. Therefore, the call in `src/player/player_grid.py:679` was a naming typo and must be corrected to `self.toggle_download_panel()`.
5. Simultaneously, `tests/player/test_keyboard_hover_controls.py:184` must be updated to target `grid_app.toggle_download_panel`, and an unmocked regression test must be added to prevent regression. Additionally, defining `_toggle_download_panel = toggle_download_panel` in `PlayerWindowMixin` provides defensive backwards compatibility.

---

## 3. Caveats

- **No other shortcuts broken**: Audited all other key shortcuts in `_on_keyboard_event` (`M`, `Space`, `1-8`, `F`, `F11`, `R`, `Esc`, `Ctrl+O`, `Ctrl+L`, `Ctrl+W`, `Ctrl+,`). All corresponding methods exist on `PlayerGridFlet` or its mixins.
- **Escape handling**: GAP-TK-02 concerns `window.full_screen` during Escape handling; this is tracked separately and did not affect this investigation.
- **Read-Only constraint**: No modifications were made to `src/` or `tests/` in accordance with the Explorer role.

---

## 4. Conclusion

GAP-TK-01 is fully diagnosed with absolute certainty.
1. Change `self._toggle_download_panel()` to `self.toggle_download_panel()` at `src/player/player_grid.py:679`.
2. Add defensive alias `_toggle_download_panel = toggle_download_panel` in `src/ui/player_window_mixin.py`.
3. Update `test_d_key_toggles_download_panel` in `tests/player/test_keyboard_hover_controls.py` to mock `toggle_download_panel`, and add unmocked regression tests verifying real execution and state toggling without `AttributeError`.

---

## 5. Verification Method

1. **Check Attribute Presence**:
   ```powershell
   .\.venv\Scripts\python.exe -c "from src.player.player_grid import PlayerGridFlet; assert hasattr(PlayerGridFlet, 'toggle_download_panel')"
   ```
2. **Execute Targeted Pytest Suite**:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_keyboard_hover_controls.py
   ```
3. **Run Player Grid Verifier**:
   ```powershell
   .\.venv\Scripts\python.exe tests/verify_player_grid.py
   ```
4. **Invalidation Condition**:
   If pressing `d` or `D` raises `AttributeError` or fails to flip `inst.download_panel_collapsed`, the fix is invalid.
