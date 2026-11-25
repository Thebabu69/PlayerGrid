# Umfassende technische Analyse & Implementierungsplan: Laufzeit-Architektur, Freezes, Deadlocks & Concurrency-Schwachstellen

**Stand:** 15.10.2026  
**Status:** Code vollständig implementiert & headless verifiziert (Phasen 1–5); manuelle Live-Abnahme offen  
**Betroffene Module:**

- `src/runtime/hls_download.py`
- `src/player/player_state_mixin.py`
- `src/player/player_sources_mixin.py`
- `src/player/player_download_mixin.py`
- `src/player/player_recording_mixin.py`
- `src/ui/player_render_mixin.py`
- `src/ui/player_window_mixin.py`
- `src/runtime/dl_cb.py`
- `docs/active/FUNKTIONALE_ANFORDERUNGEN.md`

---

## 1. Executive Summary

Die systematische Tiefenanalyse der tatsächlichen Code- und Laufzeitarchitektur hat **vier kritische Ursachenkomplexe** offengelegt, die unmittelbar für Hänger, Deadlocks und Freezes im laufenden Betrieb verantwortlich sind:

1. **Ein echter OS-Pipe-Deadlock im HLS-Downloader** (`hls_download.py`), der FFmpeg-Downloads nach dem Füllen des Windows-Kernel-Pipepuffers (4–64 KB) dauerhaft einfrieren lässt.
2. **Mehrfache UI-Thread-Blockaden beim Stream-Ende** (`player_state_mixin.py`), wo ungeschützte Video-Stopps (`_safe_video_stop`), synchrone Festplatten-Abfragen (`stat()`, `iterdir()`) und modale Dialoge im selben Tick auf den asynchronen Flet-Eventloop treffen.
3. **Subprozess-Zombies unter Windows**, da Kindprozesse von `ffmpeg.exe` und `yt-dlp.exe` nicht in ein Windows Job Object eingebunden sind und bei vorzeitigem Schließen oder Abstürzen als Geisterprozesse weiterlaufen.
4. **Flet-Thread-Safety-Verletzungen**, bei denen reine OS-Hintergrundthreads ohne Kapselung direkt `self.page.update()` aufrufen.

---

## 2. Detaillierte Befunde der kritischen Laufzeit- & Concurrency-Schwachstellen

### 2.1 🔴 Kritisch: OS-Pipe-Deadlock in `src/runtime/hls_download.py`

- **Fundstelle:** [`src/runtime/hls_download.py#L158-L165`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py#L158-L165)
- **Code-Mechanismus:**

  ```python
  process = subprocess.Popen(
      cmd,
      stdout=subprocess.PIPE,  # <-- Pipe wird geöffnet!
      stderr=subprocess.PIPE,
      stdin=subprocess.DEVNULL,
  )
  ```

  Im nachfolgenden Loop wird ausschließlich `process.stderr.readline()` ausgelesen. Der Deskriptor `stdout` wird **zu keinem Zeitpunkt geleert**.
- **Konsequenz:** Der Windows-Kernel stellt für Anonymous Pipes einen Puffer von 4 bis 64 KB bereit. Sobald FFmpeg (z. B. durch Warnungen, Filter-Ausgaben oder Demuxer-Meldungen) diesen Puffer füllt, blockiert das Betriebssystem den internen `write`-Aufruf von FFmpeg. Der Prozess friert ein, der Download steht für immer still.
- **Lösung:** `stdout=subprocess.DEVNULL` setzen oder `stderr=subprocess.STDOUT` zusammenführen.

---

### 2.2 🔴 Kritisch: Freeze & Hänger bei Stream-Ende (`user_paused` & `stream_ended`)

- **Fundstelle:** [`src/player/player_state_mixin.py#L1195-L1217`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L1195-L1217)
- **Code-Mechanismus:**
  Erreicht ein Stream seinen Terminal-Status (Verbindungsabbruch, Stream-Ende, Reconnects erschöpft):

  ```python
  player_state["playing"] = False
  player_state["user_paused"] = True
  entry["stream_ended"] = True
  video = entry.get("video")
  if video is not None:
      await self._safe_video_stop(video)
  self._refresh_player_detail_entry(entry)
  stopped_job = self._stop_auto_record_for_entry(entry)
  if stopped_job is not None:
      self._finalize_or_prompt_recording(entry, stopped_job)
  if hasattr(self, "page") and self.page and getattr(self, "_active_dialog", None) is None:
      self.page.update()
  ```

- **Die 3 Kaskaden-Probleme:**
  1. **Ungeschützter Video-Stop:** Wenn der Remote-Stream abreißt, hängt `flet_video` / MediaKit intern beim Schließen der Netzwerk-Sockets. `_safe_video_stop` wartet ohne Timeout (`await video.pause()`), wodurch der Event-Loop blockiert.
  2. **Synchroner Dialog- und I/O-Aufruf:** `_finalize_or_prompt_recording` ruft synchron `_prompt_keep_or_delete_recording` auf. Darin werden `_update_download_states()`, Dateisuchen mit `iterdir()` und `stat().st_size` synchron ausgeführt.
  3. **Dateisperren verhindern Beenden/Löschen:** Die Eigenschaft `video.playlist = []` wird nicht vor dem Dialog geleert. Windows sperrt die `.mkv`-Datei; klickt der Nutzer im Prompt auf „Löschen“, schlägt das Löschen mit `PermissionError` fehl.
- **Lösung:**
  - `_safe_video_stop` mit striktem `asyncio.wait_for(..., timeout=1.5)` timeouten.
  - Vor dem Stoppen `video.playlist = []` zuweisen, um den Dateihandle sofort freizugeben.
  - Den Prompt-Dialog über `asyncio.create_task()` aus dem Stream-Check-Zyklus entkoppeln.

---

### 2.3 🟡 Hoch: Zombie-Subprozesse unter Windows bei Crash oder Beenden

- **Fundstelle:** [`src/player/player_state_mixin.py#L1369-L1375`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L1369-L1375), [`src/runtime/dl_cb.py#L238`](file:///E:/Projekte/PlayerGrid/src/runtime/dl_cb.py#L238) und [`src/ui/player_window_mixin.py#L419-L423`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L419-L423)
- **Problem:**
  - Im Exit-Pfad (`_finish_closing_window`) werden Terminierungs-Threads mit `daemon=True` gestartet, gefolgt vom sofortigen Zerstören des Fensters via `await self._destroy_window()`.
  - Da `_terminate_process_tree` bis zu 1,0 s Grace-Timeout für `stdin.write('q\n')` vor `taskkill /F /T` wartet, kann der Python-Hauptprozess terminieren, bevor `taskkill` ausgeführt wird.
  - Bei Abstürzen (z. B. durch C-Extensions) existiert überhaupt kein Mechanismus, der Kindprozesse abräumt.
- **Konsequenz:** `ffmpeg.exe` und `yt-dlp.exe` laufen als verwaiste Hintergrundprozesse weiter, blockieren Zieldateien und verbrauchen dauerhaft CPU und Bandbreite.
- **Lösung:**
  1. Alle Subprozesse unter Windows in ein **Windows Job Object** mit `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` einbinden (garantiert OS-seitiges Beenden bei Parent-Tod).
  2. In `_finish_closing_window` die Terminierungs-Threads mit `join(timeout=1.5)` abwarten, bevor das Fenster zerstört wird.

---

### 2.4 🟡 Hoch: Event-Loop-Blockade durch synchrone Platten-I/O im 1-s-Takt

- **Fundstelle:** [`src/player/player_sources_mixin.py#L302-L322`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L302-L322) (`_refresh_growing_file_players`)
- **Problem:** In jeder Sekunde des Flet-Loops werden für alle aktiven Aufnahmen synchron:
  - `Path.exists()` und `Path.stat().st_size` mehrfach aufgerufen.
  - Verzeichnisse über `_find_recording_files()` mittels `iterdir()` gescannt.
- **Konsequenz:** Bei mehreren Streams oder langsameren Datenträgern (externe HDDs, Netzlaufwerke, USB) stockt der Flet-UI-Eventloop. Klicks auf Buttons oder Slider-Bewegungen reagieren mit spürbarer Latenz.
- **Lösung:** Dateiprüfungen über `asyncio.to_thread` auslagern und die Frequenz auf 5–10 Sekunden drosseln.

---

### 2.5 🟡 Mittel: Flet-Thread-Safety-Verletzung in `_take_snapshot`

- **Fundstelle:** [`src/ui/player_render_mixin.py#L681`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py#L681)
- **Problem:**

  ```python
  def _worker():
      ...
      self.status.value = f"Snapshot gespeichert: {out_file.name}"
      self.page.update()  # <-- Aufruf aus reinem OS-Hintergrundthread!
  threading.Thread(target=_worker, daemon=True).start()
  ```

- **Konsequenz:** Flet arbeitet asynchron über einen internen WebSocket/IPC-Server. Direkte Aufrufe von `page.update()` aus OS-Threads umgehen Flets internen Synchronisations-Lock und führen zu unvorhersehbaren UI-Fehlern oder Verbindungsabbrüchen.
- **Lösung:** Rückübergabe des UI-Updates an den Event-Loop über `self.page.run_task(...)` oder thread-sichere Callbacks.

---

### 2.6 ⚠️ Strukturell: Mixin-Architektur & Kapselungsbrüche

- **Fundstelle:** [`src/player/player_grid.py#L43-L52`](file:///E:/Projekte/PlayerGrid/src/player/player_grid.py#L43-L52)
- **Problem:** `PlayerGridFlet` erbt von **8 Mixins**. Es existieren keine definierten Interfaces oder Protocols:
  - `PlayerWindowMixin` greift direkt auf `self.active_downloads` (aus `PlayerDownloadMixin`) zu.
  - `PlayerSourcesMixin` ruft `self._find_recording_files` (aus `PlayerRecordingMixin`) auf.
  - `PlayerSourcesMixin#L921` implementiert `_remove_entry_from_layout`, was gegen die Architekturregel verstößt (Layout gehört in `player_window_mixin.py`).
  - `self.active_downloads` wird in `player_download_mixin.py#L1189` komplett neu instanziiert (`self.active_downloads = [...]`), während andere Threads darüber iterieren (Race Condition).
- **Lösung:** Einführung von `typing.Protocol`, Verschieben der Layout-Methoden in `player_window_mixin.py`, Absicherung geteilter Listen gegen gleichzeitige Mutationen.

---

### 2.7 ⚠️ Funktionale Lücke: Part-Wechsel bei abgebrochenen Aufnahmen

- **Fundstelle:** [`src/player/player_sources_mixin.py#L305-L321`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L305-L321)
- **Problem:** `dl_cb.py` schreibt bei Reconnects getrennte Dateien (`.part1.mkv`, `.part2.mkv` etc.). Die Player-Logik wählt prioritär `part1`. Wenn `part1` endet und `part2` weitergeschrieben wird, erreicht `flet_video` das Dateiende (EOF) von `part1` und **bleibt stehen**.
- **Konsequenz:** Der Stream bricht für den Nutzer optisch ab, obwohl im Hintergrund weiter aufgenommen wird.
- **Lösung:** Implementierung eines automatischen Playlist-Handoffs auf das nächste Part-Segment bei Erreichen von EOF.

---

### 2.8 ⚠️ Anforderungs-Widersprüche (FUNKTIONALE_ANFORDERUNGEN.md)

1. **HLS-Auflösungsprüfung (FA-PL-12c):**
   - FA-PL-12c fordert strikt 2K/1080p ohne Sub-1080p Fallback.
   - [`src/player/player_sources_mixin.py#L241-L245`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L241-L245) enthält weiterhin einen Fallback auf 720p/480p, der durch den veralteten Test `test_fallback_to_best_when_no_1080p` fälschlich geschützt wird.
2. **Textueller Widerspruch bei wachsenden Aufnahmen:**
   - Zeile 82 in `FUNKTIONALE_ANFORDERUNGEN.md` (Stand 08.10.) behauptet, Live-Streams würden *niemals* auf `.part`-Dateien umgebogen.
   - FA-PL-18 (Zeile 194, Stand 15.10.) und der Code implementieren das **8 MB Puffer-Delay**. Zeile 82 ist ein veraltetes Textrelikt und muss bereinigt werden.

---

## 3. Phasenplan zur Umsetzung mit Modell- und Effort-Matrix

Zur effizienten, risikoarmen und token-sparenden Behebung wird die Umsetzung in **5 klar voneinander abgegrenzte Phasen** unterteilt. Für jede Phase ist das optimale Modell und der notwendige Reasoning-Effort definiert.

```mermaid
flowchart TD
    P1["Phase 1: Quick-Wins & Notfall-Fixes<br/>(HLS Pipe Deadlock & Snapshot Thread-Safety)"] --> P2["Phase 2: Stream-Ende Lifecycle & Freeze-Entkopplung<br/>(Safe-Stop, Dialog-Entkopplung, File-Locks)"]
    P2 --> P3["Phase 3: Subprozess-Sicherheit & Exit-Härtung<br/>(Windows Job Objects & Clean Shutdown)"]
    P3 --> P4["Phase 4: Event-Loop Entlastung & Part-Wechsel<br/>(asyncio.to_thread & Part1->Part2 EOF-Handoff)"]
    P4 --> P5["Phase 5: Spezifikation, Mixin-Architektur & Tests<br/>(FA-PL-12c Fallback-Entfernung, Layout-MRO)"]
```

### 3.1 Modell- und Effort-Übersicht

| Phase | Fokus | Empfohlenes Modell | Effort / Denkstufe | Begründung |
| :---: | :--- | :--- | :---: | :--- |
| **Phase 1** | **Quick-Wins & Snapshot-Entfernung:** HLS Pipe-Deadlock (`DEVNULL`) & Archivierung Snapshot nach `alt/` | **Claude Sonnet 5.5** *(oder Gemini 3.8 Flash)* | **Medium** *(Flash: Low)* | Saubere Code-Entfernung und Archivierung nach Regel 4, einfacher Deadlock-Fix. |
| **Phase 2** | **Kernproblem:** Stream-Ende Lifecycle, Video-Stop Timeout & Dialog-Entkopplung | **Claude Sonnet 5.5** *(oder Opus)* | **High** | Zeitkritisches Asyncio-/Flet-Timing, Concurrency und Beheben des Haupt-Freezes. |
| **Phase 3** | **Stabilität:** Windows Job Objects & Beseitigung von Zombie-Prozessen | **Claude Sonnet 5.5** | **Medium** | Windows Win32-API (`ctypes`) Job-Object-Kapselung und saubere Exit-Threads. |
| **Phase 4** | **Performance & Kontinuität:** Event-Loop Platten-I/O Entlastung & Part-Wechsel (`.part1` -> `.part2`) | **Claude Sonnet 5.5** | **Medium** | Threadpool-Auslagerung von `stat`/`iterdir` und EOF-Handoff-Listener. |
| **Phase 5** | **Bereinigung:** FA-PL-12c Auflösungs-Fallback, Mixin-MRO & Doku-Bereinigung | **Gemini 3.8 Flash** *(oder Sonnet)* | **Low** | Refactoring von Methodenverschiebung, Textbereinigung und Test-Harmonisierung. |

---

### 3.2 Detailbeschreibungen der Phasen

#### Phase 1: Quick-Wins & Snapshot-Bereinigung (alt/ Archivierung) ✅ (Abgeschlossen)

* **Ziel:** Beseitigung des garantierten FFmpeg-HLS-Deadlocks und saubere Entfernung des ungenutzten Snapshot-Codes.
- **Aufgaben:**
  1. [`src/runtime/hls_download.py#L160`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py#L160): `stdout=subprocess.DEVNULL` setzen. ✅
  2. Archivierung von `_take_player_snapshot` nach `alt/unused_src_20261015/snapshot_feature.py` und Dokumentation in `README.md` (gemäß Projektregel 4). ✅
  3. Löschen von `_take_player_snapshot`, Shortcut `C` in `player_grid.py` und der Menüeinträge in `player_render_mixin.py` und `player_dialogs_mixin.py`. ✅
  4. Bereinigen der Snapshot-Tests in `tests/player/test_packet1_player_card_controls.py`. ✅
- **Modell & Effort:** **Claude Sonnet 5.5 (Medium)** oder **Gemini 3.8 Flash (Low)**.
- **Verifikation:** `.\.venv\Scripts\python.exe tests/verify_player_grid.py` (ALL PASS). ✅

#### Phase 2: Stream-Ende Lifecycle & Freeze-Entkopplung (Kernursache des Benutzerproblems) 🟡 (In manueller Verifikation)

* **Ziel:** Der Player darf niemals einfrieren, wenn ein Stream abreißt, offline geht oder beendet wird.
- **Aufgaben:**
  1. [`src/player/player_state_mixin.py#L1208`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L1208): `_safe_video_stop()` mit `asyncio.wait_for(timeout=1.5)` timeout-sicher kapseln. ✅
  2. Vor dem Stop und Dialog die Playlist leeren (`video.playlist = []`), um Dateisperren unter Windows sofort aufzuheben. ✅
  3. [`src/player/player_state_mixin.py#L1212`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L1212): `self._finalize_or_prompt_recording` über `asyncio.create_task` entkoppeln, damit der Stream-Prüfloop nicht blockiert wird. ✅
- **Modell & Effort:** **Claude Sonnet 5.5 (High)**.
- **Verifikation:**
  - Headless Check Suite (`run_headless_checks.ps1`): **PASS** ✅
  - Manuelle Prüfung mit Konfiguration `1. Player App (Debug mit Freeze-Diagnose)`: *Offen (Live-Test erforderlich)* ⏳

#### Phase 3: Windows Job Objects & Exit-Härtung (Prozess-Zombies eliminieren) 🟡 (In manueller Verifikation)

* **Ziel:** Verhindern, dass `ffmpeg.exe` oder `yt-dlp.exe` nach Schließen oder Absturz der App weiterlaufen.
- **Aufgaben:**
  1. In `src/runtime/core.py` ein Windows Job Object via `ctypes` initialisieren (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`). ✅
  2. Alle von `subprocess.Popen` erzeugten PIDs (`dl_cb.py`, `hls_download.py`) automatisch dem Job Object zuweisen. ✅
  3. In [`src/ui/player_window_mixin.py#L511`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L511) die Terminierungs-Threads vor `_destroy_window` kooperativ abwarten (`join(timeout=1.0)`). ✅
- **Modell & Effort:** **Claude Sonnet 5.5 (Medium)**.
- **Verifikation:**
  - Headless Check Suite (`run_headless_checks.ps1`): **PASS** ✅
  - Task-Manager Überprüfung nach App-Abschuss und normalem Fensterschluss: *Offen (Live-Test erforderlich)* ⏳

#### Phase 4: Event-Loop Entlastung & Part-Wechsel-Handoff 🟡 (In manueller Verifikation)

* **Ziel:** Vollkommen flüssige UI bei vielen parallelen Aufnahmen und nahtlose Wiedergabe über `.part1` -> `.part2`.
- **Aufgaben:**
  1. [`src/player/player_sources_mixin.py#L302`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L302): `_refresh_growing_file_players` Platten-I/O (`stat`, `iterdir`) via `asyncio.to_thread` auslagern und Prüfintervall auf 5 s drosseln. ✅
  2. In `player_sources_mixin.py` einen Event-Listener für Video-EOF einbauen, der prüft, ob eine `.part(N+1).mkv` existiert, und diese nahtlos einbindet. ✅
- **Modell & Effort:** **Claude Sonnet 5.5 (Medium)**.
- **Verifikation:**
  - Headless Check Suite (`run_headless_checks.ps1`): **PASS** ✅
  - Performance-Profilierung im Flet-UI während laufender 4K/1080p Aufnahmen: *Offen (Live-Test erforderlich)* ⏳

#### Phase 5: Spezifikationsabgleich, Mixin-MRO & Test-Harmonisierung ✅ (Abgeschlossen)

* **Ziel:** Vollständige Konformität mit `FUNKTIONALE_ANFORDERUNGEN.md` und Code-Hygiene.
- **Aufgaben:**
  1. In [`src/player/player_sources_mixin.py#L241`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L241) den Fallback auf Sub-1080p entfernen (`RuntimeError` bei Fehlen von 1080p/1440p gemäß FA-PL-12c). ✅
  2. Den veralteten Test `test_fallback_to_best_when_no_1080p` in `tests/ui/test_ui_improvements.py` auf Fehlererwartung umstellen. ✅
  3. [`_remove_entry_from_layout`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L921) nach `src/ui/player_window_mixin.py` verschieben. ✅
  4. Die veraltete Textzeile 82 in `docs/active/FUNKTIONALE_ANFORDERUNGEN.md` bereinigen. ✅
- **Modell & Effort:** **Gemini 3.8 Flash (Low)** oder **Claude Sonnet 5.5 (Low)**.
- **Verifikation:** `powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1` (100% PASS). ✅

#### Phase 6: Proaktives Architektur- & Resilienz-Audit (Feinhärtung K-1 bis G-7) ✅ (Abgeschlossen, Stand 16.10.2026)

* **Ziel:** Schließen der verbleibenden subtilen Restlücken aus den Phasen 1–5 (Flet 0.85 Client-Flush, Dialog-Queue, Fragmented MP4, Lock-/Thread-Guards).
- **Aufgaben:**
  1. **K-1 (`_safe_video_stop` & `_stop_players_for_file_sync`):** Explizites `video.update()` nach `video.playlist = []` sowie `video.stop()` (mit 1,5s Timeout) und 50ms Yield in [`src/player/player_state_mixin.py#L856-L877`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L856-L877), damit der Flutter/mpv-Client das Dateihandle sofort freigibt. ✅
  2. **K-2 (`_show_dialog` / `_close_dialog` Queue):** Dialog-Warteschlange (`self._pending_dialogs`) in [`src/ui/player_window_mixin.py#L425-L470`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py#L425-L470), damit gleichzeitige Stream-Enden sich nicht gegenseitig überschreiben oder `_active_dialog` bei Fehler dauerhaft blockieren. ✅
  3. **H-1 & M-3 (`hls_download.py`):** Umstellung von `-movflags +faststart` auf fragmentiertes MP4 (`+frag_keyframe+empty_moov+default_base_moof`) für Crash-/Kill-sichere Aufnahmen sowie Umbenennung in `.suspect.mp4` statt `unlink()` bei Freeze/Silence-Abbruch in [`src/runtime/hls_download.py`](file:///E:/Projekte/PlayerGrid/src/runtime/hls_download.py). ✅
  4. **H-2, H-3, H-4 (`player_download_mixin.py`):** Auslagerung von `probe_duration` in einen Hintergrund-Thread, non-blocking Re-Entrancy-Guard (`_download_update_guard`), In-Place-Listenmutation (`self.active_downloads[:] = ...`) und Erhalt von `retry_count` beim Auto-Reconnect. ✅
  5. **M-1 bis G-6:** Async-I/O in `_prompt_keep_or_delete_recording_async`, durchgängige Nutzung von `spawn_supervised_process`/`run_supervised_process`, adaptives `.partN`-EOF-Polling (1,0s nahe EOF), vollständige Schema-Parität in `DEFAULT_APP_SETTINGS` (`roomcard_*`) und strukturierte Fehlerprotokollierung via `append_runtime_log`. ✅
