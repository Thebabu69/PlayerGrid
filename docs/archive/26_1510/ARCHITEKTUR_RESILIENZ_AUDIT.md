# PlayerGrid — Proaktives Architektur- & Resilienz-Audit

Stand: Oktober 2026  
Status: Bestandsaufnahme & Schwachstellenanalyse  
Referenzdokument: `docs/active/KRITISCHE_DATEIEN_UND_FUNKTIONEN.md`

---

## Management-Zusammenfassung

Das durchgeführte statische Code-Audit der Kernkomponenten von PlayerGrid (`src/player/`, `src/runtime/`, `src/ui/`, `src/roomcards/`) analysierte das Zusammenspiel entlang der 6 Prüfkategorien (Threading/Eventloop, Subprozess- & OS-Sicherheit, File-Locking & Handles, State-Synchronität, Fehlerbehandlung sowie Settings-Konsistenz).

### Wichtigste positive Architekturmuster

- **Subprozess-Pipes:** Downloads aus der UI werden durchgehend mit `stdin/stdout/stderr=subprocess.DEVNULL` erzeugt (`player_download_mixin.py` Z. 2117–2119, 2185–2187, 2252–2254), sodass OS-Pipe-Puffer (64 KB) nicht unbemerkt volllaufen.
- **Doppelte Zombie-Absicherung:** Downloads werden sowohl über das Win32 Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) als auch über den Watchdog-Mechanismus (`--parent-pid` in `dl_cb.py`) geschützt.
- **Settings-Normalisierung:** `src/runtime/settings.py` erzwingt eine Normalisierung über `DEFAULT_APP_SETTINGS` mit strikten `.get()`-Fallbacks gegen `KeyError`.
- **Prefetch-Entkopplung:** Platten-I/O (`stat`, `iterdir`) für wachsende Aufnahmedateien läuft entkoppelt über `asyncio.to_thread`.

---

## Befunde nach Schweregrad geordnet

### 1. Kritisch (Critical)

#### K1: Endlos-Blockade & fehlender Ressourcen-Cleanup bei stillem Netzwerkabbruch

- **Datei & Funktion:** [`src/runtime/hls_download.py`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py#L158-L201), `download_master_playlist_async` (Z. 158–201)
- **Versagens-Szenario:**
  Bricht die Netzwerkverbindung während eines Live-Streams ohne TCP-RST ab (stiller Verbindungsabriss), blockiert der Aufruf `process.stderr.readline()` (Z. 172) synchron und unbegrenzt im Worker-Thread.
  - Die Datei wächst nicht mehr weiter, der Download wird aber dauerhaft als „aktiv“ gewertet.
  - Es existiert kein `try/finally`-Block um die Ausführung: Wird der Thread beendet oder wirft `target.stat()` eine Exception (Z. 183), wird weder `process.kill()` aufgerufen noch die Pipe `stderr.close()` geschlossen.
  - Windows-Dateihandles verbleiben auf dem Target-File und sperren Folgeoperationen (`PermissionError: [WinError 32]`).
  - Der String-Puffer `accumulated_stderr` (Z. 167) wächst bei langen Streams unbegrenzt im RAM (Memory Leak).
- **Minimal-invasive Empfehlung:**
  1. Den Lese-Loop in einen sauberen `try/finally`-Block einbetten, der `process.kill()`, `process.wait(timeout=1.0)` und `process.stderr.close()` sicherstellt.
  2. FFmpeg-Aufruf um Socket-Timeouts ergänzen (`-rw_timeout 15000000`).
  3. Timeout-/Stall-Watchdog einführen (z. B. Abbruch, wenn Zieldatei über 30 Sekunden keinen Zuwachs verzeichnet).
  4. `accumulated_stderr` auf `collections.deque(maxlen=2000)` begrenzen.

---

### 2. Hoch (High)

#### H1: Synchrone Retry-Schleife mit `time.sleep` blockiert Flet-UI-Eventloop

- **Datei & Funktion:**
  - [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L890-L911), `_unlink_path_with_retries` (Z. 890–911)
  - [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py#L328-L369), `_finish_recording_keep_action` (Z. 328–369)
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L527-L553), `_handle_download_prompt_response` (Z. 527–553)
- **Versagens-Szenario:**
  Wenn ein Benutzer im modalen Dialog auf „Löschen“ klickt, läuft `_handle_download_prompt_response` bzw. `_finish_recording_keep_action` direkt auf dem Haupt-Thread der Flet-UI. Wird die Datei noch kurzzeitig gehalten, schlägt `path.unlink()` fehl und die Schleife führt `time.sleep(0.1)` (Z. 907) bis zum Timeout (1.5 s) synchron aus.
  - Bei Aufnahmen mit mehreren Parts (`.part1`, `.part2` etc.) addieren sich diese Blockaden sequentiell auf mehrere Sekunden.
  - Die gesamte GUI friert optisch ein; andere Kacheln stottern oder rendern keine UI-Updates mehr.
- **Minimal-invasive Empfehlung:**
  Das Löschen und Umbenennen über `await asyncio.to_thread(self._finish_recording_keep_action, ...)` ausführen oder eine asynchrone Variante `_unlink_path_with_retries_async` mit `await asyncio.sleep(0.1)` nutzen.

#### H2: Datei-Löschung/Rename ohne vorherigen Stopp des mpv-Players (Dateisperre)

- **Datei & Funktion:**
  - [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py#L328-L369), `_finish_recording_keep_action`
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L527-L553), `_handle_download_prompt_response`
- **Versagens-Szenario:**
  Entscheidet sich der Nutzer über den Dialog für „Löschen“ oder wird ein Part-File umbenannt (`parts[0].rename(output_file)`, Z. 342), prüfen diese Methoden nicht, ob noch eine Player-Kachel die Datei geöffnet hält.
  - `_safe_video_stop()` wird in diesen Pfaden nicht aufgerufen.
  - Unter Windows schlägt `rename` mit `PermissionError` fehl und wird durch `except OSError: pass` stumm ignoriert. Die Datei bleibt im falschen Part-Zustand, und der Player zeigt ein Standbild/Schwarzbild.
- **Minimal-invasive Empfehlung:**
  Vor Lösch- oder Rename-Operationen prüfen, ob eine Kachel die Datei abspielt, und gezielt `await self._safe_video_stop(entry["video"])` vorschalten.

#### H3: Ungeschützte Zugriffe & Race Conditions auf `active_downloads` zwischen Thread-Pool und UI

- **Datei & Funktion:**
  - [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L411-L432), `_stop_running_downloads` (Z. 411–432)
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L1264-L1282), `stop_download` (Z. 1264–1282)
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L1326-L1399), `_append_download_job` (Z. 1326–1399)
- **Versagens-Szenario:**
  `_stop_running_downloads` wird beim Beenden via `asyncio.to_thread` im Hintergrund-Worker aufgerufen (Z. 541). Es iteriert über `self.active_downloads` und ruft `self._update_download_states()` auf, während parallel der UI-Eventloop oder der Reconnect-Task `_append_download_job` ausführt (`self.active_downloads.append(...)`).
  - Dies führt sporadisch zu `RuntimeError: list changed size during iteration`.
  - Bei schnellem Mehrfachklick auf „Stopp“ fehlt ein `stop_requested`-Guard in `stop_download`, wodurch mehrfach konkurrierende Terminierungs-Threads für denselben Subprozess gespawnt werden.
  - `self._termination_threads = []` in Z. 419 überschreibt laufende Threads, wodurch `_finish_closing_window` nicht auf alle Beendigungen warten kann.
- **Minimal-invasive Empfehlung:**
  - Ein `threading.RLock` (`_download_lock`) für Zugriffe auf `self.active_downloads` und `self.completed_downloads` etablieren.
  - In `stop_download` prüfen: `if job.get("stop_requested"): return`.
  - In `_stop_running_downloads` zuvor einen Snapshot erzeugen (`list(self.active_downloads)`).

---

### 3. Mittel (Medium)

#### M1: Verwaiste Hilfs- und Vorschauprozesse bei hartem Crash (fehlende Win32 Job Object Bindung)

- **Datei & Funktion:**
  - [`src/roomcards/preview_stream.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/preview_stream.py#L129), `PreviewStream._run` (Z. 129)
  - [`src/ui/player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py#L1888), Roomcards-Server `subprocess.Popen` (Z. 1888)
  - [`src/runtime/video_converter.py`](file:///E:/Projekte/PlayerGrid/src/runtime/video_converter.py#L29) und [`src/runtime/video_trim.py`](file:///E:/Projekte/PlayerGrid/src/runtime/video_trim.py#L164)
- **Versagens-Szenario:**
  Während die Haupt-Downloads (`dl_cb.py`, `hls_download.py`, `video_dl`) sauber an `assign_process_to_kill_job()` gebunden sind, fehlen diese Aufrufe bei den MJPEG-Vorschau-FFmpegs, Hintergrund-Konvertern und dem Roomcards-Subprozess. Stürzt die App ab (Task-Manager, BSOD, Stromausfall), laufen diese Subprozesse als verwaiste Hintergrund-Zombies weiter und blockieren Port 8550 bzw. erzeugen hohe CPU-Last.
- **Minimal-invasive Empfehlung:**
  Einen universellen Prozess-Starter `spawn_supervised_process(...)` in `src/runtime/core.py` anlegen, der `assign_process_to_kill_job(proc)` für jeden gestarteten Subprozess ausnahmslos aufruft.

#### M2: Unkoordinierter 4K-Downscale mit blindem `time.sleep` kollidiert mit mpv

- **Datei & Funktion:** [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py#L305-L327), `_trigger_4k_downscale_if_needed` (Z. 315–326)
- **Versagens-Szenario:**
  Nach Beendigung einer 4K-Aufnahme startet ein Daemon-Thread, schläft blind 3 Sekunden (`time.sleep(3.0)`, Z. 318) und führt dann `convert_4k_to_2k(output_file)` aus. Lädt der Player die Zieldatei parallel noch zum Abspielen, schlägt das Überschreiben fehl. Die Exception wird in Z. 322 durch `except Exception: pass` stumm verworfen; der Anwender erhält nie das 2K-Derivat.
- **Minimal-invasive Empfehlung:**
  Blindes `time.sleep(3.0)` durch ein definiertes Event/Signal nach Freigabe des Players ersetzen und Fehler im Runtime-Log protokollieren.

#### M3: Feste temporäre Dateinamen bei konkurrierenden Settings-Schreibern

- **Datei & Funktion:** [`src/runtime/settings.py`](file:///E:/Projekte/PlayerGrid/src/runtime/settings.py#L847-L858), `save_app_settings` (Z. 851: `.app_settings.json.tmp`)
- **Versagens-Szenario:**
  Schreiben zwei Prozesse gleichzeitig (z. B. Haupt-Player und Roomcards-Webprozess), überschreiben sie dieselbe Datei `.app_settings.json.tmp`. Dies führt unter Windows zu `PermissionError` beim atomaren `replace()` oder zu unvollständig geschriebenem JSON.
  - `load_app_settings()` (Z. 840) fällt bei defektem JSON stumm auf `DEFAULT_APP_SETTINGS` zurück, wodurch Nutzer-Konfigurationen verloren gehen.
- **Minimal-invasive Empfehlung:**
  Wie bei `ACTIVE_PLAYERS_FILE` (Z. 385) einen eindeutigen Namen verwenden:  
  `APP_SETTINGS_CONFIG.with_name(f"{APP_SETTINGS_CONFIG.name}.tmp.{os.getpid()}_{time.time_ns()}")`.

#### M4: Stumme Fehlerbehandlung maskiert kritische Systemfehler

- **Datei & Funktion:**
  - [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L1101-L1113), `_dispatch_finalize_recording_task` (Z. 1103, 1111)
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L185-L226), `_download_refresh_loop` (Z. 187, 191, 195, 203, 207, 211, 215, 219, 224)
  - [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L504-L517), `close_window` (Z. 504, 516)
- **Versagens-Szenario:**
  In `_dispatch_finalize_recording_task` werden Fehler beim Aufbau des Keep/Delete-Dialogs mit `except Exception: pass` abgefangen. Bricht der Dialog durch einen internen Flet-Fehler ab, erfährt der Nutzer nie, dass eine Aufnahme fertig ist, und die Datei verbleibt ungesichert.
  Im Poller-Loop maskieren sieben aufeinanderfolgende `except Exception: pass`-Blöcke dauerhafte Defekte in der Download-Queue oder beim Stream-Status.
- **Minimal-invasive Empfehlung:**
  Etablierung eines zentralen Hilfsaufrufs `append_runtime_log("system_audit", ...)` innerhalb der Exception-Blöcke, um Fehlfunktionen im Logfile transparent zu machen.

---

### 4. Gering (Low)

- **G1: Test-Mocks im regulären Produktionscode:**  
  [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L2010-L2015) (Z. 2010) importiert dynamisch `unittest.mock.MagicMock`. Dies sollte über Dependency-Injection oder Test-Fixtures gelöst werden.
- **G2: Synchrone Blockade in `_confirm_duplicate`:**  
  [`src/ui/player_dialogs_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_dialogs_mixin.py#L483-L500) (Z. 497) wartet bis zu 30 s per `answered.wait(timeout=30)`. Wird dies versehentlich vom Main-Thread gerufen, blockiert die UI. Sollte vollständig auf Callback-Muster umgestellt werden.
- **G3: Zu knapper Teardown-Timeout:**  
  [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L566-L568) (Z. 566) wartet insgesamt max. 1.5 s auf alle Terminierungs-Threads. Für das ordentliche Finalisieren von MP4-Containern (Moov-Atom) durch FFmpeg ist dieser Wert unter Last zu gering. Empfohlen werden 3.0 bis 4.0 s.
- **G4: Synchronsperre bei Vorschau-Stream-Stop:**  
  [`src/roomcards/preview_stream.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/preview_stream.py#L80) führt `self._thread.join(timeout=5)` synchron aus. Beim schnellen Durchscrollen von Roomcards kann dies zu Rucklern führen. Aufruf sollte über `asyncio.to_thread` gekapselt werden.

---

1. **Phase 1 (Sofortmaßnahme / Crash- & Datenverlustschutz):**
   - Fix **K1**: `try/finally`-Absicherung, Stall-Watchdog und `-rw_timeout` in `hls_download.py`. ✅
   - Fix **H3**: Threading-Lock und Guard gegen Mehrfachklicks bei Download-Stopps. ✅
2. **Phase 2 (UI-Responsivität & Windows-Dateihandles):**
   - Fix **H1 & H2**: Asynchrone Kapselung der Datei-Löschungen via `to_thread` und vorgeschalteter `_safe_video_stop`-Check. ✅
3. **Phase 3 (Prozess- & Settings-Härtung):**
   - Fix **M1**: Win32 Job Object Bindung für Preview-Streams und Hilfsprozesse. ✅
   - Fix **M3**: Eindeutige PID/Timestamp-Dateinamen bei Settings-Updates. ✅
   - Fix **M4**: Ergänzung von `append_runtime_log` in stummen `except`-Blöcken. ✅

---

## Teil II: Tiefen-Audit der Phasen 1–5 & Feinhärtung (K-1 bis G-7, Stand 16.10.2026)

### A. Bewertung von `FREEZE_STREAM_ENDE_ANALYSE_UND_LOESUNG.md`

Die Ursachenanalyse der vier Hauptkomplexe (HLS-Pipe-Deadlock, Stream-Ende-Kaskade, Zombie-Prozesse, synchrone Platten-I/O) war **zutreffend**. Die Maßnahmen der Phasen 1–5 waren im Code umgesetzt (`stdout=DEVNULL`, `_safe_video_stop`, Job Object, `_prefetch_growing_files`, 1080p-Pflicht, MRO-Bereinigung). Dennoch verblieben subtile Restlücken an den Schnittstellen zwischen Flet 0.85, `flet_video`/libmpv, FFmpeg-Containerformaten und nebenläufigen Worker-Threads, die im Rahmen von **Audit II (K-1 bis G-7)** identifiziert und vollständig behoben wurden:

---

### B. Befunde & Umgesetzte Lösungen (K-1 bis G-7)

#### 1. Kritisch (Critical)

##### K-1: `video.playlist = []` ohne `video.update()` und ohne `video.stop()` lässt mpv-Dateihandle unter Windows offen
- **Datei & Funktion:**
  - [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L856-L877), `_safe_video_stop` (Z. 856–877)
  - [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L1052-L1083), `_stop_players_for_file_sync` (Z. 1052–1083)
- **Versagens-Szenario:**
  In Flet 0.85 ist `video.playlist = []` nur eine Python-Property-Mutation; ohne `video.update()` erfährt der Flutter-Client nichts davon, solange `self._active_dialog is not None` in `_download_refresh_loop` globale `page.update()`-Aufrufe unterdrückt. Zudem hält `video.pause()` den Demuxer samt Dateihandle offen. Beim Klick auf „Löschen“ oder beim Rename `.part1` → `.mp4` lief `_unlink_path_with_retries_async` in `[WinError 32]`.
- **Umgesetzter Fix:**
  - Nach `video.playlist = []` wird unmittelbar `video.update()` aufgerufen (in `_safe_video_stop` und `_stop_players_for_file_sync`).
  - Nach `_safe_video_pause` wird zusätzlich `await asyncio.wait_for(stop_res, timeout=1.5)` für `video.stop()` sowie `await asyncio.sleep(0.05)` ausgeführt.
  - Exceptions beim Leeren der Playlist werden via `append_runtime_log("system_resilience", "safe_video_stop_clear_playlist_failed", ...)` protokolliert.

##### K-2: Gleichzeitige Modaldialoge überschreiben `self._active_dialog` / fehlerhaftes `show_dialog` legt Refresh-Loop still
- **Datei & Funktion:**
  - [`src/ui/player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L425-L470), `_show_dialog` & `_close_dialog` (Z. 425–470)
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L298-L299), `_download_refresh_loop`
- **Versagens-Szenario:**
  Enden zwei Streams kurz nacheinander, überschrieb der zweite `_show_dialog`-Aufruf `self._active_dialog`, ohne den ersten Dialog zu schließen (verwaiste Dialog-Route). Schlug `page.show_dialog` fehl, blieb `self._active_dialog` dauerhaft ungleich `None`, wodurch `_download_refresh_loop` endlos mit `continue` übersprang.
- **Umgesetzter Fix:**
  - Einführung einer FIFO-Warteschlange `self._pending_dialogs`: Ist bereits ein Dialog aktiv, wird der neue Dialog gequeued und erst in `_close_dialog()` automatisch geöffnet.
  - Schlägt das Öffnen in `_show_dialog` fehl (`opened is False`), wird `self._active_dialog = None` zurückgesetzt.

---

#### 2. Hoch (High)

##### H-1: HLS-Download mit `-movflags +faststart` erzeugt bei Stall-Kill oder Verbindungsabbruch unlesbare `.mp4`-Dateien
- **Datei & Funktion:** [`src/runtime/hls_download.py`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py#L197-L202), `download_master_playlist_async` (Z. 197–202)
- **Versagens-Szenario:**
  Klassisches MP4 mit `+faststart` schreibt das `moov`-Atom erst beim regulären Prozessende. Wird `ffmpeg` durch den 30s-Stall-Watchdog per `process.kill()` beendet, fehlt das `moov`-Atom und die gesamte bisherige Aufnahme ist korrupt.
- **Umgesetzter Fix:**
  Umstellung auf fragmentiertes MP4 (`-movflags +frag_keyframe+empty_moov+default_base_moof`), sodass jedes Fragment unabhängig dekodierbar ist.

##### H-2: Synchrones `probe_duration(output_file)` (bis 3,0 s `ffmpeg`-Demux-Scan) im UI-Eventloop
- **Datei & Funktion:** [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L1897-L1913), `_update_download_states_impl` (Z. 1897–1913)
- **Versagens-Szenario:**
  Beim Abschluss eines Downloads rief `_update_download_states` synchron `probe_duration(output_file)` im 1s-Refresh-Loop auf. Bei großen oder fragmentierten Dateien führt `probe_duration` einen `ffmpeg -f null -`-Scan mit bis zu 3,0 s Timeout aus und fror die UI ein.
- **Umgesetzter Fix:**
  Auslagerung von `probe_duration` in einen dedizierten Daemon-Thread (`_probe_job_duration`), der `job["duration_seconds"]` nach Abschluss unter `_download_state_lock` aktualisiert und persistiert.

##### H-3: Parallele/reentrante Aufrufe von `_update_download_states` ohne Exklusiv-Guard
- **Datei & Funktion:** [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L1730-L1746), `_update_download_states` (Z. 1730–1746) & Z. 1922
- **Versagens-Szenario:**
  `_update_download_states` wurde gleichzeitig vom UI-Eventloop und aus `asyncio.to_thread`-Workern (`_stop_running_downloads`) aufgerufen. Dadurch konnten fertige Jobs doppelt in `completed_downloads` eingetragen werden; zudem ersetzte `self.active_downloads = still_active` die Listenreferenz.
- **Umgesetzter Fix:**
  Non-blocking Guard `_download_update_guard = threading.Lock()` (`acquire(blocking=False)`) um `_update_download_states_impl` sowie In-Place-Mutation `self.active_downloads[:] = still_active`.

##### H-4: Auto-Reconnect-Zähler `retry_count` ging verloren (unbegrenzte Reconnect-Schleife)
- **Datei & Funktion:** [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L1868-L1885), `_update_download_states_impl` (Z. 1868–1885)
- **Versagens-Szenario:**
  `job["retry_count"] = retries + 1` wurde auf dem alten, beendeten `job`-Dict gesetzt, während `_start_recording_process` ein neues Job-Dict mit `retry_count = 0` an `self.active_downloads` anhängte und das alte Dict in `still_active` verblieb.
- **Umgesetzter Fix:**
  Übernahme von `new_job["retry_count"] = retries + 1` auf den neu gestarteten Job und Entfernen des alten Prozesses aus `self.active_downloads[:]`.

---

#### 3. Mittel (Medium)

##### M-1: Synchrone Dateisuche (`iterdir`/`stat`) vor Keep/Delete-Dialog auf dem Eventloop
- **Datei & Funktion:**
  - [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py#L436-L463), `_prepare_keep_or_delete_prompt_data` & `_prompt_keep_or_delete_recording_async`
  - [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L2110-L2123), `_dispatch_finalize_recording_task`
- **Umgesetzter Fix:**
  Dateisuche (`_find_recording_files`, `exists()`, `stat()`) wird in `_prompt_keep_or_delete_recording_async` via `await asyncio.to_thread(...)` ausgeführt, bevor der Flet-Dialog im UI-Thread geöffnet wird.

##### M-2: Verbleibende `subprocess.Popen`- / `subprocess.run`-Aufrufe ohne `spawn_supervised_process`
- **Datei & Funktion:**
  - [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L3282) (Z. 3282, 3361, 3445)
  - [`src/player/room_playback.py`](file:///E:/Projekte/PlayerGrid/src/player/room_playback.py#L110-L160) (Z. 110–160)
  - [`src/runtime/video_trim.py`](file:///E:/Projekte/PlayerGrid/src/runtime/video_trim.py#L306) (Z. 306)
- **Umgesetzter Fix:**
  Durchgängige Nutzung von `spawn_supervised_process` bzw. `run_supervised_process` für sofortige atomare Job-Object-Bindung beim Prozessstart.

##### M-3: Datenverlust durch `target.unlink()` bei Freeze/Silence-Limit
- **Datei & Funktion:** [`src/runtime/hls_download.py`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py#L381-L389)
- **Umgesetzter Fix:**
  Statt `target.unlink()` wird die Datei via `target.replace(suspect_target)` in `<stem>.suspect.mp4` umbenannt.

##### M-4: Synchrones `picked.stat().st_size` im UI-Thread trotz Hintergrund-Prefetch
- **Datei & Funktion:** [`src/player/player_sources_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L489-L509) & Z. 607–616
- **Umgesetzter Fix:**
  `_prefetch_growing_files` ermittelt `st_size` bereits im Worker-Thread (`self._growing_prefetch_sizes`), sodass `_refresh_growing_file_players` im UI-Thread keinen synchronen `stat()`-Syscall mehr ausführt.

##### M-5: Kein `video.stop()` vor Datei-Operationen
- **Datei & Funktion:** [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L870-L877)
- **Umgesetzter Fix:**
  Gemeinsam mit **K-1** in `_safe_video_stop` umgesetzt (`video.stop()` mit 1,5 s Timeout nach `video.update()` und `_safe_video_pause`).

---

#### 4. Gering (Low)

- **G-1 (Adaptives `.partN`-EOF-Polling):** [`_has_entry_near_part_eof`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L511-L526) verkürzt das Refresh-Intervall in `_refresh_growing_file_players_async` automatisch von 5,0 s auf 1,0 s, sobald sich ein Player innerhalb von `2 * GROWING_EOF_TOLERANCE_MS` vor dem Ende einer `.partN`-Datei befindet. ✅
- **G-2 (Logging statt stummem `except Exception: pass`):** Strukturierte `append_runtime_log`-Einträge ergänzt in `_safe_video_stop`, `_finish_recording_keep_action_async` und beim Auto-Reconnect in `_update_download_states_impl`. ✅
- **G-3 (Settings-Schema-Parität):** `roomcard_feed_url`, `roomcard_keywords`, `roomcard_tags` und `roomcard_tag_match_mode` synchron in [`DEFAULT_APP_SETTINGS`](file:///E:/Projekte/PlayerGrid/src/runtime/settings.py#L112-L115) und [`normalize_app_settings`](file:///E:/Projekte/PlayerGrid/src/runtime/settings.py#L1349-L1358) registriert. ✅
- **G-4 (Logging in `_atomic_write_json`):** `os.replace`-Fehler in [`_atomic_write_json`](file:///E:/Projekte/PlayerGrid/src/runtime/settings.py#L84-L95) werden via `append_runtime_log("system_resilience", "atomic_write_json_replace_failed", ...)` protokolliert. ✅
- **G-5 (Persistentes `_download_state_lock` auf `__new__`-Instanzen):** `getattr(self, "_download_state_lock", threading.RLock())` in allen Mixins durch `self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())` ersetzt. ✅
- **G-6 (Erreichbarkeit Auto-Play nach Download):** Einrückung von `if self._auto_play_download_in_player(job):` in [`player_download_mixin.py:1935`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L1935) korrigiert (stand zuvor unerreichbar nach `continue`). ✅
- **G-7 (Dokumentations-Synchronisation):** Zeilennummern, Sequenzdiagramme und Schutzmechanismen in `KRITISCHE_DATEIEN_UND_FUNKTIONEN.md`, `FREEZE_STREAM_ENDE_ANALYSE_UND_LOESUNG.md`, `RECENT_CHANGES.md`, `TODO.md` und `CHANGELOG.md` aktualisiert. ✅
