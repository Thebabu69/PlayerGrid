# Tests & Verifikation — Index

Zentraler Index aller Testsuiten, Modultests und Verifikationsskripte von PlayerGrid.

Stand: **2026-10-08** · 137 automatisierte Pytest-Tests + 3 Verifikations-Suiten.

Für die gezielten Abnahmen der laufenden Referenzübernahme siehe den
[Referenzvergleich und Umsetzungsplan](../docs/active/PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md).

---

## Schnellübersicht

```powershell
# 1. Vollständige Pytest-Suite
.\.venv\Scripts\python.exe -m pytest tests\

# 2. Gezielte Modulläufe
.\.venv\Scripts\python.exe -m pytest tests\player\
.\.venv\Scripts\python.exe -m pytest tests\roomcards\
.\.venv\Scripts\python.exe -m pytest tests\runtime\
.\.venv\Scripts\python.exe -m pytest tests\ui\

# 3. Headless Flet- & Zustands-Verifikator
.\.venv\Scripts\python.exe .\tests\verify_player_grid.py

# 4. Playwright Web-UI Browser-Verifikator
.\.venv\Scripts\python.exe .\tests\verify_web_ui.py

# 5. Flet API Kompatibilitäts-Check
.\.venv\Scripts\python.exe .\tests\check_flet_api.py

# 6. Kanonischer 4-Phasen Headless-Gesamtlauf
powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1
```

---

## Test-Verzeichnisse (analog zu `src/`)

### 1. [`tests/player/`](player/README.md) — Tests für Anwendungslogik & Mixins

Prüft die Kernklasse `PlayerGridFlet` und deren Anwendungs-Mixins.

| Testdatei | Testfokus & Abdeckung |
| --- | --- |
| [`test_player_grid_multi_stream.py`](player/test_player_grid_multi_stream.py) | Grid-Wiedergabe mehrerer Streams, Stall-Erkennung, Quellverwaltung |
| [`test_player_download_mixin.py`](player/test_player_download_mixin.py) | Download-Warteschlange (unbegrenzt parallele Downloads), Panel-Refresh, Job-Status, Abbruch-Logik |
| [`test_stream_lifecycle.py`](player/test_stream_lifecycle.py) | Growing-File-Pufferung (8 MB Schwellenwert), Schutz vor vorzeitigem EOF & Playlist-Resets, O(1) Mapping `active_download_id` |
| [`test_growing_monitor.py`](player/test_growing_monitor.py) | Asynchrones Duration-Monitoring wachsender Aufnahmen ohne Playlist-Reset (Phase 3) |
| [`test_p2_grid_shift_red.py`](player/test_p2_grid_shift_red.py) | Sequentieller Links-Shift beim Schließen von Player-Karten (Identität & MRO) |
| [`test_p4_recorder_red.py`](player/test_p4_recorder_red.py) | Duplikat-Schutz & Threadsicherheit beim Recorder-Start via Raum-Key |
| [`test_keyboard_hover_controls.py`](player/test_keyboard_hover_controls.py) | Tastatur-Shortcuts (R -> Web-UI, Strg+W sicheres Schließen, M/Leertaste Hover vs. Global mit Umschalt, Master-Lautstärke) |
| [`test_stream_reconnect_nonblocking.py`](player/test_stream_reconnect_nonblocking.py) | Nicht-blockierender Reconnect-Lifecycle, UI-Countdown, Fast-Exit bei Offline/Ended, Download-Guard, File-Handle-Freigabe & Monitor-Cancellation |

### 2. [`tests/roomcards/`](roomcards/README.md) — Tests für Raumliste & Web-UI

Prüft API-Client, Raum-Handoff, Vorschaustreams und die Flask-Weboberfläche.

| Testdatei | Testfokus & Abdeckung |
| --- | --- |
| [`test_active_players_event_sync.py`](roomcards/test_active_players_event_sync.py) | Ereignisbasierte Aktiv-Synchronisation in `.active_players.json` mit App-PID-Crashschutz (FA-RC-25) |
| [`test_roomlist_contract.py`](roomcards/test_roomlist_contract.py) | Chaturbate-API-Client, Paginierung (max. 90 Räume), Hashtag-Übergabe |
| [`test_rcw3_handoff.py`](roomcards/test_rcw3_handoff.py) | Handoff aus Standalone-/Embedded-Raumliste in den Player (Inbox/Heartbeat) |
| [`test_rcw3_preview.py`](roomcards/test_rcw3_preview.py) | JPEG-Vorschaustream (`JpegStreamer`) bei Hover |
| [`test_rcw4_web_api_preview.py`](roomcards/test_rcw4_web_api_preview.py) | `PreviewStreamerGuard` zur Verhinderung paralleler Streamer & sicheres Freigeben |
| [`test_web_api.py`](roomcards/test_web_api.py) | Flask-API Endpunkte (`/api/rooms`, `/api/window-size`, `/api/download`, `/api/open`, `/preview/<id>`, `/preview-video/<id>`) |
| [`test_web_api_e2e.py`](roomcards/test_web_api_e2e.py) | End-to-End API-Szenarien mit Filterung und Tag-Abgleich |
| [`test_web_subprocess.py`](roomcards/test_web_subprocess.py) | Start & Prozess-Lifecycle des Web-Servers (`web_launcher`, `web_server`) |

### 3. [`tests/runtime/`](runtime/README.md) — Tests für Worker, Prozesse & Persistenz

Prüft Worker-Subprozesse, FFmpeg-Operationen, Settings und Systemaufrufe.

| Testdatei | Testfokus & Abdeckung |
| --- | --- |
| [`test_browser.py`](runtime/test_browser.py) | `open_url()` (Privat-Fenster für Brave, Edge, Chrome, Firefox + Fallbacks) |
| [`test_bundled_tools.py`](runtime/test_bundled_tools.py) | Auflösung gebündelter Tools (`ffmpeg`, `yt-dlp`), Asset-Pfade und Start-Kommandos (FA-QS-06) |
| [`test_dl_cb_errors.py`](runtime/test_dl_cb_errors.py) | Fehlerbehandlung in `dl_cb.py` (fehlendes FFmpeg, single audio, mkdir) |
| [`test_dl_cb_fallback.py`](runtime/test_dl_cb_fallback.py) | Format-Fallbacks, Impersonation-Retries, Referer-Verhalten |
| [`test_media_state.py`](runtime/test_media_state.py) | `MediaStateTracker` (Tracking von Video/Standbild/Offline-Phasen & Gaps) |
| [`test_p1_terminate_red.py`](runtime/test_p1_terminate_red.py) | Zweistufige Prozessbaum-Terminierung (`terminate_process_tree`) |
| [`test_preview_fps_setting.py`](runtime/test_preview_fps_setting.py) | Normalisierung & Wertegrenzen (1–30 FPS, Default 15.0) für `roomcard_preview_fps` in `settings.py` |
| [`test_terminate_process_tree.py`](runtime/test_terminate_process_tree.py) | Gründliche Prüfung der PID- und Child-Terminierung unter Windows |
| [`test_settings_session_restore.py`](runtime/test_settings_session_restore.py) | Persistenz in `settings.py` und Wiederherstellung beim Start |
| [`test_silence_freeze_abort.py`](runtime/test_silence_freeze_abort.py) | Automatischer Download-Abbruch bei Silence-/Freeze-Schwellenwertüberschreitung |
| [`test_video_converter.py`](runtime/test_video_converter.py) | 4K→2K-Konverter, Metadaten-Probe, NVENC/libx264 Fallback |
| [`test_video_trim.py`](runtime/test_video_trim.py) | Nicht-destruktiver Schnitt via FFmpeg Concat-Demuxer, Intervalle |
| [`test_xhamster_live.py`](runtime/test_xhamster_live.py) | Extraktion & Routing von xHamsterLive via `video_dl` |

### 4. [`tests/ui/`](ui/README.md) — Tests für Oberfläche & Dialoge

Prüft Flet-Dialoge, File-Picker und Render-Logik.

| Testdatei | Testfokus & Abdeckung |
| --- | --- |
| [`test_nonblocking_ui_handlers.py`](ui/test_nonblocking_ui_handlers.py) | Statisches AST-Audit und Laufzeitprüfung gegen blockierende Aufrufe im UI-Thread (FA-QS-05) |
| [`test_pick_local_files.py`](ui/test_pick_local_files.py) | Datei-Dialog für lokale Videodateien (`PlayerDialogsMixin.pick_files`) |
| [`test_ui_improvements.py`](ui/test_ui_improvements.py) | Menü-Trennung (Datei vs. Aufnahmen), deutsche Labels, Responsive Layout, HLS-Auflösungsfilter, Settings-Dialog |

---

## Meta-Tests & Prüfskripte im Root von `tests/`

| Datei | Funktion |
| --- | --- |
| [`test_source_quality.py`](test_source_quality.py) | Prüft deutsche Docstrings und syntaktische Importierbarkeit aller `src/`-Module |
| [`test_verification_trace.py`](test_verification_trace.py) | Unit-Tests für das strukturierte Evidenz-Logging (`verification_trace.py`) |
| [`conftest.py`](conftest.py) | Zentrale Pytest-Konfiguration (Flask-Auto-Detection & Test-Filter) |
| [`verification_trace.py`](verification_trace.py) | Evidenz-Framework zur Nachweisführung |
| [`check_flet_api.py`](check_flet_api.py) | Statische Prüfung der Flet-Attribute gegen Flet 0.85/0.86 |
| [`verify_player_grid.py`](verify_player_grid.py) | Vollständiger Headless-Zustandsprüfer (Downloads, Recorder, Grid, Roomcards) |
| [`verify_web_ui.py`](verify_web_ui.py) | Playwright E2E-Browser-Test für die Web-UI |
| [`run_headless_checks.ps1`](run_headless_checks.ps1) | 4-Phasen Gesamtlauf mit Protokollierung in `last_headless_run.log` |
