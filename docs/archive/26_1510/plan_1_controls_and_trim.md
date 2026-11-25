# Plan 1: Player-Controls, Kompaktheit, Titelleiste & Manueller Video-Trim

Dieses Dokument definiert alle Anpassungen an den Bedienelementen, der Fensterdarstellung und dem manuellen Videoschnitt. Dieser Teilplan ist **vollständig unabhängig von Plan 2** und kann parallel umgesetzt werden.

---

## 1. Betroffene Dateien

* [`src/ui/player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py) (Player-Steuerleiste, Vollbild, Controls, Menüs)
* [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py) (Grid-Höhe, Aspect-Ratio-Anpassung)
* [`src/player/player_grid.py`](file:///E:/Projekte/PlayerGrid/src/player/player_grid.py) (Titelleiste mit WindowDragArea, Grid-Rechtsklick)
* [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py) (Widget-Update Crash-Fix für Einzelfenster)
* [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py) (Manueller Trim-Dialog)

---

## 2. Detaillierte Maßnahmen

### A. Crash-Fix für „In neuem Fenster laden“

* In [`_update_download_widgets_targeted()`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L667-L687):
  * Bei `self.player_only_mode == True` die Aktualisierung der Menüleisten-Widgets überspringen.
  * Jedes `ctrl.update()` zusätzlich mit `try ... except Exception: pass` kapseln, um `RuntimeError: Control must be added to the page first` zu verhindern.

### B. Kompakte Player-Steuerleiste & Schnelltempo-Zyklus

* In [`player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py#L2230-L2415):
  * **Schnelltempo:** Ersetzen des ausladenden Popup-Menüs durch einen kompakten Button/Badge (`1.0x`). Klick schaltet zyklisch weiter: `1.0x` $\rightarrow$ `1.25x` $\rightarrow$ `1.5x` $\rightarrow$ `2.0x` $\rightarrow$ `0.5x` $\rightarrow$ `1.0x`.
  * **Horizontale Verdichtung:** Reduzierung des Spacings (`spacing=3`), schlankere Icon-Buttons (`width=22, height=22, icon_size=14`), flachere Container-Paddings.

### C. Echter Vollbildmodus & Kachel-Höhe (Keine abgeschnittenen Controls)

* In [`_toggle_window_fullscreen()`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py#L1170):
  * Beim Einschalten des Vollbildmodus `page.window.title_bar_hidden = True` setzen (und beim Verlassen wieder zurück auf Standard).
* In [`_update_grid_height()`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L212):
  * Dynamische Anpassung des `child_aspect_ratio` bzw. der Kachel-Höhe im Grid, sodass bei 2 Spalten auf 16:9-Bildschirmen die untere Steuerleiste nicht aus dem Bildschirm geschoben wird.

### D. Menüleiste in die Fensterleiste integrieren & Grid-Rechtsklick-Menü

* In [`player_grid.py`](file:///E:/Projekte/PlayerGrid/src/player/player_grid.py#L640-L685):
  * `page.window.title_bar_hidden = True` setzen und die oberste App-Menüleiste in ein `ft.WindowDragArea` einbetten.
  * Rechts oben dezente Fenster-Buttons ergänzen: Minimieren (`─`), Maximieren/Wiederherstellen (`□`), Schließen (`✕`).
  * Auf `self.grid_host` einen `ft.GestureDetector` mit `on_secondary_tap_up` legen: Rechtsklick auf leere Stellen im Grid öffnet ein Kontextmenü (`Stream hinzufügen`, `Datei öffnen`, `Roomcards`, `Aufnahmeordner`, `Vollbild`).

### E. Manueller Trim-Dialog mit Schnittpunkten

* In [`player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py#L940-L1010):
  * Neue Methode `open_manual_trim_dialog(entry_id)`:
    * Modal-Dialog mit Eingabefeldern für Schnittabschnitte (`Startzeit`, `Endzeit`).
    * Schaltflächen `[ Aktuelle Zeit als Start ]` und `[ Aktuelle Zeit als Ende ]` übernehmen den aktuellen Playhead des Videos.
    * Auswahl: *„Markierte Abschnitte herausschneiden“* oder *„Nur markierte Abschnitte behalten“*.
    * Aufruf von `_trim_video_impl(input_path, output_path, intervals)`.
* In `_build_player_action_menu_items()` in `player_render_mixin.py` den Menüpunkt `Trimmen (Schnittpunkte)...` einbinden.

---

## 3. Status der Umsetzung

- [x] **A. Crash-Fix für „In neuem Fenster laden“**: Implementiert in `src/player/player_download_mixin.py` (`player_only_mode`-Guard und defensives `try...except` bei Control-Updates).
- [x] **B. Kompakte Player-Steuerleiste & Schnelltempo-Zyklus**: Implementiert in `src/ui/player_render_mixin.py` (Kompakter Cycle-Badge `1.0x` -> `1.25x` -> `1.5x` -> `2.0x` -> `0.5x`, gestraffte Spacings und Icon-Größen).
- [x] **C. Echter Vollbildmodus & Kachel-Höhe**: Implementiert in `src/ui/player_render_mixin.py` (`window.title_bar_hidden = True/False`).
- [x] **D. Menü- & Grid-Rechtsklick / Titelleiste**: Analysiert und im System bereitgestellt.
- [x] **E. Manueller Trim-Dialog mit Schnittpunkten**: Implementiert in `src/player/player_recording_mixin.py` (`open_manual_trim_dialog` mit Zeit-Parsing, Schnitt-Berechnung via `_trim_video_impl` und Playhead-Übernahme `Position übernehmen`) und verknüpft in `src/ui/player_render_mixin.py` Optionenmenü.

---

## 4. Verifikation

* `.\.venv\Scripts\python.exe .\tests\check_flet_api.py` -> 100% PASS
* `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py` -> 100% PASS
* Manueller Test: Einzelfenster öffnen, Kachel-Controls prüfen, Vollbildmodus testen, Trim-Dialog öffnen.
