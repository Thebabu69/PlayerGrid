# Changelog

Alle nennenswerten Änderungen an PlayerGrid. Format angelehnt an [Keep a Changelog](https://keepachangelog.com/de/1.0.0/).

## [Unreleased]

### Referenzübernahme und Flet-Kompatibilität (2026-11-24)

- Zentralen Referenzvergleich zwischen `src/` und `Gridplayer-main/` mit
  priorisierter Übernahmeliste und Umsetzungsprotokoll dokumentiert.
- Player-Session kann registrierte playerbezogene Hintergrundtasks beim
  `dispose()` abbrechen; der Growing-Media-Monitor wird an diesen Lifecycle
  gebunden.
- Nicht unterstützten `show_controls`-Parameter aus der
  `flet_video.Video`-Erzeugung entfernt. Flet-API-Check und fokussierte
  Player-UI-Tests sind erfolgreich.
- `PlayerSession.status_summary()` als kanonischen Einstieg für die Player-
  Health-Anzeige ergänzt.

### Documentation and planning (2026-11-06)

- Clarified the instruction hierarchy: `AGENTS.md` is a short entry point,
  shared rules live in `.agents/rules/playergrid_core_rules.md`, and `CLAUDE.md`
  is the project and technical reference.
- Reprioritized open work in `docs/active/TODO.md` and
  `docs/active/UMSETZUNGSPLAN.md`; added review findings and acceptance criteria.
- Reconciled the historical reactive-push migration plan with the current
  implementation and documented runtime player/stream state in `src/README.md`.
- Documentation-only changes; no product behavior changed.

### Added / Changed / Fixed (2026-10-16 UX & Resilience Improvements)

- **Interaktive Kachel-Steuerung & Tempo-Optimierung (`src/ui/player_render_mixin.py`, `src/ui/player_card_builder.py`)**:
  - **Tempo-Schnellwahl & Preset-Chips:** Neues Tempo-Menü im Kontextmenü (`...`) mit 1-Klick-Presets (`0.5x`, `1.0x`, `1.25x`, `1.5x`, `2.0x`) und beibehaltenen `+`/`-` Buttons für sofortige Tempoänderung ohne UI-Freeze.
  - **Kompakter Vollbild-Button:** Textbeschriftung „Vollbild“ entfernt; stattdessen klares, vergrößertes Icon (`ft.Icons.FULLSCREEN` bzw. `ft.Icons.FULLSCREEN_EXIT`, `size=16`) mit Tooltip `Vollbild umschalten (F11)`.
  - **Medienart-Badge oben links:** Kacheln zeigen oben links im Overlay dezent ihre Medienart an:
    - 🔴 **`AUFNAHME`** bei aktivem Download/Aufnahme.
    - 🔵 **`STREAM`** bei Online-Live-Stream.
    - 🟢 **`DATEI`** bei lokaler Videowiedergabe.
- **Tastatur- & Mausrad-Ergonomie (`src/player/player_grid.py`)**:
  - **`Strg + 0` Shortcut:** Setzt das Gitter auf Standardansicht (2 Spalten), die Master-Lautstärke auf 100% und bei gehoverter Kachel die Kachel-Lautstärke auf 100% zurück.
  - **Mausrad-Lautstärke (`on_scroll`):** Lautstärkeregelung in 5%-Schritten über der Kachel optimiert.
- **Robustes Stream-Reconnect & Einzelfenster (`src/ui/player_render_mixin.py`, `src/player/player_sources_mixin.py`)**:
  - **Video-Engine-Reaktivierung bei Reconnect:** Beim Klick auf „Neu verbinden“ wird die Playlist aktualisiert und `_safe_video_play()` explizit aufgerufen, wodurch Schwarzbilder nach Netzwerkunterbrechungen vermieden werden.
  - **„In neuem Player öffnen“:** Übergibt verlässlich die unaufgelöste Original-Quelle (`original_src`), sodass Live-Streams im `--player-only`-Fenster korrekt aufgelöst und mit Autoplay gestartet werden.
- **Zuverlässiger Behalten/Löschen-Dialog beim Schließen (`src/player/player_recording_mixin.py`)**:
  - `_prepare_keep_or_delete_prompt_data` gehärtet: Erkennt aktive oder gerade terminierte Aufnahmen auch bei unfertigen `.part1.mkv`-Segmenten oder verzögertem FFmpeg-Flush, sodass der Schließen-Dialog nie stumm übergangen wird.

### Added / Target Spec

- **Roomcards Web-UI: Favoriten-Thumbnail Caching (`src/runtime/settings.py`, `src/roomcards/web_api.py`, `app.js`, `style.css`)**:
  - Persistierung von Vorschaubildern für favorisierte Streamer via Settings-Key `roomcard_favorite_thumbnails`.
  - Offline-Streamer in der Favoritenliste behalten ihr zuletzt gecachtes Vorschaubild mit semi-transparentem Offline-Badge.
- **Zentrale Medien- und Part-Utilities (`src/player/media_utils.py`)**:
  - `parse_part_number(path: Path) -> int | None`: Extrahiert Part-Nummern aus `.partN.mp4`/`.mkv` via RegEx.
  - `find_next_part_file(path: Path) -> Path | None`: Findet sequenziell die nächste Part-Datei.
  - `find_recording_parts(output_file: Path | str | None) -> list[Path]`: $\mathcal{O}(1)$ Direktprüfung (`exists()`) für Part-Dateien `.part1` bis `.part12` ohne blockierende Verzeichnisscans (`iterdir()`) auf dem Flet-UI-Thread.

- **Drosselung von FFmpeg-HLS-Logs (`src/runtime/dl_cb.py`)**:
  - Filtert repetitive HLS-Segment-Meldungen (`Opening 'https://.../seg_...m4s'`) und MP4-Container-Meldungen (`Found duplicated MOOV Atom`) im Subprozess-Stdout. Reduziert die Logdateigröße bei aktiven Aufnahmen um über 90% auf relevante Meilensteine und echte Fehler.
- **Kompaktere Kachel-Leiste & Kontextmenü-Erweiterung (`src/ui/player_render_mixin.py`)**:
  - „In separatem Fenster öffnen“ und „Tempo umschalten“ samt Tempo-Anzeige (`Tempo umschalten (1.25x)`) aus den sichtbaren Kachel-Buttons vollständig in das Kontextmenü („Weitere Aktionen“ / `...`) verschoben, um die Steuerleiste maximal aufgeräumt und kompakt zu halten.
  - Das Kontextmenü aktualisiert die Tempoanzeige bei Umschaltung dynamisch in Echtzeit.


- **Responsive Player-Controls & dynamische Slider-Skalierung (`src/ui/player_render_mixin.py`, `src/ui/player_window_mixin.py`)**:
  - Dynamische Anpassung aller Kachel-Controls basierend auf der Kachelbreite (`scale = min(1.45, max(0.72, tile_width / 360.0))`).
  - `volume_slider.width` bleibt exakt bei 120 Pixeln konstant.
  - Skaliertes `SliderTheme` (Höhe und Reglerknopf `thumb_size` passen sich der Kachelgröße an).
  - Skalierte Buttons, Icons und Beschriftungen in `_scale_player_card_controls()` und `_apply_grid_layout_settings()`.

- **Ergonomie- & UI-Fixes für Player-Kacheln und Menüs (`src/ui/player_render_mixin.py`, `src/player/player_state_mixin.py`, `src/player/player_grid.py`, `src/ui/player_menu_builder.py`, `src/player/player_download_mixin.py`)**:
  - **Kontextmenü (`...`) repariert**: „In separatem Fenster öffnen“ und „Ordner öffnen“ erscheinen nun verlässlich über direkte Parameterübergabe beim Kachelbau; Umschalt-Tempo zeigt dynamisch die aktuelle Stufe an (`Tempo umschalten (1.25x)`).
  - **Unmute-Lautstärke behält vorherigen Stand**: Einführung von `saved_volume` in `player_state`. Beim Entstummen springt die Lautstärke exakt auf den zuvor eingestellten Pegel zurück, anstatt auf 100% zu springen.
  - **Klick auf Kachel für Play/Pause**: Im zentralen `GestureDetector` (`hover_layer`) schaltet `on_tap` die Wiedergabe der Kachel direkt um.
  - **Zuverlässiges Key-Seek**: Normalisierung der Pfeiltasten-Events (`ARROWLEFT`, `ArrowLeft`, `Left`) mit Fallback auf den aktiven Player.
  - **Menü „Aktive Player“ komprimiert**: Redundantes „Schließen: “ entfernt; schlankes Format mit `×` zum Schließen.
  - **Explorer-Button in Download-Tabelle (Punkt 38)**: Neuer 1-Klick-Button `ft.Icons.FOLDER_OPEN` (`open_download_folder`) in den Tabellen „Behalten“ und „Historie“, der die Datei direkt im Windows Explorer selektiert (`explorer /select, <Pfad>`).
  - **Beseitigung des Hover-Flackerns der Bedienelemente (`src/ui/player_render_mixin.py`, `src/player/player_sources_mixin.py`)**:
    - `bottom_overlay` erhielt einen eigenen `on_hover`-Handler, damit der Übergang vom Video auf die Steuerleiste nicht als Verlassen der Kachel gewertet wird.
    - Einführung einer Entprellung/Grace-Period (0.35s) beim Verlassen der Kachel (`_player_hover_tokens`), sodass schnelle Mausbewegungen über Slider-Knöpfe, Steuerelemente oder Icons die Leiste nicht mehr im Millisekundentakt auf- und zublenden.
  - **Streichen von Punkt 18**: Screenshot / Snapshot pro Slot als obsolet markiert/entfernt.

- **Roomcards Web-UI: Bereinigung 'Derzeit abgespielt', Entfernung HD-Sortierung & Hype-Metadaten (`src/player/room_keys.py`, `src/roomcards/web/index.html`, `src/roomcards/web/static/app.js`)**:
  - **Nur Chaturbate-Streams in 'Derzeit abgespielt':** In `entry_room_key()` und `download_job_room_key()` werden lokale Dateien (`file://`, Dateipfade) strikt herausgefiltert. Dadurch tauchen lokale MKV/MP4-Aufnahmen nicht mehr als Phantom-Kacheln im Tab „Derzeit abgespielt“ auf.
  - **Entfernung der toten HD-Option:** Die wirkungslose Option „HD zuerst“ wurde aus dem Sortier-Dropdown entfernt.
  - **Trend / Hype-Berechnung & Metadaten-Anzeige:** Trend sortiert nach dem Verhältnis aktueller Zuschauer zu Followern (`num_users / num_followers`). Auf der Kachel wird der relative Hype-Wert nun visualisiert (z. B. `🔥 Hype 8.8%`).
  - **Tag-Quickbar & Autocomplete-Sortierung (`src/roomcards/web/index.html`, `src/roomcards/web/static/app.js`):**
    - Tag-Quickbar auf eine kompakte Reihe von maximal 7 Top-Tags reduziert; redundanten Button `+ Mehr` entfernt.
    - Tag-Vorschläge im Dropdown (`.tag-input-container`) werden nun strikt alphabetisch sortiert.

- **Reaktive Push-Architektur (Ereignis-Watcher & Loop-Entlastung) (`src/player/player_download_mixin.py`)**:
  - **Punkt 1 (Phase 3 - Prozess-Watcher):** Neuer Thread-basierter Prozess-Terminierungs-Watcher (`proc.wait()`), der bei Prozessende von FFmpeg/Downloader sofort reaktiv `refresh_downloads()` auslöst, anstatt auf den 1-Sekunden-Polling-Takt zu warten.
  - **Punkt 2 (Phase 4 - Loop-Entlastung):** `_download_refresh_loop()` überspringt `refresh_downloads()` und `_refresh_growing_file_players_async()`, solange weder aktive Downloads noch wachsende Live-Caches vorhanden sind. Dadurch werden hunderte überflüssige Platten- und Datei-I/O-Operationen pro Minute eliminiert.

- **Roomcards Web-UI: Sortierung & Metadaten für Uptime, HD und Alter gefixt (`src/roomcards/web/static/app.js`)**:
  - **Uptime aus `start_timestamp` berechnen:** Hilfsfunktion `getRoomUptimeSeconds(room)` eingeführt; Uptime wird nun sekundengenau aus `Date.now() - start_timestamp` errechnet (statt des veralteten/fehlenden `seconds_online`). Die Sortierung „Gerade gestartet“ listet nun tatsächlich die jüngsten Streams zuerst.
  - **Alter aus `display_age`:** Sortierung nach Alter korrigiert (nutzt `display_age ?? age`), und Kacheln zeigen nun das Alter in den Metadaten an (`XX J.`).

- **Stream-Ende Entkopplung von vorzeitigem Playback-Stopp & Dialog-Prompt (`src/player/player_state_mixin.py`, `src/player/player_sources_mixin.py`, `src/ui/player_render_mixin.py`)**:
  - Geht ein Stream offline, bricht die lokale Wiedergabe nicht mehr abrupt ab. Der Player spielt die wachsende lokale Aufnahme bzw. alle nachfolgenden Parts (`.partN` ➔ `.part(N+1)`) bis zum echten Dateiende (`EOF`) vollständig ab.
  - Nach Erreichen von EOF pausiert der Player sauber mit Statusanzeige „STREAM BEENDET“ ohne störendes Aufpoppen von Modaldialogen.
  - Der Dialog „Aufnahme behalten oder löschen?“ erscheint nun ausschließlich beim aktiven Schließen der Kachel durch den Anwender oder beim Beenden des Players (`src/player/player_recording_mixin.py`).

- **Freeze-Schutz & Timeout-Optimierung (`src/player/room_playback.py`)**:
  - yt-dlp Subprozess-Probes von 8.0s auf 5.0s gesenkt und als konfigurierbarer Parameter implementiert.
  - Chaturbate Edge-HLS Timeout von 8.0s auf 4.0s verkürzt; Kaskade in `resolve_room_playback_source` auf je 4.0s begrenzt (maximal 8s statt 16–20s bei offline Streams).
  - Stripchat & xHamsterLive HTML- und Playlist-Probes von 15s/6s auf 5.0s/3.5s verkürzt, wodurch Worst-Case-Netzwerkblockaden eliminiert sind.
- **Freeze-Schutz bei Datei-Löschungen und -Umbenennungen (`src/player/player_state_mixin.py`)**:
  - `_unlink_path_with_retries` und `_rename_path_with_retries`: Falls auf dem Flet-Hauptthread mit aktiver Asyncio-Eventloop aufgerufen, wird nicht mehr blockierend mit `time.sleep` pausiert, sondern non-blocking via `loop.create_task` an `_unlink_path_with_retries_async` bzw. `_rename_path_with_retries_async` übergeben.
  - Retry-Intervall bei Dateisperren von 200ms auf 50ms gesenkt.
- **Pylance-Attribute-Issue & Auto-Reconnect Duplikat-Fix (`src/player/player_download_mixin.py`)**:
  - Typisierungsdeklarationen (`_current_download_jobs`, `toggle_download_kept`) im `if TYPE_CHECKING:`-Block ergänzt.
  - Auto-Reconnect-Schutz: Fehlgeschlagene Jobs werden vor dem Neu-Dispatching sauber aus `active_downloads` entfernt, um fehlerhafte Selbsterkennung als Duplikat und das Aufpoppen blockierender Modaldialoge zu verhindern.
- **MediaKit-Stopp ohne Crash (`src/player/player_sources_mixin.py`)**:
  - `stop_all()` entkoppelt Video-Wiedergabelisten sofort (`autoplay = False`, `playlist = []`) und stoppt die Stream-Monitore geordnet, sodass Dateihandles ohne Blockieren freigegeben werden und Flutter `Null check operator used on a null value` Abstürze vermieden werden.

- **Differenzierte Stream-Status-Erkennung & Fast-Exit (`src/player/player_state_mixin.py`)**:
  - Detaillierte Fehlerklassifizierung (`offline`, `away`, `private`, `password`, `ended`, `interrupted`) und Darstellung über spezifische Farbbadges (🔴 *STREAM OFFLINE*, 🟡 *STREAMER ABWESEND*, 🟣 *PRIVATE SHOW*, 🟠 *PASSWORTGESCHÜTZT*).
  - Fast-Exit bei endgültigen Stream-Zuständen (`ended`, `offline`, `private`, `password`): Sofortiger Abbruch nach Versuch 1 ohne 35s-Verzögerung, Beendigung der Aufnahme und Aufruf des Keep/Delete-Dialogs.
- **Entkopplung Download-Recorder vs. Player-Reconnect (`src/player/player_state_mixin.py`)**:
  - Download-Vorrang: Bei aktiver Aufnahme übernimmt der Recorder-Prozess (`dl_cb.py`) die Verbindungsverwaltung; der Player pollt die lokale Datei und startet keine parallelen Reconnects (verhindert Playlist-Ping-Pong-Deadlocks).
- **Wachsende lokale .mkv-Aufnahme im Player mit 8 MB Puffer-Vorlauf & EOF-Schutz (`src/player/player_sources_mixin.py`, `src/ui/player_render_mixin.py`, `src/player/player_grid.py`)**:
  - Lokale `.mkv`/`.part1.mkv`-Datei wird bei Aufnahmestart automatisch als Wiedergabequelle in den Player eingebunden.
  - Initialer 8 MB Puffer (`GROWING_RECORDING_READY_BYTES`, ~8–10 Sekunden Video) schützt vor vorzeitigem Erreichen des Dateiendes (`EOF`).
  - Visuelle Puffer-Anzeige („Puffere Aufnahme (X / 8 MB)...“) in der Playerkachel während der Initialisierungsphase.
  - MPV EOF-Schutz via `VideoConfiguration(mpv_properties={"keep-open": "always"})`: Der Player pausiert/stoppt nicht bei vorübergehendem Erreichen des Dateiendes, sondern wartet nativ auf nachfließende Video-Frames.
  - Einmalige Playlist-Zuweisung verhindert Demuxer-Resets; nachfolgendes Wachstum wird über den asynchronen Duration-Monitor nachgeführt.

- **GUI-Freezeschutz & Asynchroner Reconnect (`src/ui/player_render_mixin.py`, `src/player/player_sources_mixin.py`)**:
  - `_reload_player_source()` und `_reconnect_player_source()` vollständig in `_async_reconnect_source_task()` ausgelagert und über `page.run_task` ausgeführt.
  - Ephemere Master-Playlists werden im Hintergrund via `original_src` neu aufgelöst (8s Timeout).
  - Parallele Reconnect-Zyklen durch `asyncio.Semaphore(2)` begrenzt; keine UI-Mutationen aus OS-Hintergrundthreads.
  - Entkopplung von `add_sources()` und URL-Auflösung via Hintergrund-Task (`page.run_task` / `asyncio.to_thread`).
  - Sofortiges Abspielen direkter Netzwerk-Streams ohne künstliche 3.0s-Gedenksekunde.
  - Geordneter Shutdown lokaler Mouflon-HTTP-Proxies beim Beenden des Fensters (`stop_all_mouflon_proxies()`).
- **Typisierungs-Schemata & Exception-Härtung (`src/runtime/types.py`)**:
  - Vollständige Schemata für `PlayerEntryDict` und `DownloadJobDict` mit realen Laufzeitfeldern hinterlegt.
  - Stumme Exceptions und Terminal-Prints durch Modul-Logger (`logger.warning`) ersetzt.

- **Asynchroner HLS-Download & Flet-GUI-Schutz (`src/runtime/hls_download.py`)**:
  - `download_master_playlist_async` mit nicht-blockierendem `subprocess.Popen` statt blockierendem `subprocess.run()`.
  - 1s-UI-Drosselung (`now - last_ui_update > 1.0`) schützt den Flet-Eventloop bei hohem FFmpeg-Meldungsaufkommen vor GUI-Freezes.
  - Live Standbild- (`freeze`) und Ton-Aussetzer-Erkennung (`silence`) mit MB-Tracking direkt aus dem stderr-Stream.
- **Kompaktes Video-Wall Layout & Zen-Mode (`src/ui/player_render_mixin.py`)**:
  - Kachel-Padding auf 0 gesetzt, Textspalten unter dem Video entfernt: Das Video schließt im 16:9-Format direkt am Rahmen ab (randlose Video-Wall).
  - Verkürzte Quellenanzeige (`"Lokal"`, `"Stream"`, `"NN"`).
- **Settings-Normalisierung & Absturz-Schutz (`src/runtime/settings.py`)**:
  - `_normalize_window_dimension` und `_normalize_roomcard_window_width` geben bei ungültigen Werten oder `None` feste, crash-sichere Minimalgrenzen (640 bzw. 800) statt `None` zurück.

### Fixed

- **Proaktives Architektur- & Resilienz-Audit II (K-1 bis G-7)**:
  - **mpv-Dateihandle-Flush (`src/player/player_state_mixin.py`)**: `_safe_video_stop` und `_stop_players_for_file_sync` rufen nach `video.playlist = []` explizit `video.update()`, `video.stop()` (1,5s Timeout) und 50ms Yield auf, damit Flet 0.85 die geleerte Playlist auch bei geöffnetem Modaldialog sofort an den Client überträgt.
  - **Dialog-Warteschlange (`src/ui/player_window_mixin.py`)**: Gleichzeitige Modaldialoge werden in `self._pending_dialogs` eingereiht und durch `_close_dialog()` sequenziell geöffnet; fehlschlagendes `show_dialog` setzt `self._active_dialog = None` zurück.
  - **Fragmentiertes HLS-MP4 & Freeze-Schutz (`src/runtime/hls_download.py`)**: `-movflags +frag_keyframe+empty_moov+default_base_moof` statt `+faststart` erhält die Abspielbarkeit bei Stall-Kills; bei Freeze/Silence-Abbruch wird in `.suspect.mp4` umbenannt statt gelöscht.
  - **Download-State-Synchronität & Hintergrund-Probing (`src/player/player_download_mixin.py`)**: Non-blocking `_download_update_guard` gegen Re-Entrancy, In-Place-Listenmutation `self.active_downloads[:]`, Hintergrund-Thread `_probe_job_duration` für `probe_duration`, `retry_count`-Übernahme beim Auto-Reconnect und Korrektur der Auto-Play-Einrückung.
  - **Async-I/O, Job-Object-Vollabdeckung & Schema-Parität**: `_prompt_keep_or_delete_recording_async` nutzt `asyncio.to_thread`; alle verbleibenden Subprozesse laufen über `spawn_supervised_process`/`run_supervised_process`; `st_size`-Prefetch und adaptives 1,0s-Polling nahe `.partN`-EOF; vollständige `DEFAULT_APP_SETTINGS`-Parität (`roomcard_*`).
- **GUI-Freeze beim Behalten/Löschen-Dialog behoben (`src/player/player_recording_mixin.py`, `src/player/player_state_mixin.py`, `src/runtime/video_trim.py`)**:
  - Freigabe des Windows-Dateihandles von `libmpv` vor Einblenden des Dialogs (`video.playlist = []`) und Stopp des Duration-Monitors; `WinError 32` beim Löschen/Verschieben verhindert.
  - Terminal-Guard in `_refresh_entry_stream_statuses`: Endlos-Reconnect-Schleifen für beendete/offline Streams während geöffnetem Dialog unterbunden.
  - Strikter 3.0s-Timeout für Subprozesse in `video_trim.py` (`_run` und `probe_duration`) fängt Hänger bei unvollständigen Dateien ab.
- **HLS-Fallback & Fehlermeldungserhalt (`src/player/room_playback.py`)**: `resolve_chaturbate_edge_hls` liefert bei Fehler `None` statt einer Exception, sodass Fallback auf `yt-dlp` greift und Original-Fehlertexte für die Status-Klassifizierung erhalten bleiben.
- **GUI-Freezeschutz bei automatischem Stream-Reconnect (`src/player/player_state_mixin.py`)**: `_refresh_entry_stream_statuses()` führt keine blockierenden `await asyncio.to_thread`-Netzwerkauflösungen mehr direkt im 1-s-Refresh-Loop aus. Reconnects werden nach Ablauf des Countdowns über `page.run_task` als entkoppelte Hintergrund-Tasks mit Semaphore-Limitierung und 8s Timeout gestartet. Manuell pausierte Player (`user_paused=True`) lösen keine ungewollten Reconnects aus.
- **GUI-Freezeschutz bei Download-Stop (`src/ui/player_window_mixin.py`)**: `_stop_running_downloads()` beendet Prozessbäume in Daemon-Hintergrund-Threads; kein Blockieren des UI-Threads durch 1s Grace-Period und synchrone `taskkill`-Aufrufe.
- **Subprozess-Timeouts (`src/player/room_playback.py`)**: Strikte `timeout=8.0` für `_run_yt_dlp_url_probe` und `_run_website_playback_probe` mit `subprocess.TimeoutExpired`-Handling verhindert unendliches Hängen.
- **Player-Coroutinen Guards (`src/ui/player_render_mixin.py`, `src/player/player_state_mixin.py`)**: `_jump_player_to_live_task`, `_do_video_seek` und `_restore_player_runtime_state` durch `asyncio.wait_for(..., timeout=2.0)` gegen Hänger abgestürzter Player gesichert.
- **Demuxer-Schutz bei wachsenden Dateien (`src/player/player_sources_mixin.py`)**: Ständiges Neusetzen von `video.playlist` bei 2KB-Zuwachs entfernt; kontinuierliches Streaming ohne Pufferüberläufe und Demuxer-Resets.
- **HLS-Codec-Parser Bug (`src/runtime/sources.py`)**: Regex-Parser verhindert fehlerhaftes Aufspalten von Quoted-Codecs mit Kommas (`CODECS="avc1.4d401f,mp4a.40.2"`).
- **Tool-Pfadauflösung (`src/runtime/video_converter.py`)**: Bare `"ffmpeg"` und `"ffprobe"` durch `resolve_command(...)` ersetzt.
- **Plattform-Validierung Recorder (`src/player/player_recording_mixin.py`)**: `_is_valid_room_url` auf `is_live_room_url()` umgestellt (unterstützt nun Stripchat und xHamsterLive).

### Removed / Cleaned

- **Archivierung verwaister Module (`alt/unused_src_20261015/`)**: `src/roomcards/browser_fetch.py`, `src/roomcards/browser_settings.py` und `src/ui/player_card_controls.py` sicher per `git mv` archiviert und in `README.md` dokumentiert.
- **Bereinigung von Code-Duplikaten & totem Code**:
  - Redundante Hilfsfunktionen `entry_room_key` und `download_job_room_key` in `src/player/room_playback.py` entfernt (kanonisch: `src/player/room_keys.py`).
  - Ungenutztes `run_cmd_capture` in `src/runtime/dl_cb.py` entfernt.
  - Playlist-Laderoutine `_load_playlist_text` zwischen `download_strategy.py` und `hls_download.py` konsolidiert.
  - Totes Volume-Fading (6 Methoden in `player_render_mixin.py` und `player_state_mixin.py`), altes Tray-Icon (`_create_tray_icon_image`) und ungenutzte Checkbox-Handler in `player_dialogs_mixin.py` entfernt.

- **Ereignisbasierte Aktivitäts-Synchronisation (Schritt 11 / FA-RC-25)**: Atomares Registrieren aktiver Player in `data/.active_players.json` mit App-PID und sofortiges Entfernen beim Schließen der Playerkarte; Stilllegung der periodischen 1-s-Heartbeat-Schleife (`touch_main_app_heartbeat`).
- **Strikte 2K/1080p Auflösungsprüfung (Schritt 10 / FA-PL-12c, FA-DL-24)**: Beschränkung von Live-Streams und Downloads ausschließlich auf 2K (1440p) und 1080p ohne sub-1080p Fallback mit verständlicher deutscher Fehlermeldung bei Nichtverfügbarkeit.
- **Interaktive Ziel-Spezifikation (`docs/active/FUNKTIONALE_ANFORDERUNGEN.md`)**: Vollständige funktionale Anforderungen mit Status, Quellnachweis, Testbezug und Checkboxen.
- **Entwicklungs- & Umsetzungsplan (`docs/active/UMSETZUNGSPLAN.md`)**: Systematischer 12-Schritte-Plan zur Abarbeitung aller offenen Punkte mit Red-before-Green und getrennter automatischer/manueller Abnahme.
- **Tastatur- & Hover-Steuerung (Schritt 9 / FA-TK-03, FA-TK-04, FA-TK-05)**: `R` öffnet direkt die Web-UI (`open_roomcards_web()`), `Strg+W` schließt den gehoverten/letzten Player über den sicheren Schließpfad mit Dialogabfrage, `M` und `Leertaste` steuern gehoverte Player (bzw. global mit `Umschalt`).
- **Proportionale Master-Lautstärke & Persistenz (Schritt 9 / FA-PL-25)**: Master-Lautstärkeregler skaliert alle Player proportional ($V_{eff} = V_p \cdot V_m / 100$) und persistiert in `DEFAULT_APP_SETTINGS` / `normalize_app_settings()`.
- **Testsuite-Modularisierung & Indizes**: 117 Pytest-Tests in `tests/player/`, `tests/roomcards/`, `tests/runtime/` und `tests/ui/` mit vollständigen `INDEX.md`- und `README.md`-Dokumenten strukturiert.

### Fixed

- **Prozess-Ende & keine Waisen (P1 / FA-DL-09)**: Zweistufige Prozessbaum-Terminierung (`_terminate_process_tree` mit `taskkill /T /F`) und Metadaten-Finalisierung bei App-Beendigung.
- **Grid Aufrücken & Karten-Identität (P2 / FA-PL-04/05/17/26)**: Sequentieller Links-Shift beim Schließen ohne Video-Neustart verbleibender Karten; dynamisches Schrumpfen des Grids und physikalisches Löschen von `.mkv` und `.part*` bei Option „Löschen“.
- **Downloadpanel-Stalls (P3 / FA-DL-07)**: Kapselung aller Sub-Operationen im `_download_refresh_loop` mit `try/except` gegen UI-Hänger.
- **Recorder-Duplikate (P4 / FA-DL-08)**: Canonical Room-Key Schutz (`_find_active_download`) normalisiert HLS- und Raum-URLs gegen Mehrfach-Recorder für denselben Raum.
- **Web-UI Fenstergröße & HTTP 400 (P5 / FA-RC-18/21)**: 300 ms Debounce auf `saveWindowSize` in `app.js` unterdrückt ungültige Sub-800x600 Anfragen.
- **Web-UI HTML-Bereinigung (P6 / FA-RC-27)**: Serverseitige HTML-Tag-Bereinigung (`strip_html`) für Streamer-Subjects und Topics in `roomlist_client.py`.
- **Fortschrittsbalken & Kontinuierliches Polling (P10 / FA-PL-27)**: Initialer Slider-Wert bei 0% (farblos/leer), kontinuierliches Polling von Position und Dauer im UI-Loop, synchrone rote Fortschrittsbalken-Wanderung.
- **Edge-HLS Chaturbate Audio:** In `src/player/room_playback.py` Master-Playlist via Chaturbates Edge-API bezogen; Tonspuren (AAC) sind wieder synchron enthalten.
- **Audio-Initialisierung & Lautstärke:** `volume`- und `muted`-Parameter im `fv.Video`-Konstruktor korrigiert; Streams starten stummgeschaltet (`default_player_muted=True`).
- **Segmentierte Download-Metriken:** `.part*`-Dateien fließen dynamisch in Größe und Geschwindigkeit ein.
- **Player-Karten Key-Isolierung:** `key=f"player-card-{entry_id}"` verhindert unberechtigte Video-Neustarts beim Nachrücken im Grid.
- **Menütrennung:** Menü „Datei“ (lokale Dateien) und Menü „Aufnahmen“ (Streams/URLs) strikt getrennt.
- **Unterer Videobalken (Player Controls):** `AttributeError` in `_update_player_card_progress_ui` behoben (`_ensure_entry_player_state`), Fortschrittsbalken & Zeitanzeige aktualisieren sich wieder pro Tick.
- **Autoplay für neue Streams:** Explizites `video.play()` in `_on_player_video_ready` verhindert ungewolltes Start-Pausieren neuer Streams.
- **Play/Pause Button:** `_sync_player_play_pause_icon` implementiert und an Klick- & Refresh-Events angebunden.
- **Videoleiste Layout:** Doppelter Dateiname/Username aus der unteren Steuerungsleiste entfernt (verbleibt in der oberen Leiste).
- **Roomcards Hover Preview:** Flet Desktop GUI löst HTML-URLs asynchron zu `.m3u8` auf und stellt Original-Thumbnails beim Hover-Ende wieder her. Web-UI `/preview/<room_id>` erlaubt Hover-Vorschau auch für Nicht-Favoriten mit Hover-Delay.
- **Roomcard Tags:** Rohe HTML-Hyperlinks (`<a href="...">`) werden zu sauberem Text gerendert (`clean_tag()`).

### Changed

- **Warteschlangen-Aufhebung (P7 / FA-DL-11 / FA-DL-23):** Parallele Downloads laufen unbegrenzt (`MAX_CONCURRENT_DOWNLOADS = 3` im Code deaktiviert).
- **Dokumentationsstruktur (P8):** Konsolidierung aktiver Dokumente in `docs/active/`; frühere Snapshots nach `docs/archive/` archiviert.

## 2026-07 — PR #43: E3 tkinter → Flet-Dialoge + Folge-Lanes

- Alle verbleibenden tkinter-Dialoge auf Flet umgestellt.
- Deadlock in `player_recording_mixin.py` behoben (Keep/Delete-Dialog blockierte Event-Loop).
- Download-Queue-Persistenz nachgerüstet.
- Roomcards-Dialoggröße auf Fenstergröße begrenzt.

## 2026-07 — PR #41: Roomcards-Refresh (G5)

- Tag-Klick-Latenz und leere Ansicht nach Reset adressiert.

## 2026-07 — PR #40 / #38: Volume-Controls (G2)

- Master-Volume-Regler mit `on_change_end` (Hinweis: Preset-Buttons im Code nicht belegt/entfallen).
- Regressionstest für Master-Volume-Control.

## 2026-07-10 — PR #36: DVR-Handoff

- `src/runtime/dvr_handoff.py`: atomares File-Staging und Heartbeat-Signaling für Live-Recording (`stage_growing_file()`, `publish_handoff()`, `write_handoff_heartbeat()`/`read_handoff_heartbeat()`).

## 2026-07 — PR #37: Auto-Record mit Keep/Delete

- Auto-Record-Flow mit Keep/Delete-Prompt für Live-Stream-Quellen.

---

Ältere Änderungen: siehe `git log` und [docs/active/RECENT_CHANGES.md](docs/active/RECENT_CHANGES.md).
