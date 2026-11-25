# Recent Changes — Historisches Archiv (Juli – Anfang Oktober 2026)

Dieses Dokument enthält die archivierten Änderungsprotokolle für den Zeitraum Juli 2026 bis 09. Oktober 2026.
Aktuelle Änderungen des laufenden Sprints (ab 15. Oktober 2026) befinden sich in [docs/active/RECENT_CHANGES.md](../active/RECENT_CHANGES.md).

---

## 2026-10-09 (UI Ergonomie-Überholung, Single-Audio, Keyboard-Seek & Roomcards Web-UI Modernisierung)

- **PlayerGrid UI-Ergonomie & Audio-Steuerung ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py), [`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py), [`src/player/player_grid.py`](../../src/player/player_grid.py)):**
  - **Single-Audio-Modus („Audio follows Hover“):** Option in den Audio-Einstellungen; wenn aktiv, wird beim Überfahren einer Player-Karte mit der Maus nur deren Ton aktiviert, während alle anderen Slots stummgeschaltet werden.
  - **Tastatur-Seek & Wiedergabesteuerung:** Relative Navigation im gehoverten Player über `←` / `→` ($\pm 5\,\text{s}$), `J` / `L` ($\pm 10\,\text{s}$) sowie `K` / `Leertaste` für Play/Pause.
  - **Lautstärke & Tempo-Controls:** Slider auf 110px verbreitert, Mausrad-Feinjustierung ($\pm 5\%$) auf dem Lautstärkeregler, dynamisches Tempo-Badge (`1.5x`, `2.0x`) und 1-Klick Snapshot PNG via Hotkey `C` und Zahnrad-Menü.
  - **Menüleiste & Header:** Kaskadierende Flyouts für Dateiverlauf & URL-Verlauf mit „Verlauf leeren“, bündig gekürzte Pfade im Download-Menü, interaktiver Master-Mute-Button (`M`), globaler Status-Chip (Bandbreite, Sitzungsvolumen, Stream-Zähler).
  - **Kinomodus & Shortcuts:** Echtes Vollbild (`F` / `F11` / `Esc`) ohne störende Balken/Header, 0px einklappbares Download-Panel (`D`), Shortcut-Hilfedialog (`F1` / `?`) und Drag & Drop Ingestion für Videodateien und URLs.
- **Roomcards Web-UI Modernisierung ([`src/roomcards/web_api.py`](../../src/roomcards/web_api.py), [`src/roomcards/roomlist_client.py`](../../src/roomcards/roomlist_client.py), [`src/roomcards/web/`](../../src/roomcards/web/)):**
  - **Stream-Qualitätsfilter:** Neuer Dropdown-Filter im Header (*Alle Qualitäten*, *Nur Full HD+ (1080p+)*, *HD (720p+)*) mit direkter Metadaten- und Tag-Filterung.
  - **Echtes Infinite Scrolling & Chunk-Paging:** Batchgröße 60 Streams, initialer Seitenabruf in $\approx 100\,\text{ms}$, automatisches nahtloses Nachladen via `IntersectionObserver` beim Scrollen.
  - **Debounced Live-Suche (300 ms):** Sofortige Filterung im RAM beim Tippen plus automatische Serverabfrage nach 300 ms Tipp-Pause mit animiertem Spinner im Suchfeld.
  - **Dark-Slate Design & Smart DOM:** Einheitliches Farbkonzept (`#0F172A`, `#1E293B`, `#38BDF8`), flackerfreies DOM-Appending (`DocumentFragment`), 16:10 Vorschaubilder und Quick-Action-Buttons (`▶`, `Ähnliche`, `↗ HD`).
- **Verifikation & Testabdeckung (100% ALL PASS):**
  - `pytest tests/player/`: 65 Tests bestanden.
  - `pytest tests/roomcards/`: 47 Tests bestanden.
  - `tests/verify_web_ui.py` (Playwright Headless Browser): Alle 14 E2E-Szenarien bestanden.
  - `tests/verify_player_grid.py`: Alle Modultests bestanden.
  - `tests/check_flet_api.py`: Volle Flet 0.85 API-Kompatibilität bestätigt.

## 2026-10-09 (Mouflon v2 Decryptor, xHamsterLive/Stripchat Support, Live-Loudness & Reconnect-Optimierung)

- **Mouflon v2 Decryptor Modul ([`src/runtime/mouflon.py`](../../src/runtime/mouflon.py)):**
  - Vollständige Integration des Mouflon-Entschlüsselungsschemas für xHamsterLive und Stripchat (Doppio CDN).
  - `decode_mouflon_segment()`: SHA256-XOR-Entschlüsselung mit Unterstützung von Base64-URLs und berechneten Keystream-Strings (`hex:...`).
  - `decode_m3u8_content()`: Filtert und ersetzt Dummy-404-Segmente (`media.mp4`) in Standard-HLS sowie Low-Latency LL-HLS (`#EXT-X-PART:`).
  - `MouflonHLSProxy`: Lokaler transparenter HTTP-Proxy auf `127.0.0.1`, der entschlüsselte Playlists on-the-fly an FFmpeg und PlayerGrid ausliefert.
  - Speicherung und Persistenz bekannter Keys in `data/stripchat_mouflon_keys.json` (inkl. `NTK9aqcLmNFMWrpQ`).
- **Resolver-Optimierung ([`src/player/room_playback.py`](../../src/player/room_playback.py)):**
  - `resolve_stripchat_room_source()` und `resolve_xhamster_live_source()` prüfen die angebotenen PSCH-Keys der Master-Playlist und wählen priorisiert bereits bekannte/entschlüsselbare Keys aus `load_mouflon_keys()`.
  - Erkennung von Private-Shows, CPA-Advert-Traps und Offline-Status.
- **Parallele Live-Lautheitsmessung ([`src/runtime/dl_cb.py`](../../src/runtime/dl_cb.py)):**
  - FFmpeg führt die EBU R128 Lautheitsmessung parallel während der Aufnahme über einen Null-Ausgang (`-af loudnorm=... -f null -`) mit.
  - Der zeit- und CPU-intensive Festplatten-Scan nach Stream-Ende entfällt; Streams $\ge -20\text{ LUFS}$ finalisieren sofort in 0,0s.
- **Player-Card Reconnect-Aktion ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Neues Aktionsmenü-Item **„Neu verbinden“** löst den Stream im Hintergrund frisch auf und verbindet den Player nahtlos neu, ohne die Card zu schließen oder PlayerGrid neu zu starten.
  - Behebung des UI-Freezes beim Abspielen wachsender lokaler Dateien (Readiness-Schwelle und Vermeidung von unnötigem `video.playlist`-Spam).
- **Test-Suite Ausbau (+16 Tests auf 198 Tests, 100% ALL PASS):**
  - Neue Testsuite `tests/runtime/test_mouflon.py` (6 Tests).
  - Alle 198 Unit-Tests sowie `verify_player_grid.py` laufen 100% grün durch.

## 2026-10-08 (Agenten & Skills System, Test-Expansion auf 182 Tests & Code-Hygiene)

- **Agenten- & Skills-System ([`.agents/skills/`](../../.agents/skills/)):**
  - Vollständige Integration von 10 spezialisierten Antigravity/Copilot-Skills unter `.agents/skills/` (`code-review`, `test-specialist`, `debug`, `janitor`, `regression-investigator`, `implementation-planner`, `project-documenter`, `test-audit`, `run-headless-checks`, `flet-api-check`).
  - Etablierung des standardisierten 5-Phasen-Leitfadens [`docs/active/RUNBOOK_REVIEW_AND_TESTING.md`](RUNBOOK_REVIEW_AND_TESTING.md) für statische Reviews, Test-Audits und Release-Freigaben.
  - Synchronisation mit [`.github/copilot-instructions.md`](../../.github/copilot-instructions.md) zur nahtlosen Kooperation zwischen Antigravity und VS Code / GitHub Copilot.
- **Janitor-Lauf & Code-Hygiene:**
  - Bereinigung ungenutzter Imports in `src/player/player_state_mixin.py` (`shutil`), `src/runtime/video_dl/extractor.py` (`sys`) und `src/roomcards/web_api.py` (`ACTIVE_PLAYERS_FILE`).
  - Bestätigung der 100%igen Settings-Integrität (30/30 Schlüssel identisch zwischen `DEFAULT_APP_SETTINGS` und `normalize_app_settings()`).
  - Reines statisches Code-Review ohne Test-Overhead bestätigte saubere MRO, non-blocking Event-Handler und einheitliche deutsche UI-Texte.
- **Test-Specialist Expansion (+45 Tests auf 182 Tests, 100% PASS):**
  - `tests/player/test_keyboard_hover_controls.py`: Volle Testabdeckung für alle Tastaturkürzel (`Strg+O`, `Strg+L`, `Strg+,`, Zifferntasten `1`–`8` für Spalten, `D` für Downloadpanel, `F`/`F11` für Vollbild, `Escape` für Dialoge) und Master-Lautstärke-Grenzwerte.
  - `tests/roomcards/test_active_players_event_sync.py`: Resilienz-Tests für fehlende, korrumpierte oder leere `data/.active_players.json`-Dateien.
  - `tests/runtime/test_settings_additional.py`: Neue Testsuite für Normalisierung und Clamping von `ui_scale` (1.0–2.0), `min_stream_height` (720, 1080, 1440, Fallbacks) und `default_player_muted`.
  - Testsuite wuchs von 137 auf **182 Tests** (100% grün, 0 Fehler). Produktivcode unter `src/` blieb strikt unberührt.

## 2026-10-08 (Flet-Roomcards Entfernung & Archivierung ungenutzter Stubs)

- **Vollständige Ablösung der Flet-Roomcards durch Web-UI:**
  - Die veralteten Flet-basierten Roomcards-Module (`src/roomcards/browser.py`, `src/roomcards/browser_actions.py`, `src/ui/browser_render.py`) wurden per `git mv` nach `alt/unused_src_20261008/` archiviert.
  - `--roomcards-only` startet nun direkt und ohne Flet-Umweg die leichtgewichtige Web-UI via `launch_roomcards_web()`.
  - Der historische, ungenutzte Flet-Dialog `open_roomcards_dialog()` wurde aus `player_dialogs_mixin.py` entfernt; Menü und Shortcuts öffnen standardmäßig die Web-UI.
- **Archivierung ungenutzter Stubs (`# Wird aktuell nicht genutzt`):**
  - Alle 16 historischen, toten Funktions- und Klassen-Stubs in `src/` wurden in `alt/unused_src_20261008/unused_stubs.py` gesichert und aus dem aktiven Code entfernt (darunter `RoomPlaybackManager`, `RoomcardsState`, `download_jobs.py`, `_load_playlist_text_async`, `save_source_history`, `remember_source`, `build_range_headers_for_chunks`, `detect_drm_in_hls`, `on_live_mode_dropdown_change`, `on_download_tab_change_legacy`, `play_active_downloads`, `_move_path_with_retries`).
  - `src/player/download_jobs.py` wurde vollständig nach `alt/unused_src_20261008/player/download_jobs.py` verschoben, da alle Funktionen ungenutzt waren; die Konstante `VIDEO_SUFFIXES` wurde lokal in `player_download_mixin.py` überführt.
  - Die verbleibenden Konstanten und Keyword-Filter für die Web-API und Datenbeschaffung verbleiben schlank und isoliert in `src/roomcards/roomcards_state.py`.
- **Test-Verifikation:**
  - `tests/verify_player_grid.py` von veralteten `RoomcardsBrowser`-Flet-Mocks bereinigt (100% ALL PASS).
  - 137 automatisierte Pytest-Tests grün (100% PASS).
  - Flet-API-Kompatibilität (`check_flet_api.py`) und Code-Qualität (`test_source_quality.py`) zu 100% bestätigt.

## 2026-10-08 (Schritt 12: Non-blocking UI-Thread Audit & Tool-Bündelung)

- **Non-blocking UI-Thread Verifikation (FA-QS-05):**
  Statisches AST-Audit aller UI-Dateien unter `src/ui/` und Laufzeitprüfungen in `tests/ui/test_nonblocking_ui_handlers.py` stellen sicher, dass Event-Handler niemals den Flet-Hauptthread blockieren (kein ungeschütztes `.wait()`, kein synchrones `time.sleep()`, keine blockierenden Subprozesse).
- **Windows-Verpackung & Tool-Bündelung (FA-QS-06):**
  `PlayerGrid.spec` und `build_player_exe.ps1` wurden portabel gehärtet (dynamische Pfade, Bündelung von `flask`, `curl_cffi`, `ffmpeg`, `yt-dlp` und Roomcards-Web-Assets). Testabdeckung für Tool-Binary- und Pfad-Auflösung via `tests/runtime/test_bundled_tools.py`.
- **Testbasis:** Pytest-Basis auf **137 automatisierte Tests** (100% ALL PASS) erweitert.

## 2026-10-08 (Preview-Streamer Optimierung, Reaktivierung Close-Dialog & Windows-Härtung)

- **Sammel-Dialog „Aktive Aufnahmen“ beim Schließen (FA-DL-16):**
  In `player_window_mixin.py` wurde `_prompt_close_with_active_recordings()` reaktiviert. Beim Versuch, das Fenster mit unentschiedenen aktiven Aufnahmen zu schließen, erscheint ein dreistufiger Auswahldialog:
  1. *Alle behalten* (Aufnahmen werden gestoppt, Dateien verbleiben auf Platte),
  2. *Alle verwerfen* (Aufnahmen werden gestoppt, Videodateien und Segmente werden unwiderruflich physikalisch gelöscht),
  3. *Individuell entscheiden* (Schließen wird abgebrochen, sodass der Nutzer die Aufnahmen einzeln über das Grid beenden und entscheiden kann).
  Bereits explizit bestätigte Aufnahmen (`auto_keep_confirmed=True`) werden stillschweigend behalten, ohne den Schließvorgang unnötig zu blockieren.
- **Soft-Close & Non-blocking Shutdown:**
  Beim Schließen des Fensters blendet `_finish_closing_window()` das UI sofort aus (`window.visible = False`), sodass der Nutzer nicht auf das Beenden von Hintergrundprozessen warten muss. Das Stoppen der Downloads und Terminieren der Prozessbäume (`_stop_running_downloads`, `_terminate_process_tree`) wird asynchron via `asyncio.to_thread` im Hintergrund abgewickelt, ohne den Flet-UI-Loop zu blockieren.
- **Preview-Streamer Guard & Identitätsprüfung (B2):**
  In `src/roomcards/web_api.py` und `preview_stream.py` wurde `PreviewStreamerGuard` mit einer exakten Objektidentitätsprüfung gehärtet (`release(streamer)`). Ein auslaufender/abgebrochener HTTP-Request kann nicht mehr versehentlich einen soeben neu gestarteten Preview-Streamer stoppen.
- **Flüssigere Vorschau & fMP4-Video-Endpunkt:**
  - Standard-FPS der MJPEG-Vorschau von 2.0 auf 15.0 FPS erhöht (geklammert auf 1.0–30.0 FPS via `settings.py`).
  - Neue Varianten-Auswahl `pick_preview_variant()` wählt aus HLS-Master-Playlists bevorzugt 480p (oder nächstkleinere Auflösung), um CPU/Netzwerk bei Web-UI-Vorschauen massiv zu entlasten.
  - Neuer direkter H.264/fMP4-Video-Stream-Endpunkt `/preview-video/<room_id>` mit `Mp4CopyStreamer` (Re-Muxing ohne Transkodierung) und automatischem Fallback auf MJPEG.
- **Settings-Integrität für `roomcard_preview_fps` (B3):**
  `roomcard_preview_fps` wurde verbindlich in `DEFAULT_APP_SETTINGS` und `normalize_app_settings()` mit Typprüfung und Wertebereich (1.0–30.0) registriert. Testabdeckung via `tests/runtime/test_preview_fps_setting.py` (14 Tests).
- **Web-API & Server-Härtungen (B6, B7, B8, B9):**
  - Thread-sicheres Schreiben der `inbox.json` via Mutex und temporäre Atomic-Rename-Datei.
  - Standalone-Webserver (`web_server.py`) startet Flask explizit im Multi-Threading-Modus (`threaded=True`).
  - Port-Check unter Windows mit `SO_EXCLUSIVEADDRUSE`, um Port-Hijacking zu unterbinden.
  - LRU-Cache-Begrenzung des Raumlisten-Caches (`ROOMLIST_CACHE_MAX_ENTRIES = 8`).
- **Atomares Schreiben von `.active_players.json`:**
  `write_active_players()` in `src/runtime/settings.py` schreibt nun atomar über eine temporäre Datei mit `os.replace()`, wodurch Race Conditions und Sharing-Violations unter Windows mit dem lesenden Webserver-Subprozess ausgeschlossen sind.
- **Non-blocking `stop_download`:**
  In `player_download_mixin.py` wurde `_terminate_process_tree` in `stop_download` in einen Daemon-Thread entkoppelt. Das interaktive Schließen von Player-Karten oder Stoppen von Downloads blockiert den Flet-UI-Loop nicht mehr.
- **Bereinigte Imports & Windows-Detached-Flags (B10, B11):**
  - Ungenutzte Imports in `src/player/__main__.py` und `player_sources_mixin.py` bereinigt.
  - `open_source_in_separate_window()` startet Kind-Prozesse nun mit `DETACHED_PROCESS` und `CREATE_NEW_PROCESS_GROUP`.
- **Status von `trim_latest_recording`:**
  - Bleibt als Backend-Reservemethode in `player_download_mixin.py` bestehen. Gemäß `FUNKTIONALE_ANFORDERUNGEN.md` (FA-DL-21) bleibt die Trim-Funktion ein reines CLI-Tool und wird bewusst nicht in das Hauptmenü eingebunden.

## 2026-10-08 (Schritt 11: Ereignisbasierte Web-UI Aktivitäts-Synchronisation & PID-Crash-Schutz)

- **Ereignisbasierte Aktivitäts-Markierung (FA-RC-25):** Beim Starten oder Laden einer Player-Karte wird der Raum-Key atomar zusammen mit der aktuellen Prozess-ID `os.getpid()` in `data/.active_players.json` registriert (`_sync_active_players_file()` in `player_sources_mixin.py`).
- **Sofortige Schließen-Rückmeldung:** Beim Schließen eines Players (`remove_source`, `_remove_entry_from_layout`) oder beim geordneten Beenden (`stop_all`) wird der Raum sofort atomar aus `.active_players.json` entfernt.
- **Stilllegung der 1s-Heartbeat-Pumpschleife:** Die periodische 1-Sekunden-Festplatten-Schreibschleife `touch_main_app_heartbeat` in `_download_refresh_loop` (`player_download_mixin.py`) wurde vollständig entfernt; Festplattenzugriffe erfolgen rein ereignisbasiert.
- **Web-API Crash-Schutz mit PID-Prüfung:** `web_api.py` und `browser_actions.py` prüfen via `psutil.pid_exists(app_pid)`, ob die Haupt-App noch läuft. Bei einem App-Crash oder erzwungenem Beenden liefert die API sofort eine leere Liste, wodurch der Tab „Aktivität“ und der Schutz gegen Doppelstarts (`LIVE IM PLAYER`) absolut zustandskonsistent bleiben.
- **Testabdeckung:** `tests/roomcards/test_active_players_event_sync.py` (2 Unit-Tests), Pytest-Basis auf **117 Tests** erhöht (100% ALL PASS).

## 2026-10-08 (Schritt 10: Strikte 2K/1080p Auflösungsprüfung)

- **Strikte Auflösungsbeschränkung (FA-PL-12c, FA-DL-24):** Downloads und Live-Streams werden ausschließlich in 2K (1440p) oder 1080p geladen. Der veraltete Fallback auf sub-1080p Auflösungen wurde aus `dl_cb.py` und `room_playback.py` entfernt.
- **Klare deutsche Fehlermeldung:** Ist weder 1440p noch 1080p verfügbar, bricht der Start/Download mit der verständlichen Meldung *„Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt.“* ab.

## 2026-10-08 (Schritt 9: Tastenkürzel & proportionale Master-Lautstärke)

- **Tastenkürzel `R` öffnet Web-UI (FA-TK-03):** Tastendruck `R` im Player ruft nun standardmäßig `open_roomcards_web()` auf.
- **Sicheres Schließen per `Strg+W` (FA-TK-04):** `Strg+W` schließt den aktuell gehoverten Player bzw. den letzten Player über `remove_source(id)` inklusive sequentiellem Aufrücken, Schrumpfen und Speicher-/Lösch-Abfrage bei aktiven Aufnahmen.
- **Hover- vs. Global-Steuerung für Ton und Wiedergabe (FA-TK-05):** `M` und `Leertaste` wirken vorrangig auf den Player unter dem Mauszeiger; `Umschalt+M` und `Umschalt+Leertaste` steuern immer global alle Player.
- **Proportionale Master-Lautstärke & Persistenz (FA-PL-25):** Der Master-Lautstärkeregler skaliert die Lautstärke aller Player proportional ($V_{\text{effective}} = \frac{V_{\text{player}} \cdot V_{\text{master}}}{100}$), ohne individuelle Karteneinstellungen zu überschreiben. `master_volume` ist in den App-Settings persistiert.
- **Sauberer App-Start ohne Wiederherstellungs-Popup (FA-PL-09):** Die automatische Popup-Abfrage zur Wiederherstellung alter Sitzungen/Downloads beim App-Start wurde entfernt. PlayerGrid startet sauber und leer ohne ungefragte Re-Downloads oder Ghost-Streams.
- **Testabdeckung:** `tests/player/test_keyboard_hover_controls.py` (5 neue Unit-Tests), Pytest-Basis auf **115 Tests** erhöht (100% PASS).

## 2026-10-08 (Testsuite-Modularisierung, Doku-Synchronisation & Runtime-Vervollständigung)

- **Modularisierung der Testsuite (`tests/` analog zu `src/`):** Strukturierung der 110 Pytest-Tests in die Teilbereiche `tests/player/`, `tests/roomcards/`, `tests/runtime/` und `tests/ui/`. E2E-Web-API-Tests wurden in `tests/roomcards/test_web_api_e2e.py` integriert; globale Meta- und Integritätsprüfungen verbleiben im Root (`test_source_quality.py`, `test_verification_trace.py`).
- **Index & Doku für Testsuiten:** Erstellung von `tests/INDEX.md` und detaillierten `README.md`-Dokumenten für alle 4 Test-Unterordner zur schnellen Navigation und gezielten Modulausführung.
- **Vervollständigung der Runtime-Dokumentation:** Aufnahme der bisher fehlenden Module (`browser.py`, `media_state.py`, `video_converter.py`, `video_trim.py`) in `src/README.md`, `src/CLAUDE.md` und `docs/reference/FILE_STRUCTURE.md`.
- **Bereinigung historischer Pfadverweise:** Synchronisation aller Archiv- und Dokumentpfade über `docs/INDEX.md`, `README.md` und `src/README.md`.

## 2026-10-08 (Soll-Spezifikation, Entwicklungsplan, Prozess-Kill, Grid-Fixes, Web-UI & Test-Audit)

- **Konsolidierte Funktionsanforderungen:** Erstellung von `docs/active/FUNKTIONALE_ANFORDERUNGEN.md` als interaktive Ziel-Spezifikation mit Markdown-Checkboxen (`- [x]` / `- [ ]`) für alle Anforderungs-Klassen (`FA-*`).
- **Entwicklungsplan (Schritte 0–8):** Erstellung von `docs/active/UMSETZUNGSPLAN.md` zur geordneten Behebung der identifizierten Laufzeitprobleme (`P1` bis `P7`, `T1` bis `T9`).
- **Geklärtes Schließverhalten & Sequentieller Links-Shift (FA-PL-04/05/06/17/26 / P2):** Schließen einer Playerkarte führt zum sequentiellen Aufrücken nachfolgender Karten ohne Video-Restart der verbleibenden Slots. Das Grid schrumpft dynamisch (`target_slots = max(1, current - 1)`). Dialogabfrage verbindlich mit *„Speichern“* und *„Löschen“*; bei Klick auf *„Löschen“* wird die Videodatei (`.mkv`, `.part*`) unwiderruflich physikalisch gelöscht.
- **Duplikat-Schutz für Recorder (FA-DL-08 / P4):** Canonical Room-Key Schutz (`_find_active_download`) normalisiert HLS- und Raum-URLs (`chaturbate:room`, URL-Pfade). Verhindert Mehrfach-Recorder für denselben Raum.
- **Zweistufiges Beenden von Prozessbäumen (FA-DL-09 / P1):** Beenden der Anwendung schließt lückenlos alle `ffmpeg`-, `yt-dlp`- und `--run-recorder`-Prozessbäume via zweistufiger Kaskade: Sanftes Stoppen (`q\n` an stdin) mit Timeout -> harter Fallback (`taskkill /PID <pid> /T /F`). In `dl_cb.py` wird der `ffmpeg`-Unterprozess bei Unterbrechungen zuverlässig terminiert.
- **Metadaten-Finalisierung bei Abschluss (FA-DL-18b):** Automatische Ermittlung und Persistierung von `size_bytes`, `duration_seconds` (via `ffprobe`) und `ended_at` in den `completed_downloads`.
- **Downloadpanel Fehlerisolation (FA-DL-07 / P3):** Sub-Operationen in `_download_refresh_loop` (`_sync_recorder_jobs_from_files`, `_update_download_metrics_loop`, `_check_download_queue`, `_sync_download_panel_metrics_ui`) werden einzeln per `try/except` gekapselt und geloggt, um Hänger der UI-Schleife auszuschließen.
- **Aufhebung der Warteschlangenbegrenzung (FA-DL-11 / FA-DL-23 / P7):** Deaktivierung des `MAX_CONCURRENT_DOWNLOADS = 3` Limits; `_check_download_queue` leert die Warteschlange ohne künstliche Drosselung für unbegrenzt parallele Downloads.
- **Web-UI Optimierungen (FA-RC-18/21/27 / P5, P6):** 300 ms Debounce auf `saveWindowSize` in `app.js` (Unterdrückung fehlerhafter Sub-800x600 Payloads) verhindert HTTP 400 Fehler. Serverseitige HTML-Tag-Bereinigung (`strip_html`) für Streamer-Subjects und Topics in `roomlist_client.py`.
- **Test-Audit & Testqualität (FA-QS-11 / T1–T9):** Beseitigung von Tautologien (`test_player_grid_multi_stream.py`), Härtung von Preview-Status-Assertions (`test_rcw4_web_api_preview.py`), Beseitigung von Windows-spezifischen `tasklist`-Encodingproblemen (`test_terminate_process_tree.py`) und Aktualisierung der Testbasis auf **107 Pytest-Tests**, **56 Flet-API-Prüfungen**, **55 Verifier-Prüfungen** und **13 Playwright-Tests** (100% ALL PASS).
- **Fortschrittsbalken-Fix & Kontinuierliches Polling (FA-PL-27 / P10):** In `player_render_mixin.py` wurde der initiale Fortschrittsslider-Wert auf 0 % gesetzt (`value=0`, farblos/leer). Die periodische Abfrageschleife (`_snapshot_player_runtime_states()` in `_download_refresh_loop`) pollt kontinuierlich Position (`video.get_current_position()`) und Dauer (`video.get_duration()` mit `probe_duration` Fallback). Der rote Balken (`active_color = RED_500`) wandert synchron mit der abgespielten Zeit von links nach rechts, während die Zeitangabe (`MM:SS / MM:SS (Ende HH:MM)`) pro Tick aktualisiert wird.
- **Konsolidierung & Archivierung aktiver Dokumente (P8):** Bereinigung von `docs/active/` auf 5 Kern-Dokumente (`README.md`, `FUNKTIONALE_ANFORDERUNGEN.md`, `UMSETZUNGSPLAN.md`, `TODO.md`, `RECENT_CHANGES.md`). Redundante temporäre Audit-Dateien wurden geordnet nach `docs/archive/bugs_audit_20261008/` verschoben.


---

> Ältere Einträge (Juli bis September 2026) wurden archiviert in [docs/archive/RECENT_CHANGES_archive_202607_202609.md](../archive/RECENT_CHANGES_archive_202607_202609.md).


---

## 2026-09-28 (Unterer Videobalken, Play/Pause-Sync, Roomcard-Thumbnail Hover & Tag-Cleanups)

- **Videoleiste Fortschrittsbalken & Zeitanzeigen:** `src/ui/player_render_mixin.py` (`_update_player_card_progress_ui`) verweist nun auf `_ensure_entry_player_state()` anstelle einer nicht existierenden `_coerce_player_control_state()` Methode. Fortschrittsslider, vergangene Abspieldauer, Gesamtlänge und Endzeit-Uhrzeit werden wieder pro Tick aktualisiert.
- **Automatischer Start neuer Streams (kein Direkt-Pausieren):** `src/ui/player_render_mixin.py` (`_on_player_video_ready`) löst beim Laden des Video-Controls für neue Streams mit `playing=True` explizit `video.play()` aus, um zuverlässigen Autoplay ohne Start-Pause-Zustand sicherzustellen.
- **Play/Pause Icon-Synchronisation:** In `src/ui/player_render_mixin.py` wurde `_sync_player_play_pause_icon()` implementiert und in `_toggle_player_play_pause()`, `_update_player_card_progress_ui()` und `_refresh_player_detail_entry()` integriert. Das Button-Icon schaltet nun korrekt zwischen `▶` (Abspielen) und `❚❚` (Pause) um.
- **Entfernung doppelter Dateinamen/Usernames:** Aus der unteren Videoleiste in `_build_player_card()` wurde die doppelte Namensanzeige entfernt. Der Dateiname/Username verbleibt übersichtlich in der oberen Videoleiste.
- **Roomcard Thumbnail-Hover-Vorschau (Desktop GUI & Web-UI):**
  - **Flet GUI (`src/roomcards/browser.py`):** `_on_card_hover` löst Webseiten-URLs vor der Übergabe an `JpegStreamer` im Hintergrund-Thread per `resolve_room_playback_source()` zur `.m3u8`-Playlist auf (`ffmpeg`-Fehler behoben). Beim Verlassen des Hovers wird das Original-Thumbnail `src` wiederhergestellt und `src_base64 = None` zurückgesetzt.
  - **Web UI (`src/roomcards/web_api.py`):** `/preview/<room_id>` prüft nicht mehr strikt auf Favoriten status. Das Thumbnail-Hover-Preview funktioniert nun für alle aktiven Roomcards.
- **Tag-Cleanups:** Rohe HTML-Links (`<a href="...">`) in Roomcards werden durch `clean_tag()` sauber als Klartext-Tags gerendert.

## 2026-09-26 (Chaturbate Edge HLS Audio, Segmentierte Metriken, Widget-Keys & Dialog-Fixes)

- **Chaturbate Stream-Audio via Edge HLS API:** In `src/player/room_playback.py`
  wird die Token-basierte Master Playlist (`llhls.m3u8`) über Chaturbates Edge-API (`/get_edge_hls_url_ajax/`)
  abgerufen, anstatt Sub-Playlists via `yt-dlp -g` aufzulösen. Dadurch sind Video- und Audio-Spuren (AAC)
  synchron in einem Stream enthalten. Streams starten stumm, Entstummen und Lautstärkeregler funktionieren sofort.
- **Downloadpanel-Metriken für `.part*`-Aufnahme-Segmente:** `src/player/player_download_mixin.py` aggregiert
  nun während laufender Aufnahmen dynamisch alle temporären `.part1.mkv`, `.part2.mkv` etc. Segmentdateien.
  Dadurch werden Geladen-Größe, Datenrate und Header-Summen im Downloadpanel exakt berechnet.
- **Verhinderung von Video-Neustarts bei Grid-Aufrücken:** `src/ui/player_render_mixin.py` weist den Card-Containers
  eindeutige `key=f"player-card-{entry_id}"` zu. Beim Entfernen einzelner Spielerkarten aus dem Grid
  bleiben verbleibende Karten und deren native Flutter Video-Instanzen unberührt und laufen ohne Neustart weiter.
- **Bestätigungsdialog „Aufnahme behalten?“:** `src/player/player_state_mixin.py` und `src/player/player_sources_mixin.py`
  stellen sicher, dass beim Schließen einer Aufnahme-Karte zuverlässig der Dialog („Aufnahme behalten? Ja/Nein“)
  aufgerufen wird (entfällt nur, wenn „Aufnahme am Ende behalten“ bereits gedrückt wurde). Bei Option „Nein“ werden
  alle temporären Segmentdateien gelöscht.
- **Saubere Menü-Konsolidierung (Datei vs. Aufnahmen):** `src/ui/player_render_mixin.py` trennt nun strikt zwischen lokalen Datei-Aktionen im Menü „Datei“ („Datei öffnen“, „Dateipfad eingeben“, „Dateiverlauf“, Player-Steuerung) und Stream-/Aufnahme-Aktionen im Menü „Aufnahmen“ („URL eingeben“, „URL-Verlauf“, „Mehrere Quellen“, gespeicherte Aufnahmen).
- **Direktes Entstummen & Lautstärkeregelung (ohne Async-Fades):** `src/ui/player_render_mixin.py` und `src/player/player_state_mixin.py` setzen `video.muted` und `video.volume` analog zur früher funktionierenden `player_grid.py` sofort und direkt auf der `fv.Video`-Instanz. Asynchrone Fade-Schleifen (`asyncio.sleep`), welche zu Event-Queue Races in Flet / `media_kit` führten, wurden entfernt.
- **Automatische Player-Anbindung an laufende Aufnahme-Segmente:** In `src/player/player_sources_mixin.py` (`_refresh_growing_file_players`) verbindet sich die Playerkarte beim Start einer Live-Aufnahme automatisch mit der lokal entstehenden Segmentdatei (z.B. `.part1.mkv`). Dadurch startet die Wiedergabe unverzüglich und mit 100% synchronem Ton direkt von der Festplatte, ohne Netzwerk-/Token-Konflikte.
- **HLS Master Playlist Erhalt für synchrone Tonspur:** In `src/player/player_sources_mixin.py` (`_resolve_hls_master_playlist`) wurde behoben, dass HLS Master-Playlists mit separaten Audio-Tracks (`#EXT-X-MEDIA:TYPE=AUDIO`) fälschlicherweise auf reine Video-Sub-Playlists reduziert wurden. Die vollständige Master-Playlist bleibt nun erhalten, sodass Flet / `media_kit` Video und Audio synchron abspielen.

## 2026-09-26 (Stream-Audio, Download-Warteschlange, Menü-Streamlining, Web-UI & Typ-Fixes)

- **Ton bei Chaturbate/Stream-Wiedergabe:** In `src/player/room_playback.py`
  Format-Selektor von `bestvideo+bestaudio` auf kombinierte Formate
  (`best[...]/b[...]`) umgestellt. `bestvideo+bestaudio` lieferte bei `yt-dlp -g`
  zwei getrennte Video- und Audio-URLs, wodurch Flet nur das Video ohne Ton
  abspielte. Streams starten weiterhin standardmäßig stumm, lassen sich nun
  aber problemlos unmuten.
- **Download-Warteschlange entfernt:** Die künstliche Beschränkung
  `MAX_CONCURRENT_DOWNLOADS = 3` in `src/player/player_download_mixin.py`
  wurde entfernt. Alle Downloads und automatischen Stream-Aufnahmen starten
  sofort parallel.
- **Downloadpanel-Metriken geglättet:** Geschwindigkeitssprünge durch Moving
  Average geglättet, Dateigrößenanzeige und Statusmeldungen („Wartet“, „Läuft“,
  „Fertig“, „Gestoppt“, „Fehler“) präzise synchronisiert.
- **Player-Menü aufgeräumt:** Redundante Einträge („Stumm umschalten“ und
  „Aufnahme jetzt behalten“) aus dem `...`-Aktionsmenü der Playerkarten
  entfernt, da beide bereits als direkte Buttons existieren.
- **Verläufe getrennt & Menü-Konsistenz:** „URL-Verlauf“ und „Dateiverlauf“
  sind nun zwei separate Menüpunkte mit getrennten Dialogen in
  `player_dialogs_mixin.py`. „Aufnahme -> URL eingeben“ und „Datei -> URL eingeben“
  starten konsistent denselben Flow mit DVR-Aufnahme.
- **Wiedergabestabilität bei Grid-Aufrücken & Growing Files:**
  `player_sources_mixin.py` und `player_state_mixin.py` sichern die
  Abspielposition von verbleibenden Spielern beim Nachrücken zuverlässig
  (kein Zurückspringen auf Position 0). Das zyklische Neuladen der Playlist
  bei wachsenden Aufnahmedateien wurde unterbunden.
- **Web-UI Roomcards & Tags:**
  - Reiter „Derzeit abgespielt“ zeigt nun unabhängig von Filtern oder Tags alle
    aktuell im Player aktiven Räume an.
  - Rohe HTML-Tags (`<a href="/tag/foo/">`) werden über `clean_tag()` in
    `src/roomcards/roomlist_client.py` und im Frontend bereinigt; AND/OR-
    Tag-Filterung korrigiert.
  - Hover-Vorschau in Web-UI entkoppelt (setzt/entfernt `src` sauber, verhindert
    Event-Bouncing) und für alle Roomcards nutzbar gemacht.
- **Pylance-Typisierungsfixes & Code-Bereinigung:**
  - `player_grid.py`: Master-Volume Typkonvertierung (`float`) und
    Checkbox-Invarianz behoben.
  - `player_state_mixin.py`: Dreifache, widersprüchliche `TYPE_CHECKING`-Blöcke
    zu einer konsistenten Deklaration konsolidiert (alle 28 Fehler behoben).

## 2026-09-21 (Medientyp-Gaps für Bildmodus und Streamende)

- `src/runtime/media_state.py` modelliert die expliziten Medientypen
  `video`, `image` und `none`. Ein Wechsel von Video zu Bild öffnet ein
  protokollierbares Gap; die Rückkehr zu Video oder der Wechsel zu `none`
  schließt es mit einem eindeutigen Endzustand.
- `PlayerStateMixin` übernimmt nur explizite Adapter-Signale (`media_type`,
  `is_jpeg`, `is_offline`). Ein unverändertes Videobild oder ein pausierter
  Tab wird dadurch nicht fälschlich als Bildmodus gewertet.
- Die Gap-Daten bleiben am `stream_status` des Entries und können später von
  einer Trim-Routine verwendet werden. Die Aufnahme wird durch diese
  Zustandsänderung nicht automatisch gelöscht oder beendet.
- Die Playerkarte enthält dafür ein separates Bild-Element. Bei `image` wird
  der Video-Control ausgeblendet und das Bild eingeblendet; bei `video` wird
  der Video-Control wieder sichtbar, bei `none` bleiben beide Medienpfade
  verborgen.
- `tests/test_media_state.py` prüft Bildintervalle, Streamende,
  Normalisierung unbekannter Medientypen und den expliziten Adaptervertrag.

## 2026-09-21 (Verifikationsroutine gegen Schein-Tests verschärft)

- `tests/verify_player_grid.py` prüft den vollständigen playback-only-Pfad:
  Link-Eingabe, yt-dlp-Auflösung, Original-/Medienquelle im Entry,
  unterdrückte Auto-Aufnahme und fehlender Download-Button.
- `tests/run_headless_checks.ps1` verwendet pro Lauf ein isoliertes temporäres
  Verzeichnis. Rechteprobleme eines alten Temp-Ordners können dadurch nicht
  mehr als Produktfehler erscheinen oder die Suite unbrauchbar machen.
- `docs/archive/REVIEW_PROMPT_STRICT.md` definiert Red-before-Green,
  End-to-End-Grenzen, sichtbare UI-Endzustände, exakte Prozessargumente und
  die Pflicht, nicht ausführbare Plattformgrenzen als offen zu markieren.
- Der kanonische Lauf besteht aktuell aus pytest (83 Tests), Flet-API-Check,
  PlayerGrid-Headless-Checks und Playwright-Web-UI-Checks. Der Gesamtlauf
  endete mit `ALL HEADLESS CHECKS PASS`.

## 2026-09-21 (Playback-only für Pornhub, phncdn und xHamster)

- Der vorhandene Menüpfad **„Link einfügen“** löst Pornhub-, phncdn- und
  xHamster-URLs jetzt über `yt-dlp -g` zu einer abspielbaren Medien-URL auf.
  Der erste Versuch nutzt `--impersonate chrome`; bei fehlendem oder
  fehlschlagendem curl-cffi erfolgt automatisch ein normaler yt-dlp-Versuch.
- Der Resolver verwendet einen Chrome-User-Agent und einen dynamischen
  Referer (für Pornhub/phncdn stets `https://pornhub.com`, sonst die
  Quell-Origin). Diese Header werden anschließend auch an `flet_video`
  weitergereicht; sie gehen damit nicht beim Übergang von yt-dlp zum Player
  verloren.
- Diese Anbieter sind bewusst **Playback-only**: Kein Download-Knopf und keine
  automatische Aufnahme. Eine Titelabfrage ist nicht nötig, weil dabei keine
  Datei angelegt wird.
- Die frühere Ubuntu-/Bash-Referenz liegt nun unter
  `alt/unused_src_20260921/docs/cbxh.sh`. Ihre Archivbegründung und die
  Zuordnung zum aktiven Code stehen in
  `alt/unused_src_20260921/README.md`.
- `tests/verify_player_grid.py` enthält Regressionstests für die Pornhub-
  Auflösung, den Chrome-Fallback und die an das Video-Widget übergebenen
  Header.

## 2026-09-07 (xHamster-Live-URLs)

- Einzelne xHamster-Live-URLs werden jetzt wie direkte Chaturbate-Room-URLs
  erkannt und beim Einfügen dynamisch zur aktuellen HLS-Master-Playlist
  aufgelöst. Unterstützt werden die neutrale Domain
  `https://xhamsterlive.com/<name>` sowie lokalisierte Subdomains wie
  `https://de.xhamsterlive.com/<name>`.
- Die Auflösung übernimmt kurzlebige Playlist-Parameter aus der Room-Seite;
  feste CDN-/Session-URLs werden nicht im Code hinterlegt. Wiedergabe sowie
  Download/Aufnahme verwenden anschließend die bestehenden HLS-/ffmpeg-Pfade.
- `tests/test_xhamster_live.py` prüft URL-Erkennung, Downloadstrategie,
  eingebettete Master-Playlist und Referer/User-Agent.
- Eine vollständige xHamster-Roomcards-Liste wurde bewusst nicht umgesetzt:
  Roomcards bleibt vorerst Chaturbate-basiert. xHamster-Live wird nur beim
  direkten Einfügen einer URL unterstützt.

## 2026-09-07 (Dokumentation, Review und Docstrings)

- `build_player_exe.ps1` nimmt `src/roomcards/web/` jetzt explizit als
  PyInstaller-Datenverzeichnis auf. Ohne diesen Eintrag wären HTML, CSS und
  JavaScript im `--onefile`-Build nicht zuverlässig verfügbar.
- `docs/INDEX.md`, `README.md`, `src/README.md`, `FILE_STRUCTURE.md` und
  `DOCSTRING_CONVENTION.md` auf den aktuellen Stand synchronisiert.
- Abgeschlossene Review-Dateien nach `docs/archive/reviews/` verschoben;
  der Review-Stand wurde um die aktuelle Coverage- und Verifikationsprüfung
  ergänzt.
- AST-Prüfung über den gesamten `src/`-Baum: 620 Funktionen in 46 Dateien,
  zuvor fehlender Docstring bei `src/runtime/dl_cb.py::_safe_num()` ergänzt.
- `tests/test_source_quality.py` schützt Docstring-Coverage und Settings-
  Normalisierung; `tests/run_headless_checks.ps1` bündelt den gesamten
  headless Prüflauf.
- Roomcards-Web-Tabs verwenden nach einem erfolgreichen „Alle“-Abruf die
  lokale Roomlist für Aktivität und Favoriten. Dadurch bleibt der Tab-Wechsel
  nicht mehr bei „Roomcards werden geladen…“ am externen API-Timeout hängen.
- Die Prüfungen wurden auf die gesamte aktive `src/`-Codebasis ausgeweitet:
  jedes Modul muss importierbar und syntaktisch kompilierbar sein.
- `verify_web_ui.py` prüft jetzt zusätzlich den echten Favoritenklick samt
  Persistenz/Favoriten-Tab und den sichtbaren „Ähnliche Rooms“-Zustand.
- (Korrektur 2026-10-08: Ein Player-Thumbnail-Test existiert nicht; die
  Playerkarten-Vorschau wurde verworfen.)
- `test_roomlist_contract.py` prüft Request-Parameter, Referer, Timeout und
  die echte Roomlist-Antwortstruktur. `verify_live_contract.py` ist der
  getrennte Netzwerk-Gate für die aktuell erreichbare Fremd-API.
- Offener Release-Schritt vorgemerkt: Nach erfolgreichem EXE-Gate wird die
  ausführliche `dl_cb`-Ausgabe für den Nutzerbetrieb reduziert. Diagnosewerte
  bleiben in einem begrenzten Support-Log verfügbar; Test-/Debug-Ausgaben
  werden nicht mehr in der normalen Download-Konsole ausgegeben.

## 2026-09-07 (Review-Protokoll gegen übersehene Regressionen verschärft)

- `REVIEW_PROMPT_20260818.md` verlangt jetzt eine eigene Prüfmatrix für jeden
  explizit gemeldeten Nutzerfehler. Ein grüner Testlauf gilt dafür nicht mehr
  als ausreichender Gegenbeweis.
- Parameter- und Zustandsfehler müssen semantisch vom UI-Eingang bis zur
  sichtbaren Wirkung verfolgt werden. Für `volume`/`muted` sind Zustands-
  Wahrheitstabelle, tatsächliche Widget-Argumente und Rebuild/Restore-Pfade
  verpflichtend.
- UI-/Worker-Reviews müssen die vollständige End-to-End-Kette prüfen und
  Linux-Sandbox-Ergebnisse klar von nicht verifizierten Windows-/Flet-/
  Audio-Annahmen trennen.

## 2026-09-07 (dl_cb-Audiobasis wiederhergestellt)

- `src/runtime/dl_cb.py` basiert wieder auf dem bewährten Stand `5d877f4`.
  Damit bleiben der getrennte Video-/Audio-HLS-Download, die AAC-Spur,
  Retry-/Fallback-Logik sowie Loudness-Messung und -Normalisierung erhalten.
- Die aktuelle PlayerGrid-Audiokorrektur bleibt davon getrennt: Der fehlende
  Ton im Grid wurde durch vertauschte `volume`-/`muted`-Parameter verursacht,
  nicht durch den Recorder.
- Die für den aktuellen Code benötigte strukturierte Fallback-, Freeze- und
  Silence-Protokollierung sowie der eigenständige `run_download_job()`-Einstieg
  wurden kompatibel ergänzt. Silence/Freeze bleiben standardmäßig deaktiviert;
  die Ereignisfunktionen dienen weiterhin nur der optionalen Diagnose.

## 2026-09-07 (Nachverifikation Auto-Aufnahme, Audio und Downloadpanel)

- Auto-Aufnahmen aus dem Player verwenden denselben registrierten Workerpfad
  wie der funktionierende Recorder-CLI-Aufruf (`--run-recorder`) und erhalten
  bereits beim Start einen festen `.mkv`-Ausgabepfad.
- Neue Playerkarten starten weiterhin stumm; beim Wiederaufbau werden
  gespeicherte Lautstärke und der gespeicherte Mute-Zustand korrekt angewendet.
  Der frühere verdrehte `volume`/`muted`-Ausdruck ist korrigiert und getestet.
- Der historische Live-Cache bleibt für eine mögliche spätere Nutzung im Code,
  ist aber an den betroffenen Stellen als **INAKTIV** markiert. Der aktive
  Produktpfad nimmt Live-Quellen direkt auf.
- Download-Historien speichern jetzt `kept`. Das Entfernen eines Eintrags aus
  dem Downloadpanel leert nur die Liste; die zugehörige Datei bleibt erhalten.
  Die separate Entscheidung „Löschen“ im Abschlussdialog einer Aufnahme
  entfernt weiterhin die Aufnahme selbst.
- Entscheidung für direkte Mediendateien: Sie werden nicht automatisch
  dupliziert, weil sie bereits fertige Dateien und keine Live-Quellen sind.
  Ein expliziter Download/Import bleibt möglich.
- Playerkarten bieten für erkennbare HTTP-Rooms jetzt einen Favoriten-Button
  und verwenden dafür die bereits vorhandene `roomcard_favorites`-Persistenz.
- Die Grid-Kartenhöhe wurde erhöht (`16:12` statt `16:10`), damit die zweite
  Statuszeile und die Lautstärkesteuerung nicht mehr abgeschnitten werden.
- Das vorbereitete DVR-Handoff ist jetzt direkt im Modul und in
  `docs/guides/DVR_HANDOFF.md` erklärt: `.part`-Datei, atomarer Rename,
  Heartbeat und sicheres Lesen durch den Player. Es bleibt bewusst Reserve
  und ist nicht Teil des aktiven Live-Aufnahmepfads.
- Die Roomcards-Web-UI wurde gegen die alte Paritätsliste nachgeprüft. Die
  dort noch als offen geführten Kernfunktionen (Favoriten, Tabs, ähnliche
  Rooms, Hover-Preview, Tag-Chips, Filterpersistenz, Auto-Refresh,
  Handoff/Feed-Overrides und Fehler-/Leertreffer-Anzeige) sind bereits
  vorhanden. Die Downloadordner-Auswahl bleibt bewusst im Haupt-App-Menü.

## 2026-08-19 (Docstrings)

### Alle Funktionen im src/-Ordner bekommen Docstrings

514 deutsche Docstrings automatisiert hinzugefügt zu allen Python-Funktionen
im `src/`-Ordner (36 Dateien). Generierung basiert auf Funktionsnamen-Patterns:

- `refresh_*` → "Aktualisiert ..."
- `load_*` → "Lädt ..."
- `on_*` → "Event Handler für ..."
- etc.

Alle bestehenden manuellen Docstrings bleiben unverändert. Implementierung mit
libcst für korrektes AST-Parsing. PR #98, gemergt in main.

Dokumentation aktualisiert: TODO.md, FILE_STRUCTURE.md, neue
DOCSTRING_CONVENTION.md, README.md ergänzt.

## 2026-08-18 (Nachtrag 2)

### Roomcards-Web-UI war nicht lauffähig

Beim Angleichen an `roomcards_design.png` kamen zwei Fehler ans Licht, die
nichts mit dem Design zu tun hatten. Beide stammen aus Commit `d4816b5`
(RCW4 0.1, 2026-07) und standen seither unbemerkt im Code:

1. `web_server.py` rief `app.send_file(...)` auf. `send_file` ist eine Funktion
   aus `flask`, keine Methode am App-Objekt — die Startseite endete in einem
   `AttributeError`.
2. `Flask(__name__)` setzt den Standard-Statikordner auf `src/roomcards/static`.
   Dieses Verzeichnis gibt es nicht; die Assets liegen in
   `src/roomcards/web/static`. `/static/style.css` und `/static/app.js`
   lieferten dauerhaft **404** — die Seite hatte weder Gestaltung noch Logik.

Beides behoben, zwei Regressionstests ergänzt. Die bestehenden Tests hatten es
nicht bemerkt, weil sie ausschließlich API-Endpunkte prüfen und nie die
Auslieferung — derselbe Fehlertyp wie beim Download-Pfad am selben Tag: der
Test war grün, weil er neben der Sache maß.

### Web-UI an den Entwurf angeglichen

Werkzeugleiste mit segmentierten Schaltflächen und beschrifteten Auswahlfeldern
(Tag-Modus, Bild, Limit), Status rechtsbündig, Suchzeile mit vorangestellter
Beschriftung, Tag-Chips als Pillen, vier große Registerkarten. Karten zeigen
jetzt LIVE-Kennzeichen, Zuschauerzahl im Bild und eine Metazeile
„Zuschauer · Ort"; der Stern liegt als Überlagerung im Bild. Die neue
Limit-Auswahl ist an die Anfrage gebunden — vorher stand dort fest `limit: 90`.

Der Entwurf war ursprünglich für die **Flet**-Oberfläche gedacht und dort längst
umgesetzt; die Web-UI hatte ihn nie erhalten. Details in
`docs/archive/aenderungen_custom_tabs.md`.

## 2026-08-18 (Nachtrag)

### Download-Panel an den Zielentwurf angeglichen

Fünf strukturelle Punkte aus `docs/archive/player_grid_final.png`:
Tabs in eigener Zeile (vorher inline in der Kopfzeile), Spaltenköpfe in
Großbuchstaben, Dateiname als blauer Chip, „Geladen"-Wert grün, Statusanzeige
als grüne Pille. Die Tab-Zeile geht über `download_tabs_row_height` in die
Panelhöhe ein; der zugehörige Regressionstest wurde von 246 auf 272 nachgezogen.

**Keine Größenwerte übernommen.** Der Entwurf stammt aus Claude Design, also
CSS-Pixel — und Flet rechnet ebenfalls in logischen Pixeln
(`flet/controls/text_style.py:250`), ein pt-Faktor entfällt. Das Fenster im
Entwurf misst aber 1472 × 1040, Seitenverhältnis 1,415: weder 16:9 noch 4:3.
Der Entwurf ist eine proportionale Skizze, keine maßstabsgetreue Vorlage.
Hochgerechnet auf 1920 px ergäbe die Tab-Beschriftung 26 px statt der
aktuellen 11. Messwerte in `docs/archive/aenderungen_custom_tabs.md`.

`roomcards_aenderungen.md` wurde gegengeprüft und ist **vollständig umgesetzt**,
inklusive der drei Hinweise am Dateiende — deshalb archiviert.

### docs/ aufgeräumt

14 abgeschlossene Dokumente nach `docs/archive/`; aktive Ordner von 26 auf 12
Dateien. Runbook von 35 auf 28 KB: 15 erledigte Lanes liegen im Wortlaut unter
`docs/archive/snapshots/runbook_erledigte_lanes_20260818.md`. `docs/INDEX.md`
ist die einzige Navigationsdatei (vorher drei konkurrierende).
`project_diagrams.svg` neu gezeichnet — es fehlten die gesamte `ui/`-Schicht,
der Web-UI-Pfad, `video_dl` als dritter Worker sowie `audio_normalize` und
`dvr_handoff`.

## 2026-08-18

### Resize-Hook feuerte nie — Ursache gefunden

- `player_grid.py:77` setzte `self.page.on_resized`. Dieses Attribut gibt es in
  Flet 0.86 nicht, korrekt ist **`on_resize`**. Da `Page` kein `__slots__` hat,
  legte die Zuweisung still ein totes Attribut an — kein Fehler, kein Log. Es
  war die einzige Resize-Verdrahtung im Projekt, `on_page_resized()` wurde
  folglich nie aufgerufen.
- Zusätzlich fehlte `self.grid.runs_count = value` in `set_cols()`; die
  GridView bekam die neue Spaltenzahl nie mit.
- Damit sind drei vorherige Anläufe erklärt, die am Layout-Code ansetzten,
  ohne dass sich etwas änderte — die Layout-Methoden waren nie das Problem.

### Weitere stille Fehler

- **`cols` wurde auf 4 gekappt.** Der Spalten-Stepper erlaubt 1–8,
  `_normalize_cols()` in `settings.py` klemmte auf `min(4, ...)`. Eine
  gespeicherte Auswahl von 6 wurde beim Neustart wortlos zu 4. Jetzt über
  `MIN_COLS`/`MAX_COLS` an die UI gekoppelt.
- **`download_panel_collapsed` ging bei jedem Speichern verloren** — der
  Schlüssel fehlte in `DEFAULT_APP_SETTINGS`, und `normalize_app_settings()`
  baut das Dict aus den Defaults neu auf. Drei Aufrufer schrieben ins Leere.
- **12 Stub-Methoden in `roomcards_render.py`** überschrieben ihre eigenen
  echten Implementierungen (spätere Definition gewinnt). Die Stubs nutzten
  zudem `ft.colors` und `ft.Color`, die es nicht gibt.
- **`ui/player_cards.py` war nicht importierbar** — `ft.UserControl` wurde in
  Flet ≥0.21 entfernt.

### Korrektur an einer früheren Annahme

- Die vorangegangene Migration von `ft.TextButton` auf `ft.Button` (15 Stellen)
  war **nicht nötig**: `ft.TextButton("Text", on_click=...)` funktioniert in
  Flet 0.86 einwandfrei, nur die Form `text=` als Keyword nicht — und die war
  bereits behoben. Die Änderung ist harmlos, hat aber nichts repariert und den
  eigentlichen Fehler verdeckt.
- Ebenso falsch war die Annahme, `page.services` sei veraltet. In Flet 0.86 ist
  `page.services` korrekt für nicht-visuelle Services wie den FilePicker;
  `page.overlay` ist die ältere Form.

### Neu: `tests/check_flet_api.py`

Prüft per AST jede `ft.*`-Verwendung in `src/` gegen das installierte Flet und
schlägt Korrekturen vor. Hat vier Probleme gefunden, die zwei vorherige
Review-Durchläufe übersehen hatten.

### `src/` aufgeräumt

- Erreichbarkeitsanalyse über den Import-Graph ab den echten Einstiegspunkten:
  15 von 63 Modulen hatten keinen Aufrufer.
- Verschoben nach `alt/unused_src_20260818/`: `roomlist/` und `settings/`
  (Gerüst-Stubs — die echten Implementierungen sind `roomcards/roomlist_client.py`
  und `runtime/settings.py`), die parallelen `roomcards_bridge/_browser/_fetch/_render`,
  `runtime/hls_stream_extractor.py`, `ui/player_cards.py`.
- **Bewusst behalten:** `runtime/dvr_handoff.py` (fertig, getestet, dokumentiert —
  nur noch nicht eingehängt) und `runtime/video_dl/cli.py` (funktionierendes
  eigenständiges Werkzeug). Begründung je Datei im README des Zielordners.
- `requirements.txt` vervollständigt (flet, flet-video, requests, flask, yt-dlp;
  ungenutztes `m3u8`/`pywebview` entfernt), `requirements-dev.txt` für `watchdog`.

### Ergänzt

- Die drei in `_build_live_entry_rows()` aufgerufenen, nirgends definierten
  Methoden `_entry_active_recording_job()`, `_entry_recording_source()` und
  `_toggle_entry_recording()` implementiert. Das Live-Panel selbst ist weiterhin
  nicht verdrahtet.

**Testlage:** 210 PASS. Drei Fehlschläge sind Windows-Pfade unter Linux und
bestanden schon vorher (per `git stash` gegen HEAD verifiziert).

## 2026-07-17 (Nachtrag 3)

### Baseline-Korrektur: Verifier läuft vollständig grün

- Erneuter Lauf von `py tests/verify_player_grid.py`: **0 Fehlschläge von 171 Tests (ALL PASS)**.
- Die zuvor dokumentierten "31 Fehlschläge" (Nachtrag 2) waren bereits durch die Commits `a904ebb`/`20ae9a0` behoben; die Doku wurde danach nicht aktualisiert und zeigte fälschlich weiter eine offene Baseline.
- `test-suite-migration` gilt damit als abgeschlossen, Lane aus "Nächste Punkte" entfernt (siehe `TODO.md`).

## 2026-07-17 (Nachtrag 2)

### Test-Suite-Reparatur nach src/-Refactor (Commits `a904ebb`, `20ae9a0`)

- `a904ebb` — Test-Helper repariert: fehlende Tab-Attribute und `room_playback`-Import ergänzt
- `20ae9a0` — `verify_player_grid.py` an geänderte APIs nach dem src/-Refactor angepasst (Tag-Chips statt Checkboxen, Flet FilePicker statt tkinter, `page.show_dialog`/`pop_dialog` statt manuellem `dialog.open`, neue Downloads-Panel-Zusammenfassung, Live-Cache nutzt Scratch-Temp-Dir); veraltete Tests für entfernte Features deaktiviert (Live-Edge-Button, "live"-Downloadtab, Roomcards-Dialog-Rebuild, Downloads-Menü "Aktualisieren", Cancel-Bulk-Prompt)
- Echte Regression behoben: `_open_download_source_in_player` fehlte komplett in `src/player/player_download_mixin.py`, obwohl an zwei Stellen aufgerufen (aus `alt/legacy_root/player_grid.py` wiederhergestellt)
- `run_dist2_selftest` fehlte in `src/` komplett; neu implementiert und in `__main__.py` verdrahtet
- Beim Lauf 2026-07-17 zunächst 31 Fehlschläge von 171 Tests dokumentiert — inzwischen als veraltete Momentaufnahme identifiziert, siehe Nachtrag 3.

## 2026-07-10 bis 2026-07-17 (Nachtrag)

### Volume Controls (G2, PR #40)

- Master-Volume-Slider, Quick-Presets, `on_change_end`-Handling — Rest (per-Player-Gain, Fade, Normalisierung) bleibt `in_progress`

### Roomcards Refresh Fix (G5, PR #41)

- Fix für Roomcards-Refresh-Verhalten dokumentiert

### E3 — tkinter→Flet-Dialoge (PR #43, Merge-Commit `a60d9b4`)

- Migration der letzten tkinter-Dialoge auf Flet abgeschlossen
- Squash-Regression: `TextButton text=` und `child_aspect_ratio=0.72` gingen durch den Squash verloren, per PR #45 (Commit `2b950d0`) wiederhergestellt

### fix/legacy_player_imports

- 4 Legacy-Dateien gelöscht (`player_roomcards_bridge.py`, `player_sources.py`, `player_state.py`, `player_actions.py`)
- Bug-Fix `player_grid.py`: bare Import ersetzt durch echte Mixin-Methode `_normalize_download_file_name()`

### fix/download_target_validation

- `DEFAULT_DOWNLOAD_DIR` → `app_path("downloads")`
- Default-Download-Verzeichnis geändert auf `data/Downloads` (Commit `bbccb73`)

### test/dl_cb_error_paths

- 6 neue Tests für ffmpeg-Fehler, IO-Fehler, Format-Fallback

### feat/video_dl_host_adapter_routing

- `get_host_adapter()` in `download_strategy.py` integriert

### Doku- und Repo-Struktur

- Doku-Struktur unter `docs/` konsolidiert, README und CHANGELOG neu aufgebaut (Commit `1c983be`)
- Testrunner von `alt/archive/` nach `tests/` verschoben, alle aktiven Referenzen aktualisiert (Commit `8158fb8`)
- `alt/`-Legacy aus Claude-Kontext ausgeschlossen, `web/`-Frontends dokumentiert (Commit `70ca61f`)
- Fix: verirrter Worktree-Gitlink entfernt, `.claudeignore`-`*.png`-Pattern korrigiert (Commit `21b3297`, PR #47)
- PR #46 (worktree-fix+todo-regressions) und PR #47 (claudeignore-gitlink-cleanup) gemergt

## 2026-07-10

### DVR Handoff Module (T16-6 prep)

- **New:** `src/runtime/dvr_handoff.py` — standalone module for atomic file staging and heartbeat signaling
  - `stage_growing_file()` — prepare staging file for growing content (HLS, live capture)
  - `publish_handoff()` — atomic `os.replace()` to target location (NTFS-safe)
  - `write_handoff_heartbeat()` / `read_handoff_heartbeat()` — heartbeat JSON for recorder-to-player signaling
  - `clear_handoff_heartbeat()` — cleanup after recording
  - Uses existing `DATA_DIR`-based inbox pattern from `settings.py`
  - Ready for integration with DVR-recording (I6) in later phases
  - **Commit:** `11227df` — Add dvr_handoff: atomic file staging and heartbeat signaling for live recording

### Test Suite Status

- Verification suite has pre-existing failures (33 tests) unrelated to dvr_handoff:
  - TypeError in `browser_fetch.py` (Flet API)
  - Missing attributes: `_open_download_source_in_player`, `run_dist2_selftest`, `tab_active_text`
  - These are separate from new dvr_handoff module (which is standalone and not used in current tests)

## 2026-09-21 — nachträgliches Trimmen langer Medienpausen

- `src/runtime/video_trim.py` liest strukturierte `silence_detected`-/`freeze_detected`-Events,
  filtert nach Schwellenwerten, führt überlappende Intervalle zusammen und erzeugt per FFmpeg
  eine neue Datei, ohne das Original zu verändern.
- `--dry-run`, `--preview`, `--aggressive` und `--conservative` erlauben sichere Vorschau- und
  Auswahlmodi. Der CLI-Aufruf benötigt für einen echten Schnitt ausdrücklich `--output`.
- `tests/test_video_trim.py` deckt Schwellenwerte, Überlappungen, Quellfilterung, fehlerhafte
  Logzeilen und fehlende Logs ab.
- Eine Zuordnung zu einer konkreten Aufnahme ist absichtlich erforderlich; generische URL-Logs
  werden nicht automatisch einer lokalen Datei zugerechnet.
- Im Menü **Aufnahmen** steht jetzt **Letzte Aufnahme trimmen**. Der Vorgang verwendet die
  neuesten abgeschlossenen Aufnahme, erstellt `<name>_trimmed.<endung>` und lässt die
  Originaldatei unverändert. Die FFmpeg-Arbeit läuft über `page.run_task`/`asyncio.to_thread`,
  damit der UI-Handler nicht blockiert.
- Bestätigte separate Bildphasen werden nun als `media_image_detected` mit Aufnahme-
  und relativen Player-Zeitpunkten im `data/download_errors.log` protokolliert. Der
  Trim-Parser berücksichtigt diese Intervalle unabhängig von Silence-/Freeze-Schwellen,
  sofern Start und Ende als Playerposition verfügbar sind.
- Die Integrationsprüfungen validieren die gesamte Kette: Medienwechsel und Gap-Lifecycle,
  Event-Persistenz, Quellfilterung, relative Timeline-Rückgewinnung, Schwellen-/Merge-Logik,
  FFmpeg-Segment-/Concat-Aufrufe, Originalschutz, UI-Menüverdrahtung sowie bestehende
  Roomcards- und Flet-API-Kompatibilität.
- Der Trim-Pfad wurde zusätzlich gehärtet: parallele Trim-Aufträge werden im Prozess
  serialisiert, vorhandene Ziele werden nicht überschrieben, FFmpeg schreibt zunächst
  in eine eindeutige temporäre Datei und diese wird erst nach Größenprüfung atomar
  auf den Zielnamen verschoben. Fehlende Eingaben, ungültige Intervalle und FFmpeg-
  Fehler hinterlassen keine unvollständige Zieldatei.
- Die Pylance-Diagnosen der zusammengesetzten Player-Mixins sind bereinigt. `PlayerStateMixin`
  beschreibt seinen gemeinsamen Host-Vertrag innerhalb eines `TYPE_CHECKING`-Blocks; dadurch
  kennt die IDE die von `PlayerGridFlet` bereitgestellten Attribute und Methoden, ohne den
  Python-MRO oder das Laufzeitverhalten zu verändern. Die Docstring-Prüfung berücksichtigt
  auch diese statischen Vertragssignaturen.
- Letzter vollständiger Prüflauf: `pytest tests\` mit 83 bestandenen Tests,
  der isolierte Headless-Runner, `verify_player_grid.py` und `verify_web_ui.py`
  bestanden; der Flet-API-Check bestätigte 51 gültige API-Namen.
- `tests\run_headless_checks.ps1` schreibt jetzt jeden vollständigen Lauf nach
  `tests\last_headless_run.log`. Das Protokoll enthält für pytest, den Flet-API-
  Check, die PlayerGrid-Verifikation und die echte Playwright-Web-UI jeweils
  `CHECKPOINT START`, die vollständige Ausgabe, den geforderten Erfolgsmarker
  und `CHECKPOINT PASS`. Ein nicht bestandener Prozess oder fehlender Marker
  beendet den Lauf mit Fehler; ein späteres Gesamt-`PASS` kann einen
  übersprungenen oder still fehlgeschlagenen Abschnitt nicht mehr verdecken.
- Das Roomcards-Menü zeigt nur noch den stabilen Browserpfad. Der frühere
  separate Prozesspfad blieb beim Schließen der Haupt-App bestehen und konnte
  spätere Starts mit Port- bzw. Flask-Routenfehlern belasten. Der Fallback-Code
  bleibt erhalten, gestartete Kindprozesse werden beim Beenden der Haupt-App
  beendet, und die `serve_index`-Registrierung ist idempotent.
- Der Playwright-Verifier enthält jetzt einen allgemeinen Interaktionsvertrag
  für Roomcards: sichtbare Controls müssen durch einen echten Klick einen
  konkreten Request, Callback oder sichtbaren DOM-Zustand auslösen. Eine reine
  DOM-Existenzprüfung reicht nicht; ein entfernter Event-Handler führt damit
  zu einem roten Test. Die Matrix beschreibt diesen Vertrag wiederverwendbar
  unter `docs\active\VERIFICATION_MATRIX.md`. Das Refresh-Feld heißt in der
  Oberfläche nun „Aktualisierung“ statt „Bild“.
- Die Dokumentationsnavigation wurde um lokale Einstiege ergänzt:
  `docs\active\README.md`, `tests\README.md` und `src\ui\README.md`. Der
  zentrale `docs\INDEX.md` und die Root-/`src`-README verlinken jetzt den
  projektübergreifenden Verifikationsleitfaden, die PlayerGrid-Matrix und die
  Testbereiche. Dadurch bleiben Architektur, Testmethodik und Änderungshistorie
  an den jeweils zuständigen Stellen auffindbar, ohne globale Instructions mit
  Details zu überladen.
