# Übersicht: Gemeldete Fehler, durchgeführte Änderungen & geplante Vorhaben

**Datum:** 08. Oktober 2026  
**Status:** Aktiv  

---

## 1. Gemeldete Bugs & Fehler (User-Feedback & Logs)

### Multi-Stream UI Freeze & Performance-Engpässe

* **Symptom:** UI fror bei mehreren geöffneten Streams/Playern ein oder reagierte extrem träge.
* **Ursache:** Blockierende Video-Snapshot-Pollings, parallele `ffprobe`-Overheads bei Mausbewegungen/Sweeping und unzureichende Asynchronität in der Flet-Event-Loop.

### Roomcard-Hover-Vorschau ohne Funktion / Overload

* **Symptom:** Beim Verweilen (Hovern) auf den Roomcards passierte nichts oder `ffprobe`/`ffmpeg` wurden im Hintergrund extrem überlastet.
* **Ursache:** Fehlende bzw. unzureichende Debounce-Zeiten (Hover-Delay) beim Überfahren der Roomcards mit der Maus.

### Download-Player & Video-Stream Laden

* **Symptom:** Videos im Download-Player wurden teilweise erst spät oder gar nicht geladen, oder lokale Dateien schlugen bei der Dauer-Ermittlung fehl.
* **Symptom:** Reload-Loops bei statischen Videodateien.

### Audio- & Sync-Fehler bei Live-Streams / Downloads

* **Symptom:** Fehlender Ton im PlayerGrid.
* **Gesicherte Ursache:** Vertauschte `volume`-/`muted`-Parameter im `fv.Video`-Konstruktor in `_build_player_card`. Die Aufnahme enthielt trotzdem Audio; `dl_cb.py` war nicht die Ursache.
* **Nebenaspekt (nicht als Ursache belegt):** HLS-Master-Playlists mit separaten Audio-Tracks wurden zeitweise auf Video-Sub-Playlists reduziert.

### Web UI Preview-Route 404

* **Symptom:** `/preview/<username>` lieferte 404-Fehler in den Server-Logs.

### History-Dialog Layout-Fehler

* **Symptom:** Absturz/Layoutfehler wegen falschem Argument `cross_alignment` (statt `vertical_alignment`) bei Flet-`Row`-Elementen.

### Native Video-Overlays

* **Symptom:** Störendes Flet/Native Video Timeline-Overlay über den Player-Cards.

---

## 2. Direkte Anweisungen für Verhalten & Funktion der App (User-Vorgaben)

### Audio, Mute & Playback-Verhalten

* **Mute-Initialisierung:** Downloads & Player-Streams **müssen stummgeschaltet (muted)** starten (`default_player_muted=True`).
* **Verzögerungsfreies Playback:** Videos im Download-Player müssen ab dem **ersten Byte** geladen und abgespielt werden; Vorladezeiten sollen optimiert sein, ohne dass der Stream beim Öffnen paussiert.
* **Master-Playlist Erhalt:** HLS-Master-Playlists dürfen beim Download/Streamen nicht abgeschnitten werden, um stets die synchrone Tonspur zu gewährleisten.

### Roomcards & Vorschau-Verhalten

* **Hover-Vorschau:** Das Überfahren (Hovern) einer Roomcard muss eine Video-Thumbnail-Vorschau starten, jedoch mit einer **gezielten Verzögerung (Debounce/Delay)**, um übermäßige FFmpeg/FFprobe-Prozesse bei schnellen Mausbewegungen zu verhindern.
* **Native Control-Overlays:** Das native Flet Timeline-/Steuerungs-Overlay (`show_controls=False`) muss auf den Player-Cards deaktiviert bleiben.

### Layout & Bedienelemente

* **Steuerleiste & Layout:** Steuerleisten sollen im kompakten Layout sauber integriert sein (nicht störend überlagert).
* **History- & Aufnahmedialoge:** Dialoge sollen direkte Anklickbarkeit ohne störende Checkboxen bieten, mit detaillierten Karten-Informationen (Dateigröße, Status, Datum, Domain).
* **Menüaufteilung:** Datei- und Aufnahme-Menüeinträge sowie Ansichten müssen klar getrennt sein.
* **Tastatur-Shortcuts:** `M` (Mute), `Space`, `1-8` (Slot-Auswahl), `F`/`F11`, `R`, `D`, `O`, `L`, `W`, `,` in `_on_keyboard_event` (`player_grid.py`). Hover-Pause nicht geprüft.

### Web UI & Filter

* **Tags & Filter (gewünscht, im Code nicht belegt):** Quick-Filter Tag-Pills mit Statistiken und Mindestauflösungs-Filter (z.B. 1080p). In `src/roomcards/web/` nicht auffindbar.
* **Verbindungs-Management (gewünscht, im Code nicht belegt):** Automatische Wiederverbindung bei Netzwerkausfall inklusive Status-Badge. In `app.js` nicht auffindbar.

---

## 3. Durchgeführte Änderungen & Fixes

### Player & Performance-Optimierungen

* **Stabilität & Event Loop:** Periodisches Snapshot-Polling entfernt, `remove_source` sofortig ausgeführt und Event-Loop-Reaktionszeiten optimiert, um UI-Freezes zu beseitigen.
* **Hover-Debounce & FFmpeg Spam-Schutz:** Delay/Debounce beim Hovern über Roomcards eingebaut, damit keine `ffprobe`-Stürme mehr bei schnellen Mausbewegungen ausgelöst werden.
* **Download-Player & Streaming:**
  * Videos im Download-Player werden nun ab dem ersten Byte abgespielt.
  * Retry-Logik für Videodauer bei lokalen/wachsenden Aufnahmedateien hinzugefügt.
  * Reload-Loops auf statischen Dateien unterbunden.
* **Audio-Fixes:** `volume`/`muted` im Video-Konstruktor korrigiert (eigentliche Ursache des fehlenden Tons). HLS-Master-Playlists bleiben erhalten (`_resolve_hls_master_playlist`), Chaturbate-Master-Playlist über die Edge-API (`room_playback.py`). Streams starten standardmäßig stumm (`default_player_muted=True`).
* **Recorder (08.10.):** `dl_cb.py` wieder auf der bewährten Basis `5d877f4` (getrennter Video-/Audio-Download, Loudness-Normalisierung, Retry, `yt-dlp`-Fallback) plus Kompatibilitätsfunktionen für Freeze-/Silence-Logging.
* **Hover-Thumbnail auf der Playerkarte:** nicht mehr vorhanden (Nutzerentscheidung 2026-10-08: nicht benötigt). Der Hover der Playerkarte blendet nur noch die Overlays ein. Die Hover-Vorschau gibt es nur in den Roomcards.
* **UI-Feinheiten:**
  * `show_controls=False` bei `fv.Video` (`player_render_mixin.py:952`).
  * Schlankerer Progress-Slider.
  * NVENC 4K→2K-Konverter vorhanden (`video_converter.py`, `player_recording_mixin.py`); Funktion nicht getestet.

### Web UI & Dialoge

* **Web UI:** `/preview/<room_id>` vorhanden, `clean_tag()` bereinigt HTML-Tags. Tag-Pills, Reconnect und Netzwerk-Badge sind im Code **nicht belegt**.
* **Redesign History-Dialoge:** Neugestaltung mit Rich Cards (Dateigröße, Datum, Status, Domain) und direkter Klickbarkeit anstelle von Checkboxen. Layoutbreite und Pfadformatierung angepasst.

### Dokumentation & Test-Infrastruktur

* **Infrastruktur & Agent Rules:**
  * Erstellung des Copilot Runbooks & Verification Matrix.
  * Überarbeitung der Antigravity Agent Guidelines (`AGENTS.md`) und Core Rules.
  * Aufsetzen von verlässlichen headless Test-Skripten und Test-Verifizierern unter Umgehung von Windows Store Python-Aliasen (`.\.venv\Scripts\python.exe`).

---

## 4. Geplante Vorhaben & Nächste Schritte

Maßgeblich bleibt `TODO.md`; hier nur die Kurzfassung:

* DIST2/DIST2B (Clean-Windows-Validierung, immer zuletzt).
* Download-Logs nach dem EXE-Gate reduzieren.
* `dvr_handoff.py` einhängen (Reserve).
* Echter Live-Test im PlayerGrid.
* Klären, ob Tag-Pills, Reconnect-Badge und Mindestauflösungs-Filter der Web-UI gewünscht sind und umgesetzt werden.
* Regelmäßig die 4-Phasen-Suite laufen lassen (`tests\run_headless_checks.ps1`). Eine Coverage-Messung existiert nicht.
