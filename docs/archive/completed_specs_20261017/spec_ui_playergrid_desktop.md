# Spezifikation & UI-Design Master: PlayerGrid Desktop App

**Dokument-Typ**: Modul-Spezifikation Desktop-Player  
**Verwandtes Dokument**: `docs/active/spec_ui_roomcards_webui.md` (Web-UI)  
**Status**: Umgesetzt & Verifiziert (100% Pass)  
**Datum**: 2026-10-17  

---

## 1. Übersicht & Zielsetzung

Die PlayerGrid Windows Desktop-App wird in puncto Platznutzung, Menüführung und Schnittbearbeitung grundlegend modernisiert.
Kernziele:
1. **Kein toter Raum mehr**: Vollständige Beseitigung der grauen Leere unter den Player-Kacheln.
2. **Kompaktes Spalten-Menü (Option C)**: `[ ⊞ 2 Spalten ▾ ]` als platzsparendes Dropdown im Header.
3. **Ultra-kompaktes Download-Panel**: Reduktion von ~220px auf **~70px Gesamthöhe**, Entfernung des redundanten Reiters „Alle“.
4. **Trimmer mit sichtbarem PiP-Videoplayer**: Video beim Trimmen im modalen Dialog sichtbar mit Frame-Scrubber und 1-Klick-Playhead-Marker.
5. **Player-Kachel mit Audio-Fokus**: Sanfter Farbverlauf statt harter schwarzer Blöcke, leuchtender Smaragd-Rahmen für die aktive Audio-Quelle.

---

## 2. Geometrie & Layout-Anpassungen (Desktop Player)

### 2.1 Beseitigung der grauen Leere unter den Kacheln
* **Datei**: `src/ui/player_window_mixin.py` (`_update_grid_height`, `_apply_grid_layout_settings`)
* **Problem**: Feste Höhenberechnung mit striktem `child_aspect_ratio = 16/9` führte bei wenigen Kacheln (z. B. 2 Streams auf 1440p) zu einem bis zu 300px hohen grauen Leerbereich über dem Download-Panel.
* **Lösung**:
  - Dynamische Höhenausfüllung (`expand=True` bzw. flexible Zeilenhöhe).
  - Kacheln füllen den verfügbaren Viewport zwischen oberer Header-Leiste und unterem Download-Panel bündig aus.

### 2.2 Header & Spalten-Auswahl (Option C)
* **Datei**: `src/player/player_grid.py`
* **Komponente**: Kompaktes Dropdown-Menü im Header:
  ```text
  [ ⊞ 2 Spalten ▾ ]
    ├─ 1 Spalte (Einzelstream / Kino)
    ├─ 2 Spalten (Standard)
    ├─ 3 Spalten (Multi-Stream)
    └─ 4 Spalten (Grid-Übersicht)
  ```
* **Vorteil**: Spart ca. 120px Breite im Header gegenüber nebeneinanderliegenden Buttons `[1][2][3][4]`.

---

## 3. Ultra-kompaktes Download-Panel (~70px)

### 3.1 Struktur & Wegfall des Reiters „Alle“
* **Datei**: `src/ui/download_panel_builder.py` & `src/player/player_download_mixin.py`
* **Reiter-Optimierung**:
  - Reiter „Alle“ wird gestrichen (da redundant und unübersichtlich bei vielen Downloads).
  - Es verbleiben exakt zwei schlanke Tabs:
    - **`Aktiv (N)`**: Laufende Downloads & Aufnahmen mit Fortschritt, Speed und ETA.
    - **`Fertig (N)`**: Abgeschlossene Downloads mit Größenangabe, Schneiden `[✂ Trimm]` und `[Ordner]`.

### 3.2 Höhenbudget (Radikal flach)
* **Header-Zeile**: `height=20` (Tabs, Gesamt-Speed, Verzeichnis-Button).
* **Tabellenzeile**: `height=24` pro Download-Eintrag.
* **Typografie**: Kompakte `10px`-Schrift für Pfade, Status und Fortschritts-Prozente.
* **Gesamthöhe**: Standardmäßig auf **70px** fixiert (aufklappbar auf Wunsch).

---

## 4. Modal-Trimmer mit sichtbarem Video (PiP)

### 4.1 Visuelle Vorschau im Trimmer-Dialog
* **Datei**: `src/player/player_recording_mixin.py` (`open_manual_trim_dialog`)
* **Komponenten**:
  - **Linke Spalte (Breite 45%)**: Eingebetteter PiP `ft.Video`-Player:
    - Zeigt das zu schneidende Video direkt im Dialog.
    - Mini-Controls: `[ -5s ]` `[ ⏯ ]` `[ +5s ]`.
  - **Rechte Spalte (Breite 55%)**: Schnittmarken & Aktionen:
    - Start-Zeit mit Button `[⏱ Pos]` (übernimmt aktuelle Playhead-Position des Videos mit 1 Klick).
    - Ende-Zeit mit Button `[⏱ Pos]`.
    - Modus: `[x] Ausgewählten Bereich behalten (Trim)` / `[ ] Bereich herausschneiden (Cut)`.
    - Visueller Timeline-Fortschrittsbalken mit Start- und End-Markierungen.

---

## 5. Player-Kachel Modernisierung

* **Datei**: `src/ui/player_card_builder.py` & `src/ui/player_render_mixin.py`
* **Audio-Fokus**:
  - Aktive Audio-Quelle erhält einen dezenten Smaragd/Grün-Glow Rahmen (`#10B981`, 2px).
  - Stummgeschaltete Kacheln besitzen einen neutralen Dark-Slate Rand (`#334155`).
* **Gradient-Vignette**:
  - Header und Footer-Leisten der Kachel nutzen weiche Verläufe (Fade-to-Transparent) statt harter schwarzer Boxen.
* **Control-Balken unten**:
  - Schlanker 24px-Balken mit Glow-Fortschrittsbalken (Rot bei Aufnahme, Cyan bei Stream).

---

## 6. Verifikationsplan (Desktop Player)

1. `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py`
2. `.\.venv\Scripts\python.exe -m pytest tests/player/`
3. Manueller Test: Starten via `powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1` und Prüfung des responsiven Kachel-Grids ohne graue Freifläche.
