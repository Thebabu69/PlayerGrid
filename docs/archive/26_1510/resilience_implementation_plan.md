# Implementierungsplan: Behebung der Audit-Befunde (PlayerGrid)

Basierend auf der Analyse in [`docs/active/ARCHITEKTUR_RESILIENZ_AUDIT.md`](file:///E:/Projekte/PlayerGrid/docs/active/ARCHITEKTUR_RESILIENZ_AUDIT.md).

---

## Übersicht & Modell-Zuordnungsstrategie

Um Token-Effizienz, Systemstabilität und Implementierungsqualität zu optimieren, werden die Pakete nach Dringlichkeit (Schweregrad) und erforderlicher Denk- und Modell-Tier-Komplexität aufgeteilt:

- **Tier 1: Claude Sonnet 5.5 / Gemini Pro (`pro` / High-Reasoning)**  
  Für komplexe Multi-Threading-Locks, Race-Condition-Beseitigung, Subprozess-Pipe-Lifecycle, AsyncIO/Thread-Handoffs und Win32-OS-APIs.
- **Tier 2: Gemini Flash / Flash Lite (`flash` / Fast & Targeted)**  
  Für isolierte Hilfsfunktionen, Schema-Pfadbereinigungen, String- und Logging-Erweiterungen sowie das Entfernen von ungenutzten Test-Importen.

```mermaid
flowchart TD
    subgraph P1["Phase 1: Sofort / Kritisch (P1)"]
        K1["K1: HLS Stall-Watchdog & Pipe-Cleanup<br/>(Sonnet / Pro)"]
        H3["H3: State-Synchronität active_downloads Lock<br/>(Sonnet / Pro)"]
    end

    subgraph P2["Phase 2: Hohe Dringlichkeit (P2)"]
        H1["H1: Async Unlink & Non-blocking Retries<br/>(Sonnet / Pro)"]
        H2["H2: Safe-Stop Check vor File-Unlink/Rename<br/>(Sonnet / Pro)"]
    end

    subgraph P3["Phase 3: Mittlere Dringlichkeit (P3)"]
        M1["M1: Win32 Job Object für Hilfsprozesse<br/>(Flash)"]
        M3["M3: Kollisionsfreie Settings-Tempdateien<br/>(Flash)"]
        M2["M2: 4K-Downscale Koordination ohne time.sleep<br/>(Sonnet / Pro)"]
        M4["M4: Strukturierte Runtime-Logs in except-Blöcken<br/>(Flash)"]
    end

    subgraph P4["Phase 4: Geringe Dringlichkeit / Hygiene (P4)"]
        G1["G1: Test-Mock-Entfernung aus Produktivpfad<br/>(Flash)"]
        G2["G2: Duplikat-Bestätigung Callback-Refactoring<br/>(Flash)"]
        G3["G3: Teardown-Timeout Anhebung (3.0s)<br/>(Flash)"]
        G4["G4: Preview-Stream Stop non-blocking<br/>(Flash)"]
    end

    P1 --> P2 --> P3 --> P4
```

---

## Detaillierte Arbeitspakete

### Phase 1: Sofort / Kritisch (P1) — Crash- & Freeze-Prävention

#### [MODIFY] Paket 1.1: HLS-Download Stall-Watchdog, Pipe-Cleanup & Timeout (Befund K1)

- **Empfohlenes Modell:** `Claude Sonnet 5.5` oder `Gemini Pro`
- **Betroffene Dateien:**
  - [`src/runtime/hls_download.py`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py)
  - [`tests/unit/test_hls_download.py`](file:///E:/Projekte/PlayerGrid/tests/unit/test_hls_download.py)
- **Änderungen:**
  1. Den `subprocess.Popen`-Aufruf in `download_master_playlist_async` mit `try ... finally` umschließen.
  2. Im `finally`: `process.kill()`, `process.wait(timeout=1.0)` und `process.stderr.close()` absichern.
  3. FFmpeg-Kommandozeile um `-rw_timeout 15000000` (15s Socket-Timeout) ergänzen.
  4. Stall-Watchdog integrieren: Wenn die Dateigröße der Zieldatei über 30 Sekunden unverändert bleibt und keine Segmente eintreffen, kontrolliert abbrechen statt ewig zu hängen.
  5. `accumulated_stderr` durch `collections.deque(maxlen=2000)` ersetzen, um RAM-Leaks bei tagelangen Streams zu verhindern.
- **Verifikation:**

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/unit/test_hls_download.py
  ```

#### [MODIFY] Paket 1.2: Thread-Safe State & Race-Condition-Schutz für `active_downloads` (Befund H3)

- **Empfohlenes Modell:** `Claude Sonnet 5.5` oder `Gemini Pro`
- **Betroffene Dateien:**
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py)
  - [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py)
  - [`tests/unit/test_player_download.py`](file:///E:/Projekte/PlayerGrid/tests/unit/test_player_download.py) (falls vorhanden) bzw. `tests/unit/test_player_state.py`
- **Änderungen:**
  1. `threading.RLock()` (`self._download_state_lock`) in `PlayerDownloadMixin.__init__` initialisieren.
  2. Mutationen (`append`, `remove`, Zustandsänderungen) durch das Lock schützen.
  3. In `_stop_running_downloads` vor der Iteration einen Snapshot erzeugen (`with self._download_state_lock: running_jobs = list(...)`).
  4. In `stop_download(download_id)` atomaren `stop_requested`-Guard setzen:

     ```python
     if job.get("stop_requested"):
         return
     job["stop_requested"] = True
     ```

  5. In `player_window_mixin.py`: `self._termination_threads` nicht hart mit `[]` überschreiben, sondern bestehende Threads behalten (`self._termination_threads.extend(...)`).
- **Verifikation:**

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/unit/test_player_state.py
  ```

---

### Phase 2: Hohe Dringlichkeit (P2) — UI-Responsivität & Windows-Dateihandles

#### [MODIFY] Paket 2.1: Non-blocking Unlink & Auslagerung der Platten-Retries (Befund H1)

- **Empfohlenes Modell:** `Claude Sonnet 5.5` oder `Gemini Pro`
- **Betroffene Dateien:**
  - [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py)
  - [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py)
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py)
- **Änderungen:**
  1. In `_handle_download_prompt_response` und `_finish_recording_keep_action` die synchronen File-Unlink/Rename-Aufrufe über `asyncio.to_thread` oder eine asynchrone Hilfsmethode mit `await asyncio.sleep(0.1)` ausführen.
  2. UI-Thread darf unter keinen Umständen in der `time.sleep(0.1)`-Schleife von `_unlink_path_with_retries` festhängen.
- **Verifikation:**

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/unit/test_recording_actions.py tests/unit/test_player_state.py
  ```

#### [MODIFY] Paket 2.2: mpv Safe-Stop vor Dateilöschung & Part-Rename (Befund H2)

- **Empfohlenes Modell:** `Claude Sonnet 5.5` oder `Gemini Pro`
- **Betroffene Dateien:**
  - [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py)
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py)
- **Änderungen:**
  1. Vor dem Löschen oder Umbenennen (`parts[0].rename(output_file)`) prüfen, ob eine Kachel in `self.entries` diese Datei als `entry["src"]` referenziert.
  2. Falls ja: Zuvor `await self._safe_video_stop(entry["video"])` ausführen, um den Dateihandle von `mpv-2.dll` unter Windows freizugeben.
  3. `rename`-Fehler nicht mehr mit `except OSError: pass` verschlucken, sondern Statusmeldung setzen (`"Konnte Teilaufnahme nicht umbenennen: Datei gesperrt"`).
- **Verifikation:**

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/unit/test_recording_actions.py
  ```

---

### Phase 3: Mittlere Dringlichkeit (P3) — OS-Prozesse, Settings & Error-Logging

#### [MODIFY] Paket 3.1: Universeller Win32 Job Object Wrapper für alle Subprozesse (Befund M1)

- **Empfohlenes Modell:** `Gemini Flash` / `Flash Lite`
- **Betroffene Dateien:**
  - [`src/runtime/core.py`](file:///E:/Projekte/PlayerGrid/src/runtime/core.py)
  - [`src/roomcards/preview_stream.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/preview_stream.py)
  - [`src/ui/player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py)
  - [`src/runtime/video_converter.py`](file:///E:/Projekte/PlayerGrid/src/runtime/video_converter.py)
  - [`src/runtime/video_trim.py`](file:///E:/Projekte/PlayerGrid/src/runtime/video_trim.py)
- **Änderungen:**
  1. Funktion `spawn_supervised_process(command, **kwargs) -> subprocess.Popen` in `core.py` bereitstellen.
  2. Bindung via `assign_process_to_kill_job(proc)` standardmäßig direkt nach Start aufrufen und Fehlschläge loggen.
  3. Preview-Streams, Konvertierungs-Skripte und Roomcards-Server auf diesen zentralen Starter umstellen.
- **Verifikation:**

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/unit/test_core.py
  ```

#### [MODIFY] Paket 3.2: Kollisionsfreie atomare Settings-Speicherung (Befund M3)

- **Empfohlenes Modell:** `Gemini Flash`
- **Betroffene Dateien:**
  - [`src/runtime/settings.py`](file:///E:/Projekte/PlayerGrid/src/runtime/settings.py)
- **Änderungen:**
  1. `save_app_settings`, `DOWNLOAD_HISTORY_CONFIG` und `PENDING_DOWNLOAD_QUEUE_CONFIG` von festem `.json.tmp` umstellen auf eindeutige PID-/Timestamp-Namen:

     ```python
     tmp_path = config_path.with_name(f"{config_path.name}.tmp.{os.getpid()}_{time.time_ns()}")
     ```

  2. Thread-Lock um File-Write & Replace legen.
- **Verifikation:**

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/unit/test_settings.py
  ```

#### [MODIFY] Paket 3.3: 4K-Downscale Koordination ohne blindes `time.sleep` (Befund M2)

- **Empfohlenes Modell:** `Claude Sonnet 5.5` oder `Gemini Pro`
- **Betroffene Dateien:**
  - [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py)
- **Änderungen:**
  1. `time.sleep(3.0)` entfernen.
  2. Prüfung vor Konvertierung: Sicherstellen, dass kein Player mehr auf die Zieldatei zugreift.
  3. Exceptions protokollieren statt stummem `pass`.
- **Verifikation:**

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/unit/test_recording_actions.py
  ```

#### [MODIFY] Paket 3.4: Strukturierte Runtime-Logs für stumme Exception-Blöcke (Befund M4)

- **Empfohlenes Modell:** `Gemini Flash`
- **Betroffene Dateien:**
  - [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py)
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py)
  - [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py)
- **Änderungen:**
  1. In `_dispatch_finalize_recording_task`, `_download_refresh_loop` und `close_window` die `except Exception: pass`-Blöcke durch `append_runtime_log("system_resilience", ...)` absichern.
- **Verifikation:**

  ```powershell
  .\.venv\Scripts\python.exe tests/verify_player_grid.py
  ```

---

### Phase 4: Geringe Dringlichkeit (P4) — Code-Hygiene & Feinschliff

#### [MODIFY] Paket 4.1: Hygiene, Timeouts & Callbacks (Befunde G1–G4)

- **Empfohlenes Modell:** `Gemini Flash` / `Flash Lite`
- **Betroffene Dateien:**
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py) (Entfernen von `unittest.mock.MagicMock` im Live-Pfad)
  - [`src/ui/player_dialogs_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_dialogs_mixin.py) (`_confirm_duplicate` refaktorieren)
  - [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py) (Teardown-Deadline auf 3.0 s anheben)
  - [`src/roomcards/preview_stream.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/preview_stream.py) (`stop()` Thread-Join entkoppeln)
- **Verifikation:**

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/
  ```

---

## Verifikations- und Testmatrix

| Phase | Zielkomponente | Verifikationsbefehl | Kriterium |
| :--- | :--- | :--- | :--- |
| **Phase 1** | `hls_download`, Download-Lock | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_hls_download.py tests/unit/test_player_state.py` | 100% Pass, keine hängenden FFmpeg-PIDs |
| **Phase 2** | Non-blocking Unlink & mpv Stop | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_recording_actions.py` | Keine WinError 32 Exceptions |
| **Phase 3** | Job Object & Settings | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_core.py tests/unit/test_settings.py` | Eindeutige Temp-Files, saubere PIDs |
| **Phase 4** | Gesamtsystem / Smoke-Check | `.\.venv\Scripts\python.exe tests/verify_player_grid.py` | 0 Syntax-/Importfehler, UI non-blocking |

---

## Benutzer-Entscheidung / Review

> [!IMPORTANT]
> Bitte bestätigen, ob wir mit **Phase 1 (Pakete 1.1 und 1.2)** beginnen sollen.
> Bei Bestätigung wird für Phase 1 das stärkere Modell (`Claude Sonnet 5.5`) empfohlen, während für Phase 3 und 4 schnelle Iterationen mit `Flash` ausreichen.
