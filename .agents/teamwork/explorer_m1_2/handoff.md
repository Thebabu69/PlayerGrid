# Handoff Report: Explorer M1-2 (GAP-TK-02)

**Task**: Investigation of GAP-TK-02 (`window.full_screen` vs `window.fullscreen` / Escape Shortcut)  
**Agent**: Explorer M1-2 (`teamwork_preview_explorer`)  
**Working Directory**: `E:\Projekte\PlayerGrid\.agents\teamwork\explorer_m1_2`  
**Recipient**: Parent Orchestrator (`eaa29b8f-5e7c-4c8d-9591-5b7121e37d8d`)  

---

## 1. Observation

1. **`src/player/player_grid.py:680-683`:**
   ```python
   elif key == "ESCAPE":
       if getattr(self.page.window, "full_screen", False):
           self._toggle_window_fullscreen()
   ```
   The Escape handler checks `getattr(self.page.window, "full_screen", False)`.

2. **`src/ui/player_render_mixin.py:531-542`:**
   ```python
   window = getattr(self.page, "window", None)
   if window is None:
       return
   is_fullscreen = bool(getattr(window, "fullscreen", False))
   new_fullscreen = not is_fullscreen
   try:
       window.fullscreen = new_fullscreen
   except Exception:
       try:
           setattr(self.page, "window_fullscreen", new_fullscreen)
       except Exception:
           pass
   ```
   `_toggle_window_fullscreen()` checks `getattr(window, "fullscreen", False)` and sets `window.fullscreen = new_fullscreen` (without underscore).

3. **`src/ui/player_render_mixin.py:1231-1233`:**
   ```python
   is_curr_fs = bool(
       getattr(getattr(self.page, "window", None), "fullscreen", False)
   )
   ```
   The card creation logic checks `getattr(..., "fullscreen", False)` to choose between `ft.Icons.FULLSCREEN_EXIT` and `ft.Icons.FULLSCREEN`.

4. **Flet 0.85/0.86 Window API (`.venv/Lib/site-packages/flet/controls/core/window.py:133`):**
   ```python
   @control("Window")
   class Window(BaseControl):
       ...
       full_screen: bool = False
   ```
   Command verification:
   `.\.venv\Scripts\python.exe -c "import flet as ft; print(hasattr(ft.Window, 'full_screen'), hasattr(ft.Window, 'fullscreen'))"`
   Output: `True False`.

5. **Empirical Reproduction Run:**
   Tool command:
   ```powershell
   .\.venv\Scripts\python.exe -c "
   import flet as ft
   from src.player.player_grid import _build_dist2_selftest_instance
   from pathlib import Path
   import types

   app = _build_dist2_selftest_instance(Path('.'))
   app.page.window = ft.Window()

   # Press F11
   app._on_keyboard_event(types.SimpleNamespace(key='F11', ctrl=False, shift=False, alt=False))
   print('After F11 full_screen:', app.page.window.full_screen)
   print('After F11 fullscreen:', getattr(app.page.window, 'fullscreen', None))

   # Press ESCAPE
   print('Escape check:', getattr(app.page.window, 'full_screen', False))
   app._on_keyboard_event(types.SimpleNamespace(key='ESCAPE', ctrl=False, shift=False, alt=False))
   print('Status after Escape:', app.status.value)
   "
   ```
   Output:
   ```
   After F11 full_screen: False
   After F11 fullscreen: True
   Escape check: False
   Status after Escape: Vollbildmodus aktiviert.
   ```
   Escape was completely ignored and failed to exit fullscreen.

6. **Existing Test Coverage:**
   In `tests/player/test_keyboard_hover_controls.py:190-198`, `test_f_and_f11_toggle_fullscreen` merely mocks `grid_app._toggle_window_fullscreen = lambda: ...` and does not test `window.full_screen` or the real mixin implementation. Furthermore, lines 200-207 test `test_escape_closes_active_dialog` but no test existed for Escape exiting fullscreen.

---

## 2. Logic Chain

1. **Step 1 (API Definition):** Observation #4 proves that in Flet 0.85/0.86, `ft.Window` has the official property `full_screen` (with underscore). The property `fullscreen` does not exist.
2. **Step 2 (Silent Dynamic Assignment):** Observation #2 shows that `_toggle_window_fullscreen()` assigns `window.fullscreen = new_fullscreen`. Because Python allows adding arbitrary attributes to instances, Python sets `window.fullscreen` as an ad-hoc attribute without error. Crucially, the actual Flet control property `window.full_screen` remains `False`.
3. **Step 3 (Shortcut Check Failure):** Observation #1 shows that the Escape key handler in `player_grid.py:681` evaluates `getattr(self.page.window, "full_screen", False)`. Because `window.full_screen` was never set by Step 2, this evaluation returns `False`.
4. **Step 4 (Bug Manifestation):** As directly demonstrated in Observation #5, pressing Escape when in fullscreen does not execute `_toggle_window_fullscreen()`. Fullscreen mode cannot be exited via Escape.
5. **Step 5 (Auxiliary Discrepancy):** Observation #3 shows that card initialization also queries `window.fullscreen`. If `full_screen` is used, card initialization must be updated to query `window.full_screen` as well.
6. **Step 6 (Contract Alignment):** Per `PROJECT.md` (lines 162–166), `player_render_mixin.py` must read and set `window.full_screen`, matching `player_grid.py:681`.

---

## 3. Caveats

1. **Native OS Fullscreen Window Behavior:** In headless CI or environments without an active display server, `window.full_screen = True` updates the Flet Python control state, but Flutter OS window minimization/maximization is not visually verifiable without a GUI session. However, the Python state is 100% testable and verified.
2. **Mock Objects in Older Tests:** Some existing or hypothetical tests might have mocked `window.fullscreen`. To prevent any regression in tests or third-party wrappers, the fix strategy sets `window.full_screen` primarily, and also mirrors `window.fullscreen` secondarily.
3. **Column Restoration on Escape:** In `player_render_mixin.py:547-552`, when fullscreen was entered via a card button, `cols` was saved to `_pre_fullscreen_cols` and set to 1. When exiting via Escape (`entry_id is None`), the proposed fix also restores `cols` from `_pre_fullscreen_cols`, improving UX.

---

## 4. Conclusion

1. **Root Cause Confirmed:** The discrepancy is due to a naming mismatch: `player_render_mixin.py:534-540` and `:1232` use `fullscreen`, whereas Flet 0.85/0.86 and `player_grid.py:681` use `full_screen`.
2. **Fix Strategy:**
   - Update `src/ui/player_render_mixin.py`:
     - Line 534: Read `getattr(window, "full_screen", False) or getattr(window, "fullscreen", False)`.
     - Line 537: Set `window.full_screen = new_fullscreen` (and sync `window.fullscreen = new_fullscreen`).
     - Line 550–553: Restore `_pre_fullscreen_cols` when `not new_fullscreen` even if `entry_id is None`.
     - Line 1232: Read `getattr(window, "full_screen", False) or getattr(window, "fullscreen", False)`.
   - Update `src/player/player_grid.py`:
     - Line 680-683: Safely obtain `window = getattr(self.page, "window", None)` and check `getattr(window, "full_screen", False) or getattr(window, "fullscreen", False)`.
3. **Regression Tests:** Add 4 new tests to `tests/player/test_keyboard_hover_controls.py`:
   - `test_escape_exits_fullscreen_via_native_window_full_screen`
   - `test_escape_does_not_toggle_fullscreen_when_not_in_fullscreen`
   - `test_toggle_window_fullscreen_updates_native_flet_window`
   - `test_escape_dialog_priority_over_fullscreen`

---

## 5. Verification Method

To independently verify the investigation findings and proposed fix:

1. **Reproduce Discrepancy on Clean Codebase:**
   ```powershell
   .\.venv\Scripts\python.exe -c "
   import flet as ft, types
   from src.player.player_grid import _build_dist2_selftest_instance
   from pathlib import Path
   app = _build_dist2_selftest_instance(Path('.'))
   app.page.window = ft.Window()
   app._on_keyboard_event(types.SimpleNamespace(key='F11', ctrl=False, shift=False, alt=False))
   assert app.page.window.full_screen is False, 'Demonstrates bug: native full_screen not set'
   "
   ```
2. **Flet API Check:**
   ```powershell
   .\.venv\Scripts\python.exe .\tests\check_flet_api.py
   ```
3. **Execute Targeted Regression Tests:**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_keyboard_hover_controls.py -v
   ```
4. **AST Non-blocking UI Check:**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/ui/test_nonblocking_ui_handlers.py
   ```
5. **Full Pytest Suite:**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/
   ```

**Invalidation Conditions:**
If Flet changes `Window` property from `full_screen` back to `fullscreen`, or if `player_grid.py` drops Escape shortcut handling for fullscreen.
