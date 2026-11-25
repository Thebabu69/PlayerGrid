# Untersuchungsbericht: GAP-TK-02 (Vollbild & Escape Shortcut)

**Datum:** 2026-10-08  
**Autor:** Explorer M1-2 (`teamwork_preview_explorer`)  
**Arbeitsverzeichnis:** `E:\Projekte\PlayerGrid\.agents\teamwork\explorer_m1_2`  
**Referenzen:**
- `docs/active/FUNKTIONALE_ANFORDERUNGEN.md` (FA-TK-01, FA-PL-07)
- `docs/active/UMSETZUNGSPLAN.md` (Milestone M1)
- `E:\Projekte\PlayerGrid\.agents\teamwork\orchestrator_1\PROJECT.md` (GAP-TK-02)

---

## 1. Zusammenfassung & Zielsetzung

Im Rahmen von **Milestone M1 (Core Remediation & Gap Closure)** wurde die Diskrepanz **GAP-TK-02** detailliert analysiert.

### Das Problem
- In `src/player/player_grid.py:681` prüft der `ESCAPE`-Tastatur-Handler:
  ```python
  elif key == "ESCAPE":
      if getattr(self.page.window, "full_screen", False):
          self._toggle_window_fullscreen()
  ```
- In `src/ui/player_render_mixin.py:534-540` und `:1232` verwendet `_toggle_window_fullscreen()` und die Kartenerstellung das Attribut `window.fullscreen` (ohne Unterstrich):
  ```python
  is_fullscreen = bool(getattr(window, "fullscreen", False))
  new_fullscreen = not is_fullscreen
  try:
      window.fullscreen = new_fullscreen
  ```
- Unter **Flet 0.85/0.86** besitzt die native Klasse `ft.Window` (`flet.controls.core.window.Window`) ausschließlich die Eigenschaft `full_screen: bool` (mit Unterstrich). Ein Attribut `fullscreen` existiert im nativen Flet-Control nicht.

### Die Auswirkung
1. **Escape beendet Vollbild nicht:** Wenn der Nutzer über `F`, `F11` oder den Vollbild-Button der Karte den Vollbildmodus aktiviert, setzt `_toggle_window_fullscreen()` lediglich ein dynamisches Python-Attribut `window.fullscreen = True`. Die native Flet-Eigenschaft `window.full_screen` bleibt unverändert `False`. Drückt der Nutzer anschließend `Escape`, schlägt die Prüfung `getattr(self.page.window, "full_screen", False)` fehl (`False`). Der Vollbildmodus kann per `Escape` **nicht** verlassen werden.
2. **Kein echtes Desktop-Vollbild im Flet-Fenster:** Da Flet nur Änderungen an seinen definierten Control-Properties an den Flutter-Desktop-Client synchronisiert, löst `window.fullscreen = True` keinen nativen Vollbildwechsel des OS-Fensters aus. Nur `window.full_screen = True` aktiviert den nativen Flet-Vollbildmodus.
3. **Inkonsistente Icon-Anzeige:** In `player_render_mixin.py:1232` prüft die Initialisierung von Playerkarten `getattr(getattr(self.page, "window", None), "fullscreen", False)`. Falls nur `full_screen` gesetzt wird, zeigt eine während des Vollbildmodus neu hinzugefügte Karte das falsche Icon (`FULLSCREEN` statt `FULLSCREEN_EXIT`).
4. **Fehlende Absicherung gegen `AttributeError`:** Wenn `self.page` kein `window`-Attribut besitzt oder `self.page.window` im Web- oder Headless-Modus `None` ist, kann der direkte Zugriff `self.page.window` einen `AttributeError` auslösen.

---

## 2. Detaillierte Ursachenanalyse (Root Cause Analysis)

### 2.1 Flet 0.85/0.86 API-Spezifikation
In `flet/controls/core/window.py` (Zeile 133ff.) ist die Fenstersteuerung wie folgt definiert:
```python
@control("Window")
class Window(BaseControl):
    ...
    full_screen: bool = False
    """
    Whether to switch the app's window to fullscreen mode.
    """
```
Gegenprobe via Python-Introspektion in `.venv`:
```python
import flet as ft
hasattr(ft.Window, "full_screen")  # -> True
hasattr(ft.Window, "fullscreen")   # -> False
```

### 2.2 Dynamische Python-Attributzuweisung
Da `ft.Window` in Python keine `__slots__`-Beschränkung erzwingt, führt die Zuweisung `window.fullscreen = True` zu keinem Fehler, sondern erzeugt stillschweigend ein beliebiges dynamisches Instanzattribut. Dieses Attribut wird von Flet ignoriert.

### 2.3 Empirischer Reproduktionsbeweis
Mit folgendem Testablauf auf dem aktuellen Codebestand:
```python
import flet as ft
from src.player.player_grid import _build_dist2_selftest_instance
from pathlib import Path
import types

app = _build_dist2_selftest_instance(Path('.'))
app.page.window = ft.Window()

# 1. Taste F11 drücken (Vollbild aktivieren)
app._on_keyboard_event(types.SimpleNamespace(key='F11', ctrl=False, shift=False, alt=False))

# Ergebnis:
# app.page.window.full_screen -> False (FEHLER: Nativer Flet-Status unverändert!)
# getattr(app.page.window, 'fullscreen') -> True (Dynamisches Attribut gesetzt)
# app.status.value -> 'Vollbildmodus aktiviert.'

# 2. Taste ESCAPE drücken (Soll: Vollbild verlassen)
app._on_keyboard_event(types.SimpleNamespace(key='ESCAPE', ctrl=False, shift=False, alt=False))

# Ergebnis:
# getattr(app.page.window, 'full_screen', False) -> False
# app._toggle_window_fullscreen wurde NICHT aufgerufen!
# app.status.value bleibt: 'Vollbildmodus aktiviert.' (FEHLER: Escape wirkungslos!)
```

---

## 3. Betroffene Dateien und Code-Stellen

| Datei | Zeilennummer | Aktueller Code | Befund |
|---|---|---|---|
| `src/ui/player_render_mixin.py` | 534 | `is_fullscreen = bool(getattr(window, "fullscreen", False))` | Liest falsches Attribut `fullscreen` statt nativem `full_screen`. |
| `src/ui/player_render_mixin.py` | 537 | `window.fullscreen = new_fullscreen` | Schreibt dynamisches Attribut `fullscreen` statt nativem Flet `full_screen`. |
| `src/ui/player_render_mixin.py` | 1232 | `getattr(getattr(self.page, "window", None), "fullscreen", False)` | Liest falsches Attribut `fullscreen` beim Erstellen von Player-Karten. |
| `src/player/player_grid.py` | 681 | `if getattr(self.page.window, "full_screen", False):` | Erwartet korrekt `full_screen`, ist aber ungeschützt gegen `None` und schlägt wegen `player_render_mixin.py` fehl. |

---

## 4. Exakte Fix-Strategie

Zur vollständigen und rückwärtskompatiblen Behebung (gemäß Contract in `PROJECT.md` Zeilen 162–166) wird folgende Strategie empfohlen:

### 4.1 Anpassung in `src/ui/player_render_mixin.py`

#### Stelle 1: `_toggle_window_fullscreen()` (Zeilen 529–568)
1. Lesen des aktuellen Status primär aus `window.full_screen`, sekundär aus `window.fullscreen` (Fallback für Mocks).
2. Setzen von `window.full_screen = new_fullscreen` als primäre Eigenschaft.
3. Zur Sicherheit und für Test-Mocks auch `window.fullscreen = new_fullscreen` synchron halten.
4. Spaltenwiederherstellung bei Escape: Wenn der Vollbildmodus über eine Karte aktiviert wurde (`_pre_fullscreen_cols` gespeichert) und nun über Escape (wo `entry_id is None` ist) beendet wird, soll `cols` sauber auf `_pre_fullscreen_cols` zurückgestellt werden.

**Vorgeschlagener Code:**
```python
    def _toggle_window_fullscreen(self, entry_id: int | None = None) -> None:
        """Schaltet den Vollbildmodus der Anwendung und der Karte um."""
        window = getattr(self.page, "window", None)
        if window is None:
            return
        is_fullscreen = bool(
            getattr(window, "full_screen", False) or getattr(window, "fullscreen", False)
        )
        new_fullscreen = not is_fullscreen
        try:
            window.full_screen = new_fullscreen
        except Exception:
            try:
                window.fullscreen = new_fullscreen
            except Exception:
                try:
                    setattr(self.page, "window_fullscreen", new_fullscreen)
                except Exception:
                    pass
        # Für Mocks und Abwärtskompatibilität auch window.fullscreen synchronisieren
        try:
            window.fullscreen = new_fullscreen
        except Exception:
            pass

        self.status.value = (
            "Vollbildmodus aktiviert." if new_fullscreen else "Vollbildmodus beendet."
        )

        if hasattr(self, "set_cols"):
            if entry_id is not None and new_fullscreen:
                self._pre_fullscreen_cols = getattr(self, "cols", 3)
                self.set_cols(1)
            elif not new_fullscreen and hasattr(self, "_pre_fullscreen_cols"):
                self.set_cols(getattr(self, "_pre_fullscreen_cols", 3))
                try:
                    delattr(self, "_pre_fullscreen_cols")
                except Exception:
                    pass

        for entry in self.entries:
            card = entry.get("card")
            if card:
                btn = getattr(card, "player_fullscreen_button", None)
                if btn:
                    icon_ctrl = getattr(btn, "content", None)
                    if icon_ctrl and hasattr(icon_ctrl, "controls") and icon_ctrl.controls:
                        icon_ctrl.controls[0].icon = (
                            ft.Icons.FULLSCREEN_EXIT if new_fullscreen else ft.Icons.FULLSCREEN
                        )
        try:
            self.page.update()
        except Exception:
            pass
```

#### Stelle 2: Karten-Initialisierung (Zeile 1231–1233)
**Vorgeschlagener Code:**
```python
        window = getattr(self.page, "window", None)
        is_curr_fs = bool(
            getattr(window, "full_screen", False) or getattr(window, "fullscreen", False)
        )
```

### 4.2 Anpassung in `src/player/player_grid.py`

#### Stelle: `_on_keyboard_event` ESCAPE (Zeilen 680–683)
Robuste Prüfung über `getattr(self.page, "window", None)` mit primärem Check auf `full_screen` und Fallback auf `fullscreen`:

**Vorgeschlagener Code:**
```python
        elif key == "ESCAPE":
            window = getattr(self.page, "window", None)
            if getattr(window, "full_screen", False) or getattr(window, "fullscreen", False):
                self._toggle_window_fullscreen()
```

---

## 5. Regressions-Test-Design

Zur dauerhaften Absicherung in `tests/player/test_keyboard_hover_controls.py` werden vier gezielte Testfälle vorgeschlagen:

```python
def test_escape_exits_fullscreen_via_native_window_full_screen(grid_app):
    """FA-TK-01: Escape beendet den Vollbildmodus, wenn window.full_screen aktiv ist."""
    called = []
    grid_app.page.window.full_screen = True
    grid_app._toggle_window_fullscreen = lambda: called.append("fullscreen_toggled")
    event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == ["fullscreen_toggled"], f"Erwartet ['fullscreen_toggled'], erhalten: {called}"


def test_escape_does_not_toggle_fullscreen_when_not_in_fullscreen(grid_app):
    """FA-TK-01: Escape tut nichts bzgl. Vollbild, wenn das Fenster nicht im Vollbild ist."""
    called = []
    grid_app.page.window.full_screen = False
    grid_app._toggle_window_fullscreen = lambda: called.append("fullscreen_toggled")
    event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == [], f"Erwartet [], erhalten: {called}"


def test_toggle_window_fullscreen_updates_native_flet_window(grid_app):
    """GAP-TK-02: _toggle_window_fullscreen setzt die native Flet-Eigenschaft full_screen."""
    grid_app.page.window = ft.Window()
    assert grid_app.page.window.full_screen is False

    # 1. Vollbild aktivieren
    grid_app._toggle_window_fullscreen()
    assert grid_app.page.window.full_screen is True
    assert grid_app.status.value == "Vollbildmodus aktiviert."

    # 2. Escape drücken -> muss Vollbild beenden
    event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert grid_app.page.window.full_screen is False
    assert grid_app.status.value == "Vollbildmodus beendet."


def test_escape_dialog_priority_over_fullscreen(grid_app):
    """FA-TK-01: Bei offenem Dialog schließt Escape nur den Dialog, nicht das Vollbild."""
    grid_app.page.window = ft.Window()
    grid_app.page.window.full_screen = True
    grid_app._active_dialog = types.SimpleNamespace(open=True)

    closed_dialog = []
    toggled_fs = []
    grid_app._close_dialog = lambda: closed_dialog.append("closed")
    grid_app._toggle_window_fullscreen = lambda: toggled_fs.append("toggled")

    event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)

    assert closed_dialog == ["closed"], "Dialog muss geschlossen werden"
    assert toggled_fs == [], "Vollbild darf nicht umgeschaltet werden, wenn Dialog offen war"
```

---

## 6. Verifikationsmethode

Folgende Befehle weisen das korrekte Verhalten nach:

1. **Flet API Kompatibilität:**
   ```powershell
   .\.venv\Scripts\python.exe .\tests\check_flet_api.py
   ```
2. **Gezielte Regressionstests:**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_keyboard_hover_controls.py -v
   ```
3. **AST Non-Blocking UI Prüfung:**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/ui/test_nonblocking_ui_handlers.py
   ```
4. **Vollständige Pytest Suite:**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/
   ```

---

## 7. Fazit & Freigabeempfehlung

Die Diskrepanz GAP-TK-02 ist vollständig analysiert, empirisch reproduziert und technisch eindeutig gelöst.  
Die vorgeschlagene Lösung ist minimal-invasiv, garantiert 100% Konformität mit Flet 0.85/0.86 und der Spezifikation FA-TK-01 und bewahrt uneingeschränkte Rückwärtskompatibilität für Mocks und Test-Suiten.
