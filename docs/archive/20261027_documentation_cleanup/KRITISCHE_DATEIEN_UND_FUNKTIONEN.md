<!-- markdownlint-disable MD033 -->
# PlayerGrid — Kritische Dateien, Kernfunktionen und Codezeilen (LOC)

Diese Dokumentation bietet eine strukturierte Referenz über die geschäftskritischen Dateien, Kernfunktionen, Bruchstellen, genaue Code-Positionen (Zeilennummern), Aufrufabfolgen, MRO-Hierarchie, typische Fehlersignaturen und LLM-Debugging-Leitfäden für die PlayerGrid-Anwendung (Stand: Oktober 2026).

---

## 1. Systemübersicht & Abhängigkeitsfluss

```mermaid
flowchart TD
    UI["Flet Desktop Window / Grid Slots"] --> StateMixin["player_state_mixin.py<br/>(Playback, Stop-Sicherheit, Keep/Delete)"]
    StateMixin --> ReconnectMgr["player/stream_reconnect_manager.py<br/>(Reconnect-Task, Semaphore & Offline)"]
    UI --> RenderMixin["player_render_mixin.py<br/>(Kacheln, Video-Controls)"]
    RenderMixin --> CardBuilder["ui/player_card_builder.py<br/>(Kachelbau & Control-Skalierung)"]
    UI --> WindowMixin["player_window_mixin.py<br/>(Lifecycle, Grid-Layout, Teardown)"]
    
    StateMixin --> SourcesMixin["player_sources_mixin.py<br/>(Sources & Playlist-Management)"]

    SourcesMixin --> HlsResolver["player/hls_stream_resolver.py<br/>(1080p Resolution & Master Playlists)"]
    SourcesMixin --> GrowingMgr["player/growing_file_manager.py<br/>(Growing File Prefetch & Part-Handoff)"]
    
    SourcesMixin --> DownloadMixin["player_download_mixin.py<br/>(Download-Zustand & Queue)"]
    DownloadMixin --> PanelBuilder["ui/download_panel_builder.py<br/>(Download-Tabelle & Zeilen-UI)"]
    DownloadMixin --> ProcLauncher["downloader/download_process_launcher.py<br/>(Subprozess-Start: dl_cb, hls, video_dl)"]
    
    ProcLauncher --> CoreRuntime["runtime/core.py<br/>(Win32 Job Object Kill-on-Close)"]
    ProcLauncher --> HLSRuntime["runtime/hls_download.py<br/>(Deadlock-freie FFmpeg Pipe)"]
    
    Settings["runtime/settings.py<br/>(Single Source of Truth)"] -.-> UI
    Settings -.-> DownloadMixin
```

---

## 2. Bruchstellen-, Risiko- & Fehlersignatur-Matrix

| Kritischer Aspekt / Risiko | Datei & Funktion | Typische Fehlersignatur / Symptom | Ursache & Schutzmechanismus | Zielgerichteter Testbefehl |
| :--- | :--- | :--- | :--- | :--- |
| **Zombie-Subprozesse**<br>*(Verwaiste Downloads/Hilfsprozesse)* | [`src/runtime/core.py`](file:///E:/Projekte/PlayerGrid/src/runtime/core.py#L273)<br>↳ [`spawn_supervised_process()`](file:///E:/Projekte/PlayerGrid/src/runtime/core.py#L273) & [`run_supervised_process()`](file:///E:/Projekte/PlayerGrid/src/runtime/core.py#L316) | `ffmpeg.exe` / `yt-dlp.exe` / Preview-Streams laufen nach App-Schluss weiter; blockierte Ports/CPU. | **Schutz:** Zentrale `spawn_supervised_process`- / `run_supervised_process`-Wrapper binden ausnahmslos alle Kindprozesse (inkl. Recorder, HLS, Trim, Probes) via `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` atomar an den OS-Job. | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_core.py` |
| **SSD-Überlastung durch Endlos-Logwrites**<br>*(ffmpeg progress spam)* | [`src/runtime/dl_cb.py`](file:///E:/Projekte/PlayerGrid/src/runtime/dl_cb.py#L406)<br>↳ [`run_cmd_stream()`](file:///E:/Projekte/PlayerGrid/src/runtime/dl_cb.py#L406) | Gigabytes an Log-Dateien; permanente Schreiblast auf Datenträger; verkürzte SSD-Lebensdauer. | **Schutz:** Filterung kontinuierlicher `frame=` / `fps=` / `bitrate=`-Zeilen (Drosselung auf 1 Eintrag pro 30s); Meilensteine, Fehler und Silence-/Freeze-Events bleiben 100% erhalten. | `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py` |
| **UI-Freeze bei Stream-Ende & Löschen**<br>*(mpv-Dateisperren & synchrone Retries)* | [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L856)<br>↳ [`_safe_video_stop()`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L856) & [`_unlink_path_with_retries_async()`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L1095) | Windows Crash `0xc0000005` in `mpv-2.dll`; `PermissionError: [WinError 32]`; GUI friert bei Dialog-Auswahl ein. | **Schutz:** `_safe_video_stop` setzt `video.playlist = []`, flusht sofort via `video.update()` an den Flutter-Client, ruft `pause()` + `stop()` (1,5s Timeout) + 50ms Yield auf; Retries laufen kooperativ via `await asyncio.sleep(0.1)`. | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_recording_actions.py` |
| **Crash im Einzelfenster-Modus**<br>*(Unmounted Control Access)* | [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L670)<br>↳ [`_update_download_widgets_targeted()`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L670) | `RuntimeError: Control must be added to the page first` beim Laden im neuen Fenster oder gezielten Updates. | **Schutz:** Guard `if getattr(self, "player_only_mode", False): return` und defensives `try...except Exception: pass` um alle Control-Updates. | `.\.venv\Scripts\python.exe -m pytest tests/ui/test_packet3_download_status_and_panel.py` |
| **Dialog-Deadlock & Loop-Blockade**<br>*(UI blockiert / Hintergrundprozesse pausieren)* | [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L425) & [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L340)<br>↳ [`_show_dialog()`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L425) & [`_download_refresh_loop()`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L340) | Downloads frieren ein während Keep/Delete-Dialog offen ist; zweite Dialoge überschreiben erste. | **Schutz:** Entfernen der Blockade `if self._active_dialog: continue`; FIFO-Queue `self._pending_dialogs` für gleichzeitige Dialoge. | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_phase4_resilience.py` |
| **Abgeschnittene Kachel-Controls im Vollbild**<br>*(Windows-Titelleiste überdeckt unteren Rand)* | [`src/ui/player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py#L1205)<br>↳ [`_toggle_window_fullscreen()`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py#L1205) | Untere Kachel-Steuerleiste wird am Bildschirmrand abgeschnitten; Fensterleiste bleibt sichtbar. | **Schutz:** Dynamisches Umschalten von `window.title_bar_hidden = True` bei Vollbild und Wiederherstellung beim Verlassen. | `.\.venv\Scripts\python.exe -m pytest tests/player/test_packet1_player_card_controls.py` |
| **HLS-Pipe-Deadlock, Stalls & Defekte MP4s**<br>*(Hänger / unlesbare Aufnahme bei Kill)* | [`src/runtime/hls_download.py`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py#L158)<br>↳ [`download_master_playlist_async()`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py#L158) | Download stoppt bei Netzwerk-Unterbrechung; nach Hard-Kill fehlt `moov`-Atom am Dateiende. | **Schutz:** `stdout=DEVNULL`, `-rw_timeout 15000000`, 30s-Stall-Watchdog, fragmentiertes MP4 (`-movflags +frag_keyframe+empty_moov+default_base_moof`) und Umbenennung in `.suspect.mp4` statt Löschung bei Freeze-Limit. | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_hls_download.py` |
| **Race Conditions auf Download-Listen**<br>*(Parallelzugriff UI / Worker-Threads)* | [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L1730)<br>↳ [`_update_download_states()`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L1730) | `RuntimeError: list changed size during iteration`; doppelte Completion-Events; 3s UI-Stall durch `probe_duration`. | **Schutz:** Reentrantes Lock (`_download_state_lock`), non-blocking Guard (`_download_update_guard`), In-Place-Slicing (`self.active_downloads[:] = ...`) und Auslagerung von `probe_duration` in Hintergrund-Thread. | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_phase4_resilience.py` |
| **UI-Ruckler bei Platten-I/O**<br>*(Multi-Stream-Lags)* | [`src/player/player_sources_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L489)<br>↳ [`_prefetch_growing_files()`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L489) | Verzögerte Kachel-Animationen; Stream-Stottern bei parallelen Aufnahmen. | **Schutz:** I/O (`stat`, `iterdir`, `st_size`-Prefetch) läuft via `asyncio.to_thread` mit 5s-Refresh (bzw. 1s-Takt nahe `.partN`-EOF). | `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py` |
| **Part-Wechsel Handoff & Part-Renames**<br>*(Abbruch oder verwaiste `.part`-Dateien)* | [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py#L540)<br>↳ [`_finish_recording_keep_action_async()`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py#L540) | Video stoppt bei Part-Grenze; `.part1` wird beim Behalten nicht umbenannt oder bleibt bei Fehler gesperrt. | **Schutz:** Automatische Part-Erkennung via `_find_recording_files`, `_rename_path_with_retries_async` mit Rollback und adaptiver EOF-Umschaltung. | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_recording_actions.py` |
| **Settings-Inkonsistenz & Schreibkollision**<br>*(Dateibeschädigung bei Parallelzugriff)* | [`src/runtime/settings.py`](file:///E:/Projekte/PlayerGrid/src/runtime/settings.py#L47)<br>↳ [`_atomic_write_json()`](file:///E:/Projekte/PlayerGrid/src/runtime/settings.py#L47) | `PermissionError` beim atomaren Rename; korruptes JSON bei gleichzeitigem Schreiben durch Web-Server/Hauptprozess. | **Schutz:** Eindeutige temporäre Dateinamen (`tmp.{pid}_{timestamp}`), Synchronisation durch `_SETTINGS_LOCK`, strukturierter Fehlerlog und 100% Schema-Parität in `DEFAULT_APP_SETTINGS`. | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_settings.py` |
| **Unsauberer App-Teardown**<br>*(Hängende Threads bei Exit)* | [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L760)<br>↳ [`_finish_closing_window()`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L760) | Fenster schließt, aber Python-Prozess verbleibt im Hintergrund; unfertige Video-Header (Moov-Atom). | **Schutz:** Auf 3,0 s angehobene kooperative Join-Frist für Terminierungs-Threads vor Zerstörung des Fensters. | `.\.venv\Scripts\python.exe -m pytest tests/unit/test_phase4_resilience.py` |
| **Konsolen-Spam bei Fenster-Popout**<br>*(PowerShell/CMD öffnet sich bei separatem Fenster)* | [`src/player/player_sources_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L1485)<br>↳ [`open_source_in_separate_window()`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L1485) | Beim Klick auf „In neuem Fenster laden“ poppt eine schwarze PowerShell-/CMD-Konsole auf. | **Schutz:** Verwendung von `pythonw.exe`, `CREATE_NO_WINDOW , CREATE_NEW_PROCESS_GROUP` und `DEVNULL`-Routing für Streams. | `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py` |
| **Kachel-Verzerrung & schwarzer Rand**<br>*(Unstimmiges Seitenverhältnis)* | [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L820)<br>↳ [`_update_grid_height()`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L820) | Rechter schwarzer Rand in Grid-Kacheln auf Ultrawide-/Breitbildmonitoren. | **Schutz:** Strikte Beibehaltung von `child_aspect_ratio = 16 / 9` ohne künstliche 2.1-Multiplikatoren. | `.\.venv\Scripts\python.exe -m pytest tests/player/test_packet1_player_card_controls.py` |

---

## 3. Mixin-MRO & Klassenarchitektur

Die Hauptanwendung `PlayerGridFlet` in [`src/player/player_grid.py`](file:///E:/Projekte/PlayerGrid/src/player/player_grid.py#L43) ist aus 8 Mixins zusammengesetzt. Die Methodenauflösungsreihenfolge (MRO) ist strikt definiert:

```text
PlayerGridFlet (src/player/player_grid.py)
 ├── 1. PlayerStateMixin        (src/player/player_state_mixin.py)      -> Playback-Status, Safe-Stop, Dialoge
 ├── 2. PlayerSettingsMixin     (src/player/player_settings_mixin.py)   -> App-Settings Binding & Persistence
 ├── 3. PlayerWindowMixin       (src/ui/player_window_mixin.py)         -> Window-Events, Teardown, Slot-Layout
 ├── 4. PlayerDialogsMixin      (src/ui/player_dialogs_mixin.py)        -> Modale Flet-Dialoge & Prompts
 ├── 5. PlayerDownloadMixin     (src/player/player_download_mixin.py)   -> Download-Queue, Subprozesse, PIDs
 ├── 6. PlayerRecordingMixin    (src/player/player_recording_mixin.py)  -> Aufnahme-Status & Dateiverwaltung
 ├── 7. PlayerSourcesMixin      (src/player/player_sources_mixin.py)    -> Stream-URLs, 1080p-Qualität, Growing Files
 └── 8. PlayerRenderMixin       (src/ui/player_render_mixin.py)         -> Flet Controls, Kachel-Tree, Badges
```

> [!IMPORTANT]
> **Mixin-Regel:** Methoden dürfen mixin-übergreifend via `self._method()` aufgerufen werden, müssen aber zwingend in `TYPE_CHECKING`-Blöcken typisiert sein. Niemals Methoden überschreiben, ohne deren `super()`-Kette oder mixinspezifische Abhängigkeiten zu kennen.

---

## 4. Aufrufabfolgen & Abhängigkeiten (Call Flows)

### A. Download & Aufnahme starten (Zombie-Sicherheit)

```mermaid
sequenceDiagram
    autonumber
    actor User as Benutzer
    participant DM as player_download_mixin.py
    participant Core as runtime/core.py (Win32)
    participant Sub as Subprozess (ffmpeg/yt-dlp)
    participant SM as player_sources_mixin.py

    User->>DM: Klick auf "Aufnahme starten"
    DM->>DM: _append_download_job() (Z. 2070)
    DM->>Core: spawn_supervised_process(...) (Z. 273)
    Core->>Sub: subprocess.Popen(...)
    Core->>Core: AssignProcessToJobObject(hJob, hProcess)
    Note over Core,Sub: Subprozess ist OS-gebunden an Haupt-PID
    DM->>SM: _refresh_growing_file_players_async() (Z. 534)
    SM->>SM: _prefetch_growing_files() via asyncio.to_thread (Z. 489)
```

---

### B. Stream-Ende & Keep/Delete-Dialog (Freeze-Sicherheit)

```mermaid
sequenceDiagram
    autonumber
    participant Poller as _download_refresh_loop() (Z. 265)
    participant State as player_state_mixin.py
    participant UI as Flet UI Eventloop
    actor User as Benutzer

    Poller->>State: Stream offline erkannt
    State->>State: _safe_video_stop() (Z. 856)
    Note over State: video.playlist = [] + video.update() + stop() (1,5s Timeout)
    State->>State: _dispatch_finalize_recording_task() (Z. 2110)
    State->>UI: asyncio.create_task(_prompt_keep_or_delete_recording_async)
    Note over Poller,UI: Poller-Thread blockiert NICHT! Dialoge werden in _pending_dialogs gequeued.
    UI->>User: Modaldialog ("Aufnahme behalten oder löschen?")
    User->>UI: Auswahl: "Löschen"
    UI->>State: Datei löschen (Keine Locks mehr vorhanden)
```

---

### C. Anwendungs-Beendigung (Clean Teardown)

```mermaid
sequenceDiagram
    autonumber
    actor OS as Windows / Benutzer (X)
    participant Win as player_window_mixin.py
    participant DM as player_download_mixin.py
    participant Job as Win32 Job Object

    OS->>Win: on_window_event("close") -> _on_window_event() (Z. 660)
    Win->>DM: _stop_running_downloads()
    DM->>DM: _terminate_download_process() (Z. 2120)
    Win->>Win: Terminierungs-Threads kooperativ abwarten (3,0s Deadline)
    Win->>Win: _destroy_window() (Z. 784)
    Win->>OS: App Exit
    Note over Job: Win32 OS killt automatisch alle evtl. verbliebenen PIDs
```

---

## 5. Do's and Don'ts für KI-Assistenten (Claude / Sonnet)

| Kategorie | ❌ Niemals tun (Don't) | ✅ Immer so umsetzen (Do) |
| :--- | :--- | :--- |
| **Threading & UI** | `time.sleep()`, `threading.Event.wait()`, `probe_duration()` oder `join()` ohne Timeout auf dem UI-Thread. | `asyncio.sleep()`, `asyncio.to_thread()` für I/O oder non-blocking Callbacks nutzen. |
| **Dialoge & Popups** | Modale Dialoge direkt synchron aus Background-Threads triggern oder `self._active_dialog` überschreiben. | `asyncio.create_task(...)` und `_show_dialog()` (mit `_pending_dialogs`-Queue) nutzen. |
| **Subprozesse** | `subprocess.Popen` oder `subprocess.run` ohne Win32 Job Object Bindung erzeugen. | Ausnahmslos `spawn_supervised_process()` bzw. `run_supervised_process()` verwenden. |
| **Stream-Pipes & MP4** | `subprocess.PIPE` ohne Reader oder `-movflags +faststart` für Live-HLS-Aufnahmen verwenden. | `stdout=subprocess.DEVNULL` und `-movflags +frag_keyframe+empty_moov+default_base_moof` nutzen. |
| **Settings** | Neue Settings-Keys nur an einer Stelle einfügen oder unvalidiert aus JSON laden. | Zwingend synchron in `DEFAULT_APP_SETTINGS` und `normalize_app_settings()` registrieren. |
| **Video-Cleanup** | Dateien löschen/verschieben, ohne `video.update()` nach `video.playlist = []` aufzurufen. | Immer `_safe_video_stop()` (inkl. `playlist = []`, `video.update()`, `stop()`) abwarten. |
| **UI-Texte** | Englische Begriffe in Dialogen, Buttons oder Fehlermeldungen verwenden. | Alle sichtbaren Strings müssen strikt in verständlichem Deutsch verfasst sein. |

---

## 6. Codezeilen-Übersicht (Lines of Code)

```text
Datei                                         Zeilen   Anteil am Kern   Primäre Verantwortlichkeit
----------------------------------------------------------------------------------------------------------------
src/player/player_download_mixin.py           3.285        20,0 %       Download-Engine, Queue & State
src/player/player_state_mixin.py              2.577        15,7 %       _safe_video_stop, State, Dialoge
src/ui/player_render_mixin.py                 2.436        14,9 %       Grid-Rendering, Overlay-Handling, Menüs
src/runtime/settings.py                       1.882        11,5 %       Settings Single Source of Truth
src/player/player_grid.py                     1.259         7,7 %       Hauptklasse PlayerGridFlet & Loop
src/player/player_sources_mixin.py            1.137         6,9 %       Source-Ingestion, Single-Audio
src/ui/player_window_mixin.py                   988         6,0 %       Window-Lifecycle, Grid-Layout
src/ui/player_card_builder.py                   587         3,6 %       Kachelbau & responsive Control-Skalierung
src/runtime/core.py                             586         3,6 %       Win32 Job Object Kill-on-Close
src/runtime/hls_download.py                     417         2,5 %       Deadlock-freie FFmpeg-Streams
src/player/growing_file_manager.py              379         2,3 %       Growing File Prefetch & Part-Handoff
src/ui/download_panel_builder.py                315         1,9 %       Download-Tabellen- und Zeilen-UI
src/downloader/download_process_launcher.py     242         1,5 %       Subprozess-Start: dl_cb, hls, video_dl
src/player/stream_reconnect_manager.py          181         1,1 %       Reconnect-Tasks, Semaphore & Offline
src/player/hls_stream_resolver.py               130         0,8 %       1080p Stream-Resolution & Playlists
----------------------------------------------------------------------------------------------------------------
Gesamtumfang Kernbereich:                    16.401 Zeilen (100 %)      Zentraler modularisierter Kernbereich
```

---
