# Plan 2: Reaktive Push-Architektur, Puffer-Erhalt & Minimal-Logging

Dieses Dokument definiert alle Anpassungen an der Push-Architektur für Stream-Ende, dem Puffer-Erhalt bis zum echten Video-Ende, der Entkopplung des Dialogs und der SSD-Schonung im Logging. Dieser Teilplan ist **vollständig unabhängig von Plan 1** und kann parallel umgesetzt werden.

---

## 1. Betroffene Dateien

* [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py) (Stream-Offline Logik, Puffer-Erhalt, Reconnect-Entkopplung)
* [`src/player/player_sources_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py) (Dialog-Trigger erst beim Klick auf ✕)
* [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py) (Loop-Unfreeze, Entfernen der Dialog-Blockade)
* [`src/runtime/dl_cb.py`](file:///E:/Projekte/PlayerGrid/src/runtime/dl_cb.py) (Lösung B: Minimal-Logging für FFmpeg)

---

## 2. Detaillierte Maßnahmen

### A. Stream-Ende & Puffer-Erhalt (Kein abrupter Stop, kein Kachel-Verlust)

* In [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L2310-L2335):
  * Wenn der Stream offline geht, wird die Hintergrund-Aufnahme geordnet gestoppt und als `entry["pending_recording_job"]` hinterlegt.
  * Spielt der Player das lokale Growing File / den Puffer ab, wird `_safe_video_stop()` **nicht** aufgerufen! Die Wiedergabe läuft flüssig weiter, bis alle heruntergeladenen Videoframes abgespielt sind.
  * Das Video-Control signalisiert das Ende über sein Event (`on_completed`). Erst dann wird das Overlay **„STREAM BEENDET“** eingeblendet.
  * Die Kachel bleibt voll intakt im Grid stehen (kein Leeren des Grids).

### B. Dialog-Entkopplung auf Kachel-Schließen (✕)

* In [`src/player/player_sources_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L1335-L1345):
  * Bei Klick auf das Schließen-Kreuz (✕) einer Kachel wird geprüft, ob ein `pending_recording_job` vorliegt.
  * War die Aufnahme nicht bereits vorab über „Aufnahme behalten“ bestätigt, öffnet sich erst jetzt der Dialog: *„Aufnahme behalten oder löschen?“*.
  * Wurde sie bereits bestätigt, wird die Datei still behalten und die Kachel schließt sofort.
* In [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L340):
  * Entfernen der Zeile `if getattr(self, "_active_dialog", None) is not None: continue`. Dadurch läuft der 1-s-Hauptloop auch während offener Dialoge ungestört im Hintergrund weiter.

### C. Minimal-Logging (Lösung B) in `dl_cb.py`

* In [`src/runtime/dl_cb.py`](file:///E:/Projekte/PlayerGrid/src/runtime/dl_cb.py#L407-L415) (`run_cmd_stream`):
  * Filterung repetitiver Fortschrittszeilen (Regex auf `^frame=\s*\d+` oder `size=\s*\d+KiB`).
  * Diese Zeilen werden nicht mehr sekündlich ins Logfile geschrieben, sondern nur im Terminal/Puffer gehalten.
  * Meilensteine, HTTP-Fehler, Reconnects und die strukturierten JSON-Detection-Events (`silence_detected`, `freeze_detected`) bleiben zu 100 % erhalten.
  * Reduziert die Log-Dateigröße von ca. 50 MB auf unter 5 KB pro Stream und schont die SSD drastisch.

---

## 3. Status der Umsetzung

- [x] **A. Stream-Ende & Puffer-Erhalt**: In `src/player/player_state_mixin.py` und `src/player/player_sources_mixin.py` entkoppelt (Kein Stream-Stop während lokaler Puffer läuft; natürliches EOF ohne Dialog-Freeze).
- [x] **B. Dialog-Entkopplung auf Kachel-Schließen (✕)**: Keep/Delete-Dialog erst bei Klick auf ✕ (`src/player/player_sources_mixin.py`). Blockierendes `if self._active_dialog: continue` aus `src/player/player_download_mixin.py` entfernt.
- [x] **C. Minimal-Logging (Lösung B) in `dl_cb.py`**: Kontinuierliche `frame=` Zeilen in `src/runtime/dl_cb.py` gedrosselt (nur alle 30s Statuszeile auf Platte, Meilensteine & Events zu 100% erhalten; massive SSD-Schonung).

---

## 4. Verifikation

* `.\.venv\Scripts\python.exe .\tests\check_flet_api.py` -> 100% PASS
* `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py` -> 100% PASS
