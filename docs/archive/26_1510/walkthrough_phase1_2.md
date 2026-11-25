# Walkthrough: Vollständige Umsetzung des Resilienz-Audits (Phase 1 bis Phase 4)

## Überblick

Basierend auf den Befunden aus [`docs/active/ARCHITEKTUR_RESILIENZ_AUDIT.md`](file:///E:/Projekte/PlayerGrid/docs/active/ARCHITEKTUR_RESILIENZ_AUDIT.md) wurden alle vier Phasen erfolgreich implementiert und vollständig verifiziert:

- **Phase 1 (Sofort / Kritisch):**
  1. **Paket 1.1 (K1):** HLS-Download Stall-Watchdog, Pipe-Cleanup & Timeout
  2. **Paket 1.2 (H3):** Thread-Safe State & Race-Condition-Schutz für `active_downloads`
- **Phase 2 (Hohe Dringlichkeit):**
  3. **Paket 2.1 (H1):** Non-blocking Unlink & Auslagerung der Platten-Retries
  4. **Paket 2.2 (H2):** mpv Safe-Stop vor Dateilöschung & Part-Rename
- **Phase 3 (Mittlere Dringlichkeit):**
  5. **Paket 3.1 (M1):** Universeller Win32 Job Object Wrapper für Hilfsprozesse
  6. **Paket 3.2 (M3):** Kollisionsfreie atomare Settings-Speicherung
  7. **Paket 3.3 (M2):** 4K-Downscale Koordination ohne blindes `time.sleep`
  8. **Paket 3.4 (M4):** Strukturierte Runtime-Logs für stumme Exception-Blöcke
- **Phase 4 (Geringe Dringlichkeit / Hygiene):**
  9. **Paket 4.1 (G1–G4):** Test-Mock-Entfernung aus Produktivpfad, Non-blocking Duplikat-Bestätigung, Teardown-Timeout-Anhebung (3.0s), Entkopplung des Vorschau-Thread-Joins

---

## Änderungen im Detail

### 1. Paket 1.1: HLS-Download & Subprozess-Resilienz ([`src/runtime/hls_download.py`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py))

- **`try ... finally` Kapselung:** `subprocess.Popen` und alle damit verbundenen Threads sind nun vollständig in `try ... finally` gekapselt.
- **Ressourcen-Cleanup:** Im `finally`-Block wird garantiert:
  - `process.kill()` und kooperatives `process.wait(timeout=1.0)`
  - Schließen von `process.stderr`
  - Beenden und Join des Watchdog-Threads
- **Socket-Timeout:** `-rw_timeout 15000000` (15s) wurde zu den FFmpeg-Parametern hinzugefügt, um TCP-Hänger auf Netzwerk-Ebene abzufangen.
- **Stall-Watchdog:** Ein dedizierter Watchdog-Thread prüft die Zieldateigröße und den Zeitstempel der letzten Ausgabezeile. Verzeichnet die Zieldatei über 30 Sekunden keinen Zuwachs, wird die Aufnahme mit Statusmeldung sauber abgebrochen statt endlos zu hängen.
- **RAM-Schutz:** `accumulated_stderr` wurde auf `collections.deque(maxlen=2000)` umgestellt, um Speicherlecks bei langen Streams zu verhindern.
- **Win32 Job Object:** `assign_process_to_kill_job(process)` wird unmittelbar nach `Popen` aufgerufen.

### 2. Paket 1.2: Thread-Safe State für Downloads

- **Mixins:** [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py), [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py), [`src/player/player_settings_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_settings_mixin.py), [`src/player/player_sources_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py), [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py), [`src/ui/player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py)
- **`_download_state_lock`:** Zentrales `threading.RLock()` schützt alle Schreib- und Lesezugriffe auf `self.active_downloads` und `self.completed_downloads`.
- **Snapshot-Isolation:** In `_stop_running_downloads` und Hintergrund-Scans (`asyncio.to_thread`) wird vor der Iteration ein thread-sicherer Snapshot erzeugt (`list(...)`), wodurch `RuntimeError: list changed size during iteration` ausgeschlossen ist.
- **Doppelklick-Schutz (`stop_requested` Guard):** Mehrfachklicks auf den Aufnahme-Stopp-Button erzeugen keine redundanten Terminierungs-Threads mehr.
- **Erhalt von Beendigungs-Threads:** In `_stop_running_downloads` werden aktive Threads in `self._termination_threads` beibehalten und nicht mehr überschrieben.
- **Resiliente Datei-Statistiken:** `_latest_completed_recording_files` fängt fehlende Ordner oder konkurrierend entfernte Dateien via `try ... except OSError` sicher ab.

### 3. Paket 2.1: Non-blocking Unlink & Retries

- **Betroffene Dateien:** [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py), [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py), [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py)
- **`_unlink_path_with_retries_async` & `_rename_path_with_retries_async`:**
  - Neue nicht-blockierende Retry-Methoden implementiert, die bei Windows-Dateisperren (`[WinError 32]`) kooperativ mit `await asyncio.sleep(0.1)` bis zu einem 1.5s-Timeout warten.
  - Dadurch ist sichergestellt, dass die UI-Eventloop während des Wartens auf die Handle-Freigabe niemals blockiert wird.
- **Entkopplung in Dialog-Handlern:**
  - `_handle_download_prompt_response` und `_finish_recording_keep_action` dispatchen ihre Logik über `self.page.run_task` direkt in die asynchronen Methoden `_handle_download_prompt_response_async` bzw. `_finish_recording_keep_action_async`.
  - Bei Aufrufen aus Threads ohne Eventloop sorgt `self.page.run_task` für die sichere Übergabe an den Flet-UI-Eventloop.

### 4. Paket 2.2: mpv Safe-Stop vor Dateilöschung & Part-Rename

- **Betroffene Dateien:** [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py), [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py), [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py)
- **mpv-Freigabeprüfung (`_stop_players_for_file_async` / `_stop_players_for_file_sync`):**
  - Vor jeder Datei-Löschung oder Umbenennung (`parts[0].rename(output_file)`) wird geprüft, ob eine Kachel im Grid die Datei oder deren Teile geladen hat.
  - Trifft dies zu, wird zuvor `_cancel_growing_monitor(entry)` aufgerufen und `_safe_video_stop(entry["video"])` ausgeführt, wodurch `video.playlist = []` den Handle in `mpv-2.dll` freigibt.
- **Robuster Pfadabgleich (`_entry_matches_file`):**
  - Unterstützt 2- und 3-Slash `file:`-URIs, URL-Encoding, UNC-Pfade sowie direkte Dateipfade und prüft auch die Ressourcen in `video.playlist`.
- **Automatische Part-Erkennung & Rename-Retries:**
  - `_finish_recording_keep_action_async` erkennt `.partN`-Dateien via `_find_recording_files` auch dann, wenn `related_parts` nicht übergeben wurde.
  - Das Umbenennen nutzt `_rename_path_with_retries_async`. Schlägt es dennoch fehl, wird der Fehler transparent auf Deutsch im Status gemeldet statt stumm mit `pass` verschluckt.
- **Umfassender Part-Cleanup:**
  - Auch beim Löschen beendeter Downloads werden alle assoziierten Part-Dateien (`.part`, `.ytdl`) über `_find_recording_files` erfasst und gelöscht.

### 5. Paket 3.1: Universeller Win32 Job Object Wrapper ([`src/runtime/core.py`](file:///E:/Projekte/PlayerGrid/src/runtime/core.py))

- **`spawn_supervised_process` & `run_supervised_process`:**
  - Neuer zentraler Wrapper startet Subprozesse und bindet sie ausnahmslos an das Win32 Job Object mit `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`.
  - Fehlschläge bei der Job-Bindung werden strukturiert über `append_runtime_log("system_resilience", ...)` geloggt.
  - Alle Hilfsprozesse (Vorschau-FFmpeg in `preview_stream.py`, Roomcards-Server in `player_render_mixin.py` und `web_launcher.py`, Video-Downscaler in `video_converter.py`, Video-Trim in `video_trim.py`) wurden auf diesen überwachten Einstiegspunkt umgestellt.
  - Verwaiste Hilfsprozesse bei harten App-Abstürzen sind damit OS-seitig ausgeschlossen.

### 6. Paket 3.2: Kollisionsfreie atomare Settings-Speicherung ([`src/runtime/settings.py`](file:///E:/Projekte/PlayerGrid/src/runtime/settings.py))

- **Eindeutige temporäre Dateinamen:**
  - `_atomic_write_json` erzeugt temporäre Dateien mit PID und Nanosekunden-Zeitstempel:  
    `tmp_path = path.with_name(f"{path.name}.tmp.{os.getpid()}_{time.time_ns()}")`
  - Dies gilt einheitlich für `APP_SETTINGS_CONFIG`, `DOWNLOAD_HISTORY_CONFIG`, `PENDING_DOWNLOAD_QUEUE_CONFIG` und `ACTIVE_PLAYERS_FILE`.
  - Dateikollisionen und `PermissionError` bei gleichzeitigem Schreiben aus dem Hauptprozess und Hilfsprozessen sind vollständig unterbunden.
- **Thread-Locking:**
  - `save_app_settings` und `save_session_sources` sind synchronisiert über `_SETTINGS_LOCK`.

### 7. Paket 3.3: 4K-Downscale Koordination ([`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py) & [`src/runtime/video_converter.py`](file:///E:/Projekte/PlayerGrid/src/runtime/video_converter.py))

- **Vermeidung blinder Sleeps:**
  - Das blinde `time.sleep(3.0)` in `_trigger_4k_downscale_if_needed` wurde entfernt.
  - Vor der Konvertierung wird über `_stop_players_for_file_sync` aktiv sichergestellt, dass kein Player-Handle mehr auf der Quelldatei liegt.
- **Rollback-Schutz:**
  - `convert_4k_to_2k` erstellt vor dem Ersetzen ein Backup (`.4k_bak`). Schlägt das Umbenennen der konvertierten Datei fehl, wird die Originaldatei automatisch wiederhergestellt.
  - Fehler werden über `append_runtime_log` geloggt statt stumm verschluckt.

### 8. Paket 3.4: Strukturierte Logs für stumme Exceptions

- **Auditierter Log-Ersatz:**
  - In `_download_refresh_loop` ([`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py)), `_dispatch_finalize_recording_task` ([`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py)) und `close_window` ([`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py)) wurden stumme `except Exception: pass`-Blöcke durch strukturierte Einträge via `append_runtime_log("system_resilience", ...)` bzw. `"player_flow"` ersetzt.
  - Unerwartete Fehler in Hintergrund-Schleifen bleiben nicht mehr unbemerkt.

### 9. Paket 4.1: Hygiene, Timeouts & Callbacks (Phase 4)

- **G1: Bereinigung von Test-Mock-Code im Produktivpfad:**
  - Dynamischer Import von `unittest.mock.MagicMock` in [`player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L2270) entfernt und durch saubere `callable()`- und Signatur-Prüfungen ersetzt.
  - Verbliebene Mock-Kommentare in `player_recording_mixin.py`, `player_render_mixin.py`, `settings.py` und `hls.py` bereinigt.
- **G2: Non-blocking Callback für `_confirm_duplicate`:**
  - Blockierendes `answered.wait(timeout=30)` in [`player_dialogs_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_dialogs_mixin.py) und `player_download_mixin.py` vollständig auf ereignisgesteuerte `on_choice`-Callbacks umgestellt.
  - Beim Klick auf „Trotzdem starten“ wird der Download asynchron gestartet, die Quelle gemerkt, der Statusbalken sauber aktualisiert (`Recorder gestartet: {room_name}`) und die UI via `page.update()` aktualisiert.
- **G3: Teardown-Timeout Anhebung auf 3.0s:**
  - In [`player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L590) wurde die Deadline für das Beenden und Warten auf Terminierungs-Threads von 1.5s auf 3.0s (`deadline = _time.monotonic() + 3.0`) angehoben, damit FFmpeg-Container (Moov-Atom) und `taskkill` auch unter hoher Systemlast sauber abschließen können.
- **G4: Entkopplung des Vorschau-Thread-Joins:**
  - In [`src/roomcards/preview_stream.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/preview_stream.py) wurde `stop()` um `stop_async()` ergänzt und das synchrone Warten mit `self._thread.join(timeout=5)` entkoppelt (`wait=False` Standard bei internen UI-Events).
  - Pipe-Handles (`proc.stdout`) werden sauber geschlossen, und `_proc` wird sofort auf `None` gesetzt, um Hänger beim schnellen Scrollen durch Raumkarten zu eliminieren.

---

## Verifikationsergebnisse

Alle automatisierten Testsuiten wurden mit `.\.venv\Scripts\python.exe` ausgeführt und haben zu 100% bestanden:

1. **Targeted Unit Tests (Core, HLS, Player State, Actions, Settings, Phase 4 Resilience):**

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/unit/
   # 64 passed in 6.45s
   ```

2. **Integration & UI Testrun:**

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/unit/ tests/roomcards/ tests/ui/ tests/test_source_quality.py
   # 137 passed in 58.89s
   ```

3. **Quality & Docstring Audit:**

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/test_source_quality.py
   # 4 passed in 1.51s
   ```

4. **Flet API Check:**

   ```powershell
   .\.venv\Scripts\python.exe tests/check_flet_api.py
   # OK - alle 53 verwendeten ft.*-Namen existieren im installierten Flet.
   ```

5. **PlayerGrid Verifier (Systemtest):**

   ```powershell
   .\.venv\Scripts\python.exe tests/verify_player_grid.py
   # 57/57 Tests bestanden: ALL PASS
   ```
