# Plan: Härtung der Test-Suite & Behebung von "Blinden PASS"-Tests

## Ziel & Problemstellung

Aktuell meldet die automatisierte Test-Suite (`verify_player_grid.py` und Pytest) **100% ALL PASS**, obwohl in der echten manuellen Benutzung zuvor wiederholt Fehler auffielen:

1. **Klick auf Kachel für Play/Pause:** Das unsichtbare oder sichtbare `status_overlay` blockierte Pointer-Events für den Klick, sodass Pause ging, aber kein Play mehr. Die Unittests prüften nur Handler-Zustände, nicht das Treffen des Ziels im Widget-Tree.
2. **Stop-All Sperre:** `stop_all` setzte `_shutdown_started = True`, wodurch Header-Menüs dauerhaft disabled blieben. Der Test prüfte nur, ob das Grid geleert wurde, nicht aber, ob Menüs danach klickbar blieben.
3. **Tempo-Regelung:** Menü-Items waren vorhanden, aber nur unidirektional oder im falschen Menüpfad.
4. **Explorer-Button:** Ordner öffnete sich, aber selektierte nicht die Datei im Windows Explorer bei relativen Pfaden oder Part-Dateien.

### Ursachen für "Falsch-Positive Tests" (Grün trotz Bug)

- **Excessive Mocks & Flet-Stubbing:** In `verify_player_grid.py` ist `flet` komplett über `sys.modules.setdefault("flet", MagicMock())` gemockt (Zeilen 18–26). Es findet kein echter Widget-Tree-Aufbau, kein Hit-Testing (Klickbarkeit) und kein Event-Dispatching statt.
- **Isolations-Lücken:** Tests testen Methoden isoliert (`inst._toggle_play()`), anstatt die Kette vom Klick-Event über das Stack-Overlay bis zur Player-Aktion auszulösen.
- **Fehlende Zustands-Invarianz-Prüfungen:** Wenn `stop_all()` aufgerufen wird, prüfte der Test `assert len(inst.entries) == 0`, aber nicht die Invariante `assert inst._shutdown_started is False` und `assert inst.header_menu.disabled is False`.

---

## Vorgeschlagene Verbesserungs-Strategie

```mermaid
flowchart TD
    A["Problem: Test meldet 'PASS', App hakt im Betrieb"] --> B["Ebene 1: Hit-Test & Overlay-Transparenz"]
    A --> C["Ebene 2: UI-Invarianten nach Aktionen"]
    A --> D["Ebene 3: Echter Flet Headless / Widget-Tree Test"]
    
    B --> B1["Kachel-Tree Prüfung: Liegt ein undurchlässiges Control über dem Video-Tap?"]
    C --> C1["Post-Action Invarianten: Menü-Aktivität, Slider-Werte, Event-Bindings"]
    D --> D1["Gezielte Interaktionstests mit echten Flet-Controls (ohne komplettes Sys-Mock)"]
```

---

## Geplante Maßnahmen

### 1. Invarianten & Interaktionstests in `verify_player_grid.py` nachrüsten

- **Test für `stop_all`:**
  - Aufruf von `inst._stop_all_streams()`.
  - Zusätzliche Assertion: `assert getattr(inst, "_shutdown_started", False) is False` und Prüfung, dass Menüs nicht gesperrt sind.
- **Test für Kachel-Overlay Hit-Testing & Klick-Play/Pause:**
  - Kachel-Aufbau über `PlayerCardBuilder`.
  - Verifizieren, dass `status_overlay.on_click` exakt mit dem Play/Pause-Handler der Kachel verdrahtet ist, wenn es sichtbar wird.
- **Test für Explorer-Button Dateiselektion:**
  - Testfall, der `_open_file_in_explorer(path)` mit relativen Pfaden und segmentierten `.part`-Dateien aufruft und verifiziert, dass `explorer /select, <Pfad>` mit dem aufgelösten absoluten Pfad erzeugt wird.
- **Test für bidirektionale Tempo-Regelung:**
  - Verifizieren, dass im Menü sowohl `+` als auch `–` Buttons existieren und das Tempo in beide Richtungen verändern (0.5x bis 2.0x).

### 2. Spezifische UI-Widget-Tree Tests (ohne globales `flet = MagicMock()`)

- In `tests/ui/` Tests etablieren, die echte Flet-Objekte (`ft.Container`, `ft.Stack`, `ft.GestureDetector`) instanziieren.
- Überprüfung der Z-Index-Reihenfolge im `ft.Stack` der Kachel: Liegt das `hover_layer` oder `status_overlay` so, dass Pointer-Events korrekt durchgereicht werden?

### 3. Neuer interaktiver Smoke-Test / Health-Check Script

- Ein kurzes Skript `tests/verify_ui_contracts.py`, das gezielt die kritischen UX-Kontrakte prüft:
  1. Ist jeder Hotkey aus dem Hilfedialog (`F1`) tatsächlich im `on_keyboard` Listener gebunden?
  2. Hat jeder Button im Kontextmenü ein gültiges, nicht-blockierendes `on_click`?
  3. Sind alle Menü-Items nach Reset/Clear aktiv?

---

## Verifikationsplan

### Automatisierte Tests

- Ausführen der erweiterten `verify_player_grid.py`:

  ```powershell
  .\.venv\Scripts\python.exe tests/verify_player_grid.py
  ```

- Ausführen der neuen Kontrakt-Tests:

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/player/test_packet1_player_card_controls.py tests/player/test_keyboard_hover_controls.py
  ```

### Manuelle Gegenprüfung

- Starten der App mit `.\start_player_app.ps1` und Prüfung, ob die Tests nun exakt das echte Verhalten abbilden.
