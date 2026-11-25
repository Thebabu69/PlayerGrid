dl_cb_20261124_172514.log
![alt text](image-1.png)
![alt text](image-2.png)
![alt text](image-3.png)

dl_cb_20261124_172146.log
![alt text](image-4.png)
![alt text](image-5.png)
![alt text](image-6.png)

Setze folgende Stabilitäts-, Reconnect- und Test-Fixes in PlayerGrid nach Red-before-Green um und halte dich strikt an `.agents/rules/playergrid_core_rules.md`, `CLAUDE.md` und `.github/copilot-instructions.md`:

### 1. Recorder-Reconnect bei Internetabbruch (`src/runtime/dl_cb.py`)
- **Problem:** Bei getrennter Internetverbindung meldet `yt-dlp` `Could not resolve host` / `TransportError`, was fälschlich als `Transient=False` („Reconnect nicht moeglich (Room vermutlich offline)“) gewertet wird – der geplante Backoff (5s / 10s / 20s) bricht dadurch sofort nach Versuch 1 ab.
- **Fix:** Werte DNS-, Socket- und Transportfehler (`Could not resolve host`, `TransportError`, `Connection reset`, `Failed to establish a new connection`, `timed out`) als `Transient=True`, damit die Retry-Schleife längere Internetunterbrechungen überbrückt. Nur echte Status-Meldungen (`Room is currently in a private show`, `Room is offline`) bleiben `Transient=False`.

### 2. Player-Uhr bei Puffer-/Dateiende aktiv einfrieren (`media_kit` / `flet-video`)
- **Problem:** Wenn der Recorder bei Netztrennung abbricht (oder keine neuen Bytes/Segmente mehr ankommen), lässt `media_kit` den letzten Videoframe stehen und zählt `position_ms` endlos über das echte Dateiende hinaus weiter.
- **Fix:** Sobald der zugehörige Recorder-Prozess beendet ist oder die Growing-File nicht mehr wächst (`bytes_grew == False`) und `position_ms` die echte Medien-/Dateidauer erreicht hat (`position_ms >= media_duration_ms - 500`), rufe sofort `video.pause()` auf, damit die Zeitanzeige sauber am letzten Frame stehen bleibt.
- Blende je nach Zustand das passende Overlay ein („Verbindung unterbrochen – verbinde neu…“ bei laufendem Reconnect bzw. „Stream beendet“ nach Finalisierung) und setze die Wiedergabe erst fort, wenn nach Reconnect wieder neue Segmente/Daten vorliegen.

### 3. Offene Laufzeit-Fixes aus den Player-Logs vom 24.11.
- **Kein Freeze in `snapshot_player_runtime_states` & `refresh_growing_file_players`:** Frage jeden Player isoliert mit hartem Timeout (`asyncio.wait_for(..., timeout=0.2)`) ab und überspringe Player mit aktivem Seek (`snapshot_skipped_during_seek`).
- **Stall-Detektor & Timeout-Exception:** Aktualisiere `prev_pos_ms` erst nach der `delta_ms`-Auswertung (kein Fehlalarm mit `delta_ms: 0` bei steigender Position) und fange `(asyncio.TimeoutError, TimeoutError)` statt `mod.TimeoutError` auf einem gemockten `SimpleNamespace`.
- **Window-Restore-Debounce (`src/ui/player_window_mixin.py`):** Entprelle gleichzeitige `focus`- und `restore`-Events über ein Zustands-Flag (`is_minimized_paused`) und trenne `paused_by_minimize` strikt von Scroll-/Viewport-Pausen, sodass `resume_minimized_players` nach `minimized` exakt 1-mal läuft.

### 4. Logging-Qualität & Spam-Schutz
- Logge bei `stall_started`, `frozen_frame_paused` und Reconnect-Events immer `entry_id`, `source_type`, `run_id`, `prev_pos_ms`, `curr_pos_ms`, `delta_ms` und `video_reports_playing`.
- Schreibe `frozen_frame_paused` / Reconnect-Zustandswechsel nur einmalig beim Übergang ins Log (kein sekündliches Wiederholen desselben Zustands).

### 5. Test-Isolation, API-Signaturprüfung & Verifikation (Red-before-Green)
- **Log-Trennung (`tests/conftest.py`):** Leite `PLAYERGRID_LOG_DIR` in Tests auf `tmp_path` um, damit `pytest` nicht mehr in Produktiv-Logs schreibt.
- **API-Check erweitern (`tests/check_flet_api.py`):** Prüfe Keyword-Argumente von `ftv.Video(...)` gegen `inspect.signature(ftv.Video.__init__)` (oder gültige Control-Properties), damit ungültige Parameter wie `show_controls` sofort im Test auffallen.
- Schreibe zuerst `pytest`-Tests unter `tests/` für:
  1. `dl_cb.py`: `Could not resolve host` -> `Transient=True` (durchläuft Reconnect-Retries); `Room is currently in a private show` -> `Transient=False`.
  2. Frozen-Frame / Dateiende: Growing-File wächst nicht mehr & `position_ms >= media_duration_ms` -> `video.pause()` wird ausgelöst (Clock läuft nicht weiter).
  3. Timeout-Schutz (`< 250 ms`) in `snapshot_player_runtime_states`, `(asyncio.TimeoutError, TimeoutError)`-Handling & korrekte `delta_ms`-Berechnung im Stall-Detektor.
  4. Window-Event-Burst: `minimized` gefolgt von gleichzeitigem `focus` + `restore` -> `resume_minimized_players` wird exakt 1-mal aufgerufen.
- Führe die neuen Tests zuerst rot aus, implementiere dann die Fixes unter `src/` (beachte MRO: Window-Methoden nur in `src/ui/player_window_mixin.py`, nicht doppelt in `src/player/player_grid.py`) und verifiziere abschließend mit:
  - `.\.venv\Scripts\python.exe -m pytest tests\`
  - `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py`
  - `.\.venv\Scripts\python.exe .\tests\check_flet_api.py`

