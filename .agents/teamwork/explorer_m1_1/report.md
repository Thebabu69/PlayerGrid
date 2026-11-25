# GAP-TK-01 Investigation Report: Shortcut Key D Discrepancy

**Date**: 2026-10-08  
**Author**: Explorer M1-1 (`teamwork_preview_explorer`)  
**Scope**: GAP-TK-01 (`src/player/player_grid.py` vs `src/ui/player_window_mixin.py`)  
**Status**: COMPLETE (Read-Only Investigation)

---

## 1. Executive Summary

When pressing shortcut key `D` (or `d`) in the desktop player app, the keyboard event handler in `src/player/player_grid.py:679` executes `self._toggle_download_panel()`. However, `PlayerGridFlet` does **not** define `_toggle_download_panel()`. The actual method implemented in `src/ui/player_window_mixin.py:222` is `toggle_download_panel(self, _=None)`.

At runtime, pressing `D` causes an immediate `AttributeError`:
```
AttributeError: 'PlayerGridFlet' object has no attribute '_toggle_download_panel'. Did you mean: 'toggle_download_panel'?
```

This bug was previously undetected by unit tests because `tests/player/test_keyboard_hover_controls.py:184` masked it by dynamically monkeypatching `grid_app._toggle_download_panel = lambda: called.append("panel")`, attaching a non-existent method directly to the test instance.

---

## 2. Problem Statement & Code Discrepancy

### 2.1 The Fault Site
- **File**: `src/player/player_grid.py`
- **Lines 678–679**:
  ```python
  elif key == "D":
      self._toggle_download_panel()
  ```
- **Context**: Inside `_on_keyboard_event(self, e: ft.KeyboardEvent)`. `key` is normalized via `key = (e.key or "").upper()`.

### 2.2 The Actual Implementation
- **File**: `src/ui/player_window_mixin.py`
- **Lines 222–227**:
  ```python
  def toggle_download_panel(self, _=None):
      """Schaltet download panel um."""
      self.download_panel_collapsed = not self.download_panel_collapsed
      self._save_app_settings(download_panel_collapsed=self.download_panel_collapsed)
      self._update_grid_height()
      self.page.update()
  ```
- **Interface Contract**: Public method taking optional argument `_=None` so that it can serve both as a direct programmatic call and as a Flet UI button click event handler (`ControlEvent`).

### 2.3 Other Call Sites of `toggle_download_panel`
- **File**: `src/player/player_grid.py`
- **Line 494**:
  ```python
  self.download_panel_toggle_button = ft.OutlinedButton(
      ...
      on_click=self.toggle_download_panel,
  )
  ```
- **File**: `tests/verify_player_grid.py`
- **Line 1603**:
  ```python
  inst.toggle_download_panel()
  ```

Every other caller in the codebase already uses the canonical public method `toggle_download_panel`.

---

## 3. Root Cause Analysis & Test Masking

### 3.1 Pattern Continuation Trap
In `src/player/player_grid.py:_on_keyboard_event`, the developer implemented several private helper methods prefixed with `_toggle_`:
- `self._toggle_global_mute()`
- `self._toggle_player_mute(...)`
- `self._toggle_global_play_pause()`
- `self._toggle_player_play_pause(...)`
- `self._toggle_window_fullscreen()`

When wiring key `D`, the developer inadvertently followed this naming pattern and wrote `self._toggle_download_panel()` instead of the existing public mixin method `self.toggle_download_panel()`.

### 3.2 False-Positive Test Masking
In `tests/player/test_keyboard_hover_controls.py:181-188`:
```python
def test_d_key_toggles_download_panel(grid_app):
    """Taste D schaltet das Download-Panel um."""
    called = []
    grid_app._toggle_download_panel = lambda: called.append("panel")
    event = types.SimpleNamespace(key="d", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == ["panel"]
```
Because Python permits dynamic attribute assignment on object instances, assigning `grid_app._toggle_download_panel = ...` added a new attribute onto `grid_app`. The test did not verify that `_toggle_download_panel` was an existing method of `PlayerGridFlet` or `PlayerWindowMixin`, causing the test to pass with 100% false confidence while the actual runtime code was broken.

---

## 4. Evidence Chain

### 4.1 Ripgrep Code Search
- Searching `_toggle_download_panel` across the entire repository yielded only 3 occurrences:
  1. `src/player/player_grid.py:679` (the bug call site)
  2. `tests/player/test_keyboard_hover_controls.py:184` (the mock that masked the bug)
  3. `tests/verify_player_grid.py:1599` / 1611 (comments/test names testing `toggle_download_panel`)

### 4.2 Python Runtime Verification
Running `hasattr` on a real `PlayerGridFlet` instance via `.\.venv\Scripts\python.exe`:
```
toggle_download_panel: True
_toggle_download_panel: False
```

Triggering keyboard event `key="d"` on an unmocked instance:
```
Traceback (most recent call last):
  File "src/player/player_grid.py", line 679, in _on_keyboard_event
    self._toggle_download_panel()
    ^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'PlayerGridFlet' object has no attribute '_toggle_download_panel'. Did you mean: 'toggle_download_panel'?
```

---

## 5. Mixin MRO & Architectural Alignment

`PlayerGridFlet` inherits from:
```python
class PlayerGridFlet(
    PlayerStateMixin,
    PlayerSettingsMixin,
    PlayerWindowMixin,
    PlayerDialogsMixin,
    PlayerDownloadMixin,
    PlayerRecordingMixin,
    PlayerSourcesMixin,
    PlayerRenderMixin,
):
```
`PlayerWindowMixin` is responsible for window dimensions, grid resizing, and panel collapsing/expanding (Rule 7: Mixin MRO & Typing).
`toggle_download_panel(self, _=None)` belongs in `src/ui/player_window_mixin.py` because it coordinates window layout recalculations (`self._update_grid_height()`) and settings persistence (`self._save_app_settings(download_panel_collapsed=...)`).

---

## 6. Exact Fix Strategy

### 6.1 Primary Change: `src/player/player_grid.py`
Change line 679 from `self._toggle_download_panel()` to `self.toggle_download_panel()`:

```diff
--- a/src/player/player_grid.py
+++ b/src/player/player_grid.py
@@ -676,7 +676,7 @@ class PlayerGridFlet(
         elif key == "R":
             self.open_roomcards_web()
         elif key == "D":
-            self._toggle_download_panel()
+            self.toggle_download_panel()
         elif key == "ESCAPE":
             if getattr(self.page.window, "full_screen", False):
                 self._toggle_window_fullscreen()
```

### 6.2 Defensive Alias in `src/ui/player_window_mixin.py`
To provide defense-in-depth and prevent any external or future call referencing `_toggle_download_panel` from crashing:

```diff
--- a/src/ui/player_window_mixin.py
+++ b/src/ui/player_window_mixin.py
@@ -227,6 +227,9 @@ class PlayerWindowMixin:
         self._update_grid_height()
         self.page.update()
 
+    # Alias fuer Rueckwaertskompatibilitaet und defensive Absicherung
+    _toggle_download_panel = toggle_download_panel
+
     def set_cols(self, value: int):
```

### 6.3 Update Existing Test in `tests/player/test_keyboard_hover_controls.py`
Update line 184 to target `toggle_download_panel`:

```diff
--- a/tests/player/test_keyboard_hover_controls.py
+++ b/tests/player/test_keyboard_hover_controls.py
@@ -181,7 +181,7 @@ def test_numeric_keys_change_columns(grid_app, num_key, expected_cols):
 def test_d_key_toggles_download_panel(grid_app):
     """Taste D schaltet das Download-Panel um."""
     called = []
-    grid_app._toggle_download_panel = lambda: called.append("panel")
+    grid_app.toggle_download_panel = lambda: called.append("panel")
     event = types.SimpleNamespace(key="d", ctrl=False, shift=False, alt=False)
     grid_app._on_keyboard_event(event)
     assert called == ["panel"]
```

---

## 7. Proposed Regression Unit Tests

To guarantee that the method actually exists and is called without masking mocks, add the following two regression tests to `tests/player/test_keyboard_hover_controls.py`:

```python
def test_player_grid_has_toggle_download_panel_in_mro():
    """GAP-TK-01: Verifiziert, dass toggle_download_panel in der MRO von PlayerGridFlet vorhanden ist."""
    from src.player.player_grid import PlayerGridFlet
    assert hasattr(PlayerGridFlet, "toggle_download_panel"), "PlayerGridFlet muss toggle_download_panel besitzen"
    assert callable(getattr(PlayerGridFlet, "toggle_download_panel"))


def test_d_key_executes_real_toggle_download_panel_without_attribute_error(grid_app):
    """GAP-TK-01 Regressions-Test: Taste D und d fuehren echtes toggle_download_panel ohne AttributeError aus."""
    # Keine Mock-Ersetzung von toggle_download_panel!
    grid_app._update_grid_height = lambda: None
    grid_app._save_app_settings = lambda **kwargs: None

    initial_state = grid_app.download_panel_collapsed
    assert initial_state is False

    # 1. Taste 'd' (Kleinbuchstabe)
    event_lower = types.SimpleNamespace(key="d", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event_lower)
    assert grid_app.download_panel_collapsed is True, "Panel muss nach 'd' eingeklappt sein"

    # 2. Taste 'D' (Grossbuchstabe)
    event_upper = types.SimpleNamespace(key="D", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event_upper)
    assert grid_app.download_panel_collapsed is False, "Panel muss nach 'D' wieder ausgeklappt sein"
```

---

## 8. Risk & Impact Assessment

- **Risk Level**: Zero / Negligible.
- **Side Effects**: None. `toggle_download_panel` is already thoroughly tested in `tests/verify_player_grid.py:1603` and used on the UI button in `player_grid.py:494`.
- **Performance Impact**: None.
- **Specification Impact**: Resolves FA-TK-01 item "D Downloadpanel ein/aus" completely.
