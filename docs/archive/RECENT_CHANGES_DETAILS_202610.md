# Recent Changes — Detailliertes Änderungsprotokoll (Oktober 2026)

Dieses Dokument enthält alle ausführlichen Beschreibungen, Codezeilen-Referenzen, internen PR-Notizen und Test-Pass-Raten für den Sprint Oktober 2026.
Die kompakte Stichpunkt-Übersicht befindet sich in [docs/active/RECENT_CHANGES.md](../active/RECENT_CHANGES.md).

---

# Recent Changes

## 2026-10-17 (UI-Modernisierung Desktop-Player & Roomcards Web-UI Master)

- **Desktop Player Modernisierung ([`src/player/player_grid.py`](../../src/player/player_grid.py), [`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py), [`src/ui/player_card_builder.py`](../../src/ui/player_card_builder.py), [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py), [`src/ui/download_panel_builder.py`](../../src/ui/download_panel_builder.py), [`src/ui/player_dialogs_mixin.py`](../../src/ui/player_dialogs_mixin.py), [`src/ui/player_menu_builder.py`](../../src/ui/player_menu_builder.py)):**
  - **Kompaktes Spalten-Menü (Option C):** Breiter Stepper im Header durch das schlanke Menü `[ ⊞ 2 Spalten ▾ ]` ersetzt. Spart ~120px Breite im Header; Presets für 1 (Kino), 2 (Standard), 3 (Multi-Stream) und 4 Spalten.
  - **Download-Panel im Karten-/Kachelstil & Pill-Tabs:**
    - Download-Zeilen als separate moderne Kartenkacheln (`#162032` mit Umrandung `#26354A`, Padding und abgerundeten Ecken) analog zum UI-Mockup formatiert.
    - Tabs `[Aktiv (X)]` und `[Behalten (Y)]` direkt als kompakte Pill-Buttons in die 24px-Kopfzeile neben `Downloads` integriert.
    - Typografie der Tabellenzellen auf platzsparende `10px` umgestellt.
    - Der redundante Reiter *„Gelöscht“* wurde aus der Tableiste entfernt.
    - Dynamische Höhenausfüllung des Viewports ohne graue Freifläche.
  - **Trimmer-Einstiegspunkte & PiP-Videoplayer ([`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py), [`src/ui/player_dialogs_mixin.py`](../../src/ui/player_dialogs_mixin.py), [`src/ui/player_menu_builder.py`](../../src/ui/player_menu_builder.py)):**
    - **Hauptmenü-Zugriff:** Oben links unter `Datei` ➔ `✂ Video trimmen / schneiden...` (öffnet FilePicker zur direkten Dateiauswahl und startet den PiP-Trimmer).
    - **Kachel-Menü:** Kontextmenü (`⋮`) jeder Player-Kachel bietet `✂ Video manuell trimmen` bei lokalen Dateien sowie laufenden und beendeten Aufnahmen (`rec_file`).
    - **Download-Panel:** Tab `Behalten` enthält bei abgeschlossenen Jobs direkte Scheren-Schaltflächen (`✂`).
    - Zweispaltiger Modaldialog: links 45% `ft.Video`-Player mit Mini-Controls (`[ -5s ]`, `[ ⏯ ]`, `[ +5s ]`), Playhead-Zeitanzeige sowie zwei dedizierten Aktions-Buttons `[ ⏱ Als Start setzen ]` und `[ ⏱ Als Ende setzen ]` zur sofortigen Übernahme der aktuellen Abspielposition in das aktive Schnittintervall; rechts Schnittmarken mit Stoppuhr-Icons pro Zeile, optischer Schnittbalken-Zeitleiste und Live-Intervallmarkierungen.
  - **Strikte 16:9-Wiedergabe ohne Bildverzerrung ([`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py), [`src/ui/player_card_builder.py`](../../src/ui/player_card_builder.py)):**
    - Dynamische Höhenstreckung bei `child_aspect_ratio` entfernt; strikte native 16:9-Geometrie (`16 / 9`) wiederhergestellt, um Bildquetschungen bei hohen Fenstern zu unterbinden.
    - Zeitleiste auf schlanke 6px Höhe mit Cyan-Akzent (`#38BDF8`) poliert.
  - **Player-Kachel mit Audio-Fokus & Gradient-Vignette:**
    - Aktive Audio-Quelle wird mit leuchtendem Smaragd-Rahmen (`#10B981`, 2px) hervorgehoben; stummgeschaltete Kacheln nutzen dezenten Dark-Slate Rand (`#334155`).
    - Obere und untere Kachel-Overlays nutzen weiche Verläufe (Fade-to-Transparent) statt harter schwarzer Boxen.

- **Roomcards Web-UI Gesamtreform ([`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js), [`src/roomcards/web/static/style.css`](../../src/roomcards/web/static/style.css), [`src/roomcards/web/index.html`](../../src/roomcards/web/index.html)):**
  - **Drastisch kompaktere Kacheln (180px):** Raster auf `repeat(auto-fill, minmax(180px, 1fr))` optimiert (mehr als doppelt so viele Streams auf einen Blick sichtbar).
  - **Freie Bildvorschau:** Bildcontainer 100% frei von überlagernden Buttons; Klick auf das Bild startet den Stream direkt im PlayerGrid.
  - **Prominente Stream-On Zeit:** Badge oben links direkt neben `● LIVE` mit Uptime (z. B. `⏱ 14m`).
  - **Klare Aktionsleiste unter der Karte:** `[📥 Aufnahme]` (Stream-Download via `action="download"`), `[↗ Tab]` (HD-Vorschau in neuem Browser-Tab), `[Ähnliche]` (thematisch verwandte Models).
  - **Aktive Tags & Filterleiste:** Prominente Leiste unter der Omnibox mit 1-Klick-Entfernen `[×]` und `Alle Filter zurücksetzen`.

- **Verifikation & Test-Sicherheit:**
  - `pytest tests/`: **483 / 483 Tests bestanden (100% Pass)**.
  - `verify_web_ui.py`: **Alle 14 Playwright Web-UI Tests bestanden (`ALL PASS`)**.
  - `verify_player_grid.py`: **Alle Unit- & Integrationsprüfungen bestanden (`ALL PASS`)**.
  - `check_flet_api.py`: **60 / 60 Symbole kompatibel**.

## 2026-10-17 (Performance & Engine-Härtung: MPV Hardware-Decodierung, Demuxer-Puffer & Edge-HLS Cache)

- **MPV-Engine-Tuning für Windows ([`src/ui/player_card_builder.py`](../../src/ui/player_card_builder.py)):**
  - MPV-Hardwarebeschleunigung auf `hwdec="auto-safe"` (unter Windows Direct3D 11 / DXVA2) geschaltet, um CPU-Spikes bei Multi-Kachel-Wiedergabe drastisch zu reduzieren.
  - Demuxer-Puffer verdoppelt: `demuxer-readahead-secs=4` und `demuxer-max-bytes="8MiB"` verhindern Mikroruckler bei 1080p60 und hoher Bitrate.
- **In-Memory Cache für Stream-Startup ([`src/player/room_playback.py`](../../src/player/room_playback.py)):**
  - Schneller Edge-HLS-Cache (`_EDGE_HLS_CACHE`) mit 10s TTL für Chaturbate-Räume: Verhindert redundante HTTP-Anfragen bei gleichzeitigem Start von Grid-Kacheln und parallelem Download-Start.

## 2026-10-17 (Stream-Health-Indikator & Push-gesteuerter Stall-Watchdog)

- **Visueller Status-Punkt & Event-basierte Stall-Erkennung ([`src/ui/player_card_builder.py`](../../src/ui/player_card_builder.py), [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Neuer `player_health_indicator_badge` mit farbigem Punkt im Kachel-Header direkt neben dem Medienart-Badge:
    - 🟢 **Grün**: Signal stabil (Daten/Frames fließen).
    - 🟡 **Gelb**: Pufferung / Signal verzögert (Stall zwischen 1s und 8s).
    - 🔴 **Rot**: Signal unterbrochen / Offline (Stall $\ge$ 8s oder Stream beendet); 1-Klick-Reload auf dem Badge stößt sofortige Neuauflösung der Master-Playlist an.
    - ⚪ **Grau/Blau-Grau**: Kachel durch Nutzer manuell pausiert.
  - Vollständig push- und ereignisgesteuert (`_sync_player_stream_health`), synchronisiert bei Positions-Events und Fortschritts-Updates ohne separaten Polling-Thread.
  - Bei erfolgreicher Reconnection wird `stalled_since` atomar zurückgesetzt und `last_progress_at` erneuert.
- **Neue Test-Suite ([`tests/player/test_stream_health_indicator.py`](../../tests/player/test_stream_health_indicator.py)):**
  - Testet alle 4 Farb- und Statuszustände (Grün bei Fortschritt, Gelb bei Pufferung, Rot bei Stall/Ende, Grau bei Pause).

## 2026-10-16 (Ressourcen- & Bandbreiten-Sparmodus bei Fensterminimierung)

- **Automatisches Pausieren bei Minimierung ([`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py)):**
  - Fensterereignisse `minimize` und `restore` werden nun über `_is_minimize_event(event)` und `_is_restore_event(event)` in `_on_window_event` ausgewertet.
  - Bei Minimierung (`_handle_window_minimized`):
    - Alle aktiv wiedergebenden Player (`playing == True`) werden markiert (`minimized_paused = True`) und nicht-blockierend über `_safe_video_pause` pausiert, um GPU-, CPU- und Netzwerk-Ressourcen zu schonen.
    - Bereits vom Nutzer manuell pausierte Player bleiben unberührt.
    - **Download-Integrität**: Alle aktiven Hintergrund-Downloads und -Aufnahmen (`active_downloads` / `dl_cb.py` / FFmpeg) laufen mit voller Geschwindigkeit ungedrosselt weiter.
  - Bei Wiederherstellung (`_handle_window_restored`):
    - Nur Kacheln mit `minimized_paused == True` nehmen die Wiedergabe über `_safe_video_play` wieder auf; das Flag wird bereinigt.
  - Typ-Sicherheit & MRO: `_safe_video_play` und `_safe_video_pause` im `TYPE_CHECKING`-Block von `PlayerWindowMixin` dokumentiert.
- **Neue Test-Suite ([`tests/player/test_window_minimize_throttle.py`](../../tests/player/test_window_minimize_throttle.py)):**
  - Prüft Erkennung von `minimize`/`restore` Window-Events.
  - Prüft, dass aktive Player pausiert werden, manuell pausierte unberührt bleiben und aktive Downloads unbeeinflusst weiterlaufen.
  - Prüft, dass beim Wiederherstellen nur zuvor minimierte Player reaktiviert werden.

- **Auto-Concat für unterbrochene Aufnahmen ([`src/runtime/video_trim.py`](../../src/runtime/video_trim.py), [`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py)):**
  - Neue Funktion `concat_video_parts(parts, output_path)` fügt Teildateien verlustfrei ohne Neukodierung per FFmpeg Concat-Demuxer (`-c copy`) atomar zusammen.
  - Im Aufnahme-Behalten-Dialog (`_build_keep_or_delete_dialog` / `_prompt_recording_keep_action`) erscheint bei mehreren Part-Dateien automatisch der zusätzliche Button **„X Teile zusammenfügen“** (`ft.Icons.MERGE_TYPE`).
  - Sowohl der asynchrone Pfad (`_finish_recording_keep_action_async`) als auch der synchrone Pfad (`_finish_recording_keep_action_sync`) unterstützen die Aktion `concat`: Die Teile werden zusammengeführt, Zwischen-Parts bereinigt, Kachel-Quellen auf die Gesamtdatei aktualisiert und das 4K-Downscaling angestoßen.
  - Neuer Integrations- & Dialog-Test [`tests/player/test_recording_concat.py`](../../tests/player/test_recording_concat.py) (`2/2 passed`).

## 2026-10-16 (Neue Testbereiche & Härtung: FFmpeg Trim-Integration, Multi-Stream Audio & Reconnect-Chaos)

- **FFmpeg Concat- & Trim-Integrationstest ([`tests/runtime/test_video_trim_integration.py`](../../tests/runtime/test_video_trim_integration.py)):**
  - Synthetische Testvideogenerierung via FFmpeg (`testsrc` und `sine`) mit fixer GOP-Größe (`-g 25`) für exakte Keyframe-Schnitte.
  - Physische Ausführung von `_trim_video_impl` und `calculate_remove_intervals` im Standard- und Invertierungs-Modus (`keep`).
  - Verifikation der physischen Dateiexistenz, Dateigröße und Dauer via `probe_duration`.
- **Bugfix Entdeckt durch Integrationstest ([`src/runtime/video_trim.py`](../../src/runtime/video_trim.py)):**
  - FFmpeg verlangt beim Concat-Demuxer eine gültige Dateiendung (z. B. `.mp4`) am Ausgabepfad, um das Container-Format abzuleiten.
  - Das vorherige Schema `.{name}.tmp-{pid}-{uuid}` wurde durch `.{stem}.tmp-{pid}-{uuid}{suffix}` ersetzt, womit der Fehler `Unable to choose an output format` (Exitcode 4294967274) behoben wurde.
- **Multi-Stream Audio-State & Grid-Fokus ([`tests/player/test_audio_focus_contracts.py`](../../tests/player/test_audio_focus_contracts.py)):**
  - Vertragstests für die Multi-Kachel-Audioarchitektur:
    - Unabhängige Mute-Umschaltung ohne Seiteneffekte auf parallele Kacheln.
    - Korrekte proportionale Master-Lautstärke-Berechnung ($V_{eff} = (V_p \cdot V_m) / 100$).
    - Automatisches Stummschalten beim Setzen der Lautstärke auf 0.
    - Exklusives Audio-Solo (`_audio_solo_player`): Schaltet den Ziel-Slot an und alle übrigen Grid-Slots stumm.
- **Network-Dropout & Chaos-Simulation für den Reconnect-Manager ([`tests/player/test_reconnect_resilience.py`](../../tests/player/test_reconnect_resilience.py)):**
  - Flapping-Network-Simulation mit aufeinanderfolgenden transienten Socket-/DNS-Fehlern über die 3 Backoff-Stufen (1/3, 2/3, 3/3).
  - Verifikation des sofortigen Abbruchs bei terminalen Fehlern (Stream offline) ohne unnötige Retry-Schleifen.
  - Verifikation der Wiederherstellung bei Reconnection-Erfolg mit Zähler-Reset und neuer Playlist-Zuweisung.

## 2026-10-16 (AV-Sync Härtung, EOF-Overlay-Entkopplung bei Pufferwiedergabe & Erweiterte Trimfunktion)

- **AV-Sync Härtung für separate HLS Audio/Video-Playlists ([`src/runtime/hls_download.py`](../../src/runtime/hls_download.py)):**
  - FFmpeg-Muxing-Pipeline für getrennte Audio-/Video-Streams gegen Timestamp-Drift und initialen Startzeit-Versatz gehärtet:
    - `-fflags +genpts+discardcorrupt`
    - `-af aresample=async=1000:min_hard_comp=0.100000:first_pts=0`
  - Verifier-Assertion in [`tests/verify_player_grid.py`](../../tests/verify_player_grid.py) aktualisiert.

- **Entkoppeltes Status-Overlay & Dezentes Kachel-Badge ([`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py), [`src/ui/player_card_builder.py`](../../src/ui/player_card_builder.py), [`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py), [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Wenn ein Live-Stream offline geht oder in eine Private Show wechselt, während eine Aufnahme/Pufferdatei noch aktiv abgespielt wird (`playing == True`), bleibt das Vollbild-Overlay unsichtbar (`visible = False`).
  - Das Kachel-Badge wechselt dezent auf `LIVE ➔ OFFLINE` bzw. `LIVE ➔ PRIVATE` (Bernstein `#78350F` / `AMBER_400` mit erklärendem Tooltip).
  - Das finale Vollbild-Overlay `STREAM BEENDET` wird erst eingeblendet, wenn der Abspielkopf tatsächlich das echte Dateiende (EOF) erreicht hat.
  - Test-Erweiterung in [`tests/player/test_stream_lifecycle.py`](../../tests/player/test_stream_lifecycle.py) (`6/6 passed`).

- **Erweiterte manuelle Trimfunktion mit Multi-Intervallen & Modus-Auswahl ([`src/runtime/video_trim.py`](../../src/runtime/video_trim.py), [`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py)):**
  - Neue Hilfsfunktion `calculate_remove_intervals(total_duration, intervals, mode="remove"|"keep")` für Validierung, Sortierung, Verschmelzen überlappender Abschnitte und automatische Invertierung bei Highlight-Auswahl (*„Nur Abschnitte behalten“*).
  - Dialog `open_manual_trim_dialog()` runderneuert:
    - Dynamische Zeilen für beliebig viele Schnitt-Intervalle (Start/Ende).
    - Übernahme der aktuellen Abspielposition per Klick auf das Timer-Icon.
    - Modus-Auswahl: *„Nur Abschnitte behalten“* vs. *„Abschnitte entfernen“*.
    - Verlustfreier Stream-Copy-Export via FFmpeg ohne Neukodierung mit Live-Rückmeldung im Dialog.
  - Neuer dedizierter Unit-Test [`tests/player/test_manual_trim.py`](../../tests/player/test_manual_trim.py) (`4/4 passed`).

## 2026-10-16 (Abschluss Gesamthärtung aller Test-Suiten: 458/458 Pytest-Fälle & Verifier 100% grün)

- **Behebung von 7 Pytest-Fehlern nach Modularisierung**:
  - [`tests/test_source_quality.py`](../../tests/test_source_quality.py): Vollständige Docstrings für `__init__` in [`DownloadProcessLauncher`](../../src/downloader/download_process_launcher.py), [`GrowingFileManager`](../../src/player/growing_file_manager.py), [`HlsStreamResolver`](../../src/player/hls_stream_resolver.py), [`StreamReconnectManager`](../../src/player/stream_reconnect_manager.py) sowie `_watch_proc_exit` und `_delayed_hide` ergänzt.
  - [`tests/ui/test_packet4_shortcuts_and_drag_drop.py`](../../tests/ui/test_packet4_shortcuts_and_drag_drop.py): Assertion an aktuelle deutsche UI-Kategorien angepasst (`Hilfe & Support` sowie `Quellen & Dateien`).
  - [`tests/ui/test_ui_improvements.py`](../../tests/ui/test_ui_improvements.py): `TestHlsResolutionFilter` an das modulare `HlsStreamResolver`-Objekt angebunden und Test-Mocks entkoppelt.
  - [`tests/unit/test_core.py`](../../tests/unit/test_core.py): `test_spawn_supervised_process_handles_assign_failure` gehärtet, um auch bei verschachtelten Subprozess-Kaskaden im Gesamttestlauf stabil zu bleiben.
  - [`tests/player/test_player_grid_multi_stream.py`](../../tests/player/test_player_grid_multi_stream.py): Automatische Aufnahme für Dummy-Stream-Tests im Test-Grid deaktiviert (`auto_record_enabled = False`), um Seiteneffekte mit parallelen Subprozess-Tests zu eliminieren.
- **Verifikationsergebnis**:
  - `pytest tests/`: **458 / 458 passed** (100 %).
  - `tests/verify_player_grid.py`: **ALL PASS**.
  - `tests/verify_ui_contracts.py`: **2 / 2 passed**.

## 2026-10-16 (Test-Suite-Härtung: Invarianten-Prüfungen & UI-Vertragstests gegen Scheinerfolge)

- **Ursachenanalyse „Schein-PASS“ (`verify_player_grid.py`):**
  - `verify_player_grid.py` mockt Flet global (`sys.modules.setdefault("flet", MagicMock())`). Dadurch wurden Widget-Eigenschaften und Event-Handler auf Mock-Objekten nie gegen echte UI-Klassen geprüft.
  - Frühere Tests prüften oft nur ein positives Symptom (z. B. „Grid ist leer“), aber keine Invarianten (z. B. „Darf `_shutdown_started` gesetzt sein?“).
- **Härtung von [`tests/verify_player_grid.py`](../../tests/verify_player_grid.py):**
  - `_test_stop_all_clears_grid_without_triggering_shutdown`: Prüft strikt, dass `stop_all()` `_shutdown_started == False` belässt und Menüs aktiv bleiben.
  - `_test_player_card_builder_pause_overlay_is_clickable`: Prüft, dass das Pause-/Status-Overlay einen echten `on_click`-Handler besitzt.
  - `_test_open_file_in_explorer_uses_select_flag`: Prüft, dass Windows Explorer mit `/select` und dem tatsächlichen Dateipfad aufgerufen wird.
  - `_test_player_card_menu_has_bidirectional_speed_controls`: Prüft, dass im Kachelmenü sowohl `+` als auch `-` Geschwindigkeitsregler existieren.
- **Neue Vertragstest-Suite [`tests/verify_ui_contracts.py`](../../tests/verify_ui_contracts.py):**
  - Importiert echte Flet-Module (ohne globales Mocking) und prüft UI-Verträge direkt:
    - F1-Hilfedialog: Validiert alle dokumentierten Tastenkürzel (z. B. Leertaste, M, C, R, D, F11, Ziffern 1–9) dagegen, ob sie im echten globalen Keyboard-Event-Handler implementiert sind.
    - Kachelbau: Baut echte Flet-Container auf und verifiziert die Klickbarkeit (`on_click is not None`) des Status-Overlays.
- **Bugfix entdeckt durch Test-Härtung ([`src/ui/player_card_builder.py`](../../src/ui/player_card_builder.py)):**
  - Variable `more_actions_btn` wurde im Kachelbau vorab initialisiert (`more_actions_btn = None`), wodurch ein potentieller `UnboundLocalError` im Player-Only-Modus behoben wurde.

## 2026-10-16 (Core-Mixin-Modularisierung Pakete A, B, C, D & E: DownloadPanel, GrowingFile, HlsResolver, ProcessLauncher & ReconnectManager)

- **Paket E: Stream-Reconnect & Countdown Entflechtung ([`src/player/stream_reconnect_manager.py`](../../src/player/stream_reconnect_manager.py), [`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)):**
  - Concurrency-Semaphor (`get_reconnect_semaphore`), Task-Dispatching (`dispatch_stream_reconnect_task`) und asynchroner Reconnect-Loop (`async_reconnect_stream_task`) samt Countdown-Planung aus `player_state_mixin.py` in [`StreamReconnectManager`](../../src/player/stream_reconnect_manager.py) ausgelagert.
  - [`player_state_mixin.py`](../../src/player/player_state_mixin.py) delegiert über `_stream_reconnect_manager` transparent weiter.
  - Neuer Unit-Test [`tests/player/test_stream_reconnect_manager.py`](../../tests/player/test_stream_reconnect_manager.py) (`3 passed`) und Reconnect-Suite `test_stream_reconnect_nonblocking.py` (`13 passed`).

- **Paket C: HLS Master Playlist & Variantenauflösung ([`src/player/hls_stream_resolver.py`](../../src/player/hls_stream_resolver.py), [`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py)):**
  - Playlist-Parsing, Bandbreiten-Vergleich und Filterung auf Mindestauflösung (1080p) in [`HlsStreamResolver`](../../src/player/hls_stream_resolver.py) ausgelagert.
  - [`player_sources_mixin.py`](../../src/player/player_sources_mixin.py) delegiert über `_hls_resolver` transparent weiter.
  - Neuer Unit-Test [`tests/player/test_hls_stream_resolver.py`](../../tests/player/test_hls_stream_resolver.py) (`4 passed`).
- **Paket D: Download-Prozess-Start ([`src/downloader/download_process_launcher.py`](../../src/downloader/download_process_launcher.py), [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - Fensterloser Start von Worker-Subprozessen (`dl_cb` Recorder, HLS Download, Video-DL), Ausgabepfad-Vorbereitung und Start-Key-Absicherung in [`DownloadProcessLauncher`](../../src/downloader/download_process_launcher.py) ausgelagert.
  - [`player_download_mixin.py`](../../src/player/player_download_mixin.py) delegiert über `_download_process_launcher` transparent weiter.
  - Neuer Unit-Test [`tests/downloader/test_download_process_launcher.py`](../../tests/downloader/test_download_process_launcher.py) (`3 passed`).

- **Paket A: Download-Panel-UI Entflechtung ([`src/ui/download_panel_builder.py`](../../src/ui/download_panel_builder.py), [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - Tabellenbau (`build_download_rows`), Zellen- und Button-Erstellung (`create_action_button`, `create_cell`, `create_file_cell`) in dedizierte Klasse [`DownloadPanelBuilder`](../../src/ui/download_panel_builder.py) ausgelagert.
  - [`player_download_mixin.py`](../../src/player/player_download_mixin.py) um UI-Rendering entlastet; Lazy-Property `self._download_panel_builder` delegiert 100 % abwärtskompatibel.
  - Neuer Unit-Test [`tests/player/test_download_panel_builder.py`](../../tests/player/test_download_panel_builder.py) (`5 passed`).
- **Paket B: Growing-File & Segment-Handoff Entflechtung ([`src/player/growing_file_manager.py`](../../src/player/growing_file_manager.py), [`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py)):**
  - Part-Auflösung (`resolve_growing_file_for_output`), Prefetching (`prefetch_growing_files`), EOF-Nähe-Prüfung (`has_entry_near_part_eof`) und Player-Aktualisierung (`refresh_growing_file_players`) in [`GrowingFileManager`](../../src/player/growing_file_manager.py) extrahiert.
  - [`player_sources_mixin.py`](../../src/player/player_sources_mixin.py) um rund **370 Zeilen** Verschlankt; Delegatoren erhalten die bestehende API transparent aufrecht.
  - Neuer Unit-Test [`tests/player/test_growing_file_manager.py`](../../tests/player/test_growing_file_manager.py) (`5 passed`).
- **Verifikation:**
  - `pytest tests/player/test_growing_file_manager.py tests/player/test_download_panel_builder.py tests/player/test_stream_lifecycle.py`: **15/15 PASS**.
  - `verify_player_grid.py`: **100 % ALL PASS**.

## 2026-10-16 (Punkt 43 Kachelbau-Entflechtung, Klick-Play/Pause, Stop-All Fix, Bidirektionales Tempo & Explorer-Selektion)

- **Entflechtung `player_render_mixin.py` (Punkt 43 abgeschlossen) ([`src/ui/player_card_builder.py`](../../src/ui/player_card_builder.py), [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Kachelbau (`build_player_card`) und responsive Skalierung (`scale_card_controls`) in die neue Klasse [`PlayerCardBuilder`](../../src/ui/player_card_builder.py) ausgelagert.
  - [`player_render_mixin.py`](../../src/ui/player_render_mixin.py) um **537 Zeilen** verschlankt; Lazy-Property `self._card_builder` delegiert transparent mit 100 % Rückwärtskompatibilität.
  - Neuer isolierter Unit-Test [`tests/player/test_player_card_builder.py`](../../tests/player/test_player_card_builder.py) (`3 passed`).
- **Klick-Play/Pause Stabilität ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Behoben: Beim Pausieren fing das sichtbare `status_overlay` ("Pausiert") Klicks ab, sodass erneuter Klick kein Play auslöste. `status_overlay` erhielt ebenfalls den `on_click`-Handler für nahtloses Weiterspielen.
- **Header-Button „Alle Streams beenden“ (`stop_all`) repariert ([`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py)):**
  - Behoben: `stop_all` setzte fälschlicherweise `_shutdown_started = True` und deaktivierte Header-Menüs dauerhaft. Dies wurde entfernt; das Grid leert sich sauber und alle Menüs bleiben sofort bedienbar.
- **Bidirektionale Tempo-Regelung ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py), [`src/player/player_grid.py`](../../src/player/player_grid.py)):**
  - Kontextmenü `...` um Schaltflächen `–` (Langsamer -0.25x) und `+` (Schneller +0.25x) ergänzt; Zeile klickt weiterhin zyklisch durch.
  - Tastatur-Shortcuts `[` (Tempo verringern) und `]` (Tempo erhöhen) hinzugefügt.
- **Explorer-Button Präzisierung ([`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - Unterstützung für relative Ausgabepfade und segmentierte `.part`-Dateien; markiert die Datei verlässlich im Windows Explorer (`explorer /select, <Pfad>`) und meldet den exakten Pfad in der Statusleiste.
- **Hotkeys synchronisiert ([`src/ui/player_dialogs_mixin.py`](../../src/ui/player_dialogs_mixin.py)):**
  - Hilfe-Dialog (`F1`) mit allen Tastenkürzeln (`Strg+O`, `Strg+L`, `Strg+W`, `Strg+,`, `[ / ]`, Leertaste/K) synchronisiert.
- **Verifikation:**
  - `pytest tests/player/test_player_card_builder.py`: **3/3 PASS**.
  - `pytest tests/player/test_packet1_player_card_controls.py tests/player/test_keyboard_hover_controls.py`: **33/33 PASS**.
  - `verify_player_grid.py`: **100 % ALL PASS**.
  - `check_flet_api.py`: **100 % ALL PASS**.

## 2026-10-16 (Web-UI Tag-Quickbar & Autocomplete, Reaktiver Push-Watcher, Loop-Entlastung & Hover-Stabilität)

- **Hover-Flackern behoben ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py), [`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py)):**
  - Dem `bottom_overlay` wurde ein eigener `on_hover`-Handler zugewiesen, sodass der Mausübergang auf Buttons oder Slider nicht als Leave interpretiert wird.
  - 350-ms-Entprellung (Grace-Period) eingeführt, um ein Ausblenden der Leiste bei schnellen Cursorbewegungen zuverlässig zu unterbinden.
- **Web-UI: Tag-Quickbar & Autocomplete-Sortierung ([`src/roomcards/web/index.html`](../../src/roomcards/web/index.html), [`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)):**
  - Tag-Quickbar auf maximal 7 Top-Tags begrenzt; redundanter Button `+ Mehr` entfernt.
  - Tag-Dropdown im Autocomplete-Container (`.tag-input-container`) wird nun strikt alphabetisch (`localeCompare`) sortiert.
- **Reaktive Push-Architektur (Phase 3 & 4) ([`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - **Punkt 1 (Prozess-Watcher):** Bei Download-Start überwacht ein Daemon-Thread via `proc.wait()` die Prozessbeendigung und stößt sofort reaktiv `refresh_downloads()` an, anstatt auf den 1-Sekunden-Timer zu warten.
  - **Punkt 2 (Loop-Entlastung):** `_download_refresh_loop()` überspringt `refresh_downloads()` und wachsende Datei-Scans, wenn weder aktive Downloads noch Live-Cache-Puffer vorliegen.
- **Tempo-Umschaltung ins Kontextmenü verlagert ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Standalone-Badge aus der Kachel-Steuerleiste entfernt; Tempo-Umschaltung samt dynamischer Stufenanzeige (`Tempo umschalten (1.25x)`) vollständig im `...`-Menü verankert.
- **Verifikation:**
  - `verify_web_ui.py` (Playwright Browser Tests): **100 % ALL PASS**.
  - `verify_player_grid.py`: **100 % ALL PASS**.
  - `pytest tests/player/test_packet1_player_card_controls.py`: **6/6 PASS**.

## 2026-10-16 (Player-Kachel Menüs, Unmute-Preserve, Kachel-Klick, Kompaktes Menü, Explorer-Button & Slider-Skalierung)

- **Kontextmenü (`...`) & Aktionen repariert ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Parameter `source` und `original_src` werden nun direkt an `_build_player_action_menu_items()` übergeben, sodass *„In separatem Fenster öffnen“* und *„Ordner öffnen“* auch vor der Registrierung in `self.entries` zuverlässig erzeugt und aktiviert werden.
  - Das Kontextmenü zeigt für das Tempo dynamisch die aktuelle Geschwindigkeit an (z. B. `Tempo umschalten (1.25x)`).
  - Der redundante Standalone-Button im Kachel-Header wurde bereinigt.
- **Unmute-Lautstärke behält vorherige Position ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py), [`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)):**
  - Beim Muten wird die bisherige Lautstärke in `player_state["saved_volume"]` gesichert.
  - Beim Entstummen stellt der Player exakt diesen gespeicherten Wert wieder her (statt fälschlicherweise auf 100 % hochzuspringen).
- **Klick auf Kachel für Play/Pause & Pfeiltasten-Seek ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py), [`src/player/player_grid.py`](../../src/player/player_grid.py)):**
  - `on_tap=lambda: self._toggle_player_play_pause(entry_id)` direkt auf dem `hover_layer` (`GestureDetector`) registriert: Ein Klick auf das Video schaltet die Wiedergabe sofort um.
  - Pfeiltasten-Erkennung normalisiert String-Formate (`ArrowLeft`, `ARROW_LEFT`, etc.) und fällt auf den ersten aktiven Player zurück, wenn kein Hover aktiv ist.
- **Menü „Aktive Player“ komprimiert ([`src/ui/player_menu_builder.py`](../../src/ui/player_menu_builder.py)):**
  - Redundantes Label `Schließen:` entfernt; schlankes Format mit Quellenname und rotem `×` rechtsbündig.
- **Explorer-Button an fertigen Download-Zeilen ([`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - Neue Methode `open_download_folder(job)` öffnet und selektiert die Datei direkt im Windows Explorer (`explorer /select, <Pfad>`).
  - Einbindung des Icons `ft.Icons.FOLDER_OPEN` in den Tabellen-Reitern „Behalten“ und „Historie“.
- **Responsive Slider-Skalierung ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - `_scale_player_card_controls()` skaliert Kachel-Bedienelemente und Reglerknopf (`thumb_size = 9 * scale`), während der Lautstärkeregler exakt 120 Pixel breit bleibt.
- **Verifikation:**
  - `pytest tests/player/test_packet1_player_card_controls.py`: **6/6 PASS**.
  - `pytest tests/player/test_keyboard_hover_controls.py`: **27/27 PASS**.
  - `pytest tests/test_source_quality.py`: **4/4 PASS**.
  - `verify_player_grid.py`: **100 % ALL PASS**.

## 2026-10-16 (Roomcards Web-UI: Bereinigung 'Derzeit abgespielt', Entfernung HD-Sortierung & Hype-Metadaten)

- **Ausschluss lokaler Dateien aus 'Derzeit abgespielt' ([`src/player/room_keys.py`](../../src/player/room_keys.py)):**
  - In `entry_room_key()` und `download_job_room_key()` wird nun mittels `_is_chaturbate_source()` sichergestellt, dass ausschließlich Chaturbate-Streams als aktive Raumschlüssel registriert werden. Lokale Videodateien (`file://`, `.mkv`, etc.) erzeugen keine Phantom-Kacheln mehr unter „Derzeit abgespielt“.
- **Entfernung toter HD-Sortierung ([`src/roomcards/web/index.html`](../../src/roomcards/web/index.html), [`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)):**
  - Die Option „HD zuerst“ wurde aus dem Dropdown entfernt, da die Roomlist-API keine Auflösungsdaten liefert.
- **Trend / Hype-Berechnung & Metadaten ([`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)):**
  - Sortierung nach `trend` berechnet das Verhältnis aktueller Zuschauer zu Followern (`num_users / num_followers`) mit Fallback auf die Zuschauerzahl.
  - Auf jeder Raumkarte wird der Hype-Prozentsatz in den Metadaten visualisiert (z. B. `🔥 Hype 8.8%`).
- **Verifikation:**
  - `verify_player_grid.py`: **100 % ALL PASS**.
  - `pytest tests/unit/ tests/player/`: **155/155 PASS**.

## 2026-10-16 (Player-Controls Redesign, Manuelles Trimmen, Feste 16:9-Geometrie & SSD-Minimal-Logging)

- **Feste 16:9-Player-Begrenzung & randlose Kacheln ([`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py)):**
  - Die dynamische Verzerrung (`child_aspect_ratio` bis zu 2.1), die bei 2 Spalten schwarzen Leerraum rechts neben der Kachel erzeugte, wurde vollständig durch eine verbindliche Begrenzung auf **16:9** (`self.grid.child_aspect_ratio = 16 / 9`) ersetzt.
  - Gewährleistet auf Standard-Monitoren (16:9) sowie Ultrawide-Setups (21:9 / 32:9) eine bündige, randlose Darstellung jeder Kachel.
- **Kompakte Steuerleiste & dauerhaft sichtbarer Tempo-Zyklus ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - **Dauerhafte Sichtbarkeit:** Der Speed-Badge (`1x`, `1.25x`, etc.) ist nun standardmäßig immer sichtbar (`visible=True`), wodurch er direkt im Blickfeld liegt und per Einzelklick zyklisch weiterschaltet (`1.0x` $\rightarrow$ `1.25x` $\rightarrow$ `1.5x` $\rightarrow$ `2.0x` $\rightarrow$ `0.5x`).
  - **Schlanker Lautstärke-Slider:** Breite von 110px auf 75px gestrafft, damit die Leiste auch bei mehreren schmalen Kacheln nicht umbricht.
- **Crash-Schutz bei Einzelfenster („In neuem Fenster laden“) ([`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - In `_update_download_widgets_targeted()` schützt nun `if getattr(self, "player_only_mode", False): return` vor Zugriffen auf nicht-existente Menüleisten-Controls.
  - Defensives `try...except Exception: pass` um `ctrl.update()`, wodurch `RuntimeError: Control must be added to the page first` sicher abgefangen wird.
- **Echter Vollbildmodus ohne Windows-Titelleiste ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Beim Umschalten auf Vollbild wird die native Titelleiste ausgeblendet (`window.title_bar_hidden = True`) und beim Verlassen wiederhergestellt. Untere Bedienelemente werden dadurch nicht mehr am Bildschirmrand abgeschnitten.
- **Minimal-Logging zur SSD-Schonung (Lösung B) ([`src/runtime/dl_cb.py`](../../src/runtime/dl_cb.py)):**
  - Kontinuierliche FFmpeg-Fortschrittszeilen (`frame=... fps=... bitrate=...`) werden in `run_cmd_stream()` gedrosselt und nur noch alle 30 Sekunden ins Log geschrieben.
  - Meilensteine, Fehler und Silence-/Freeze-Erkennungs-Events bleiben zu 100 % unmittelbar erhalten. Reduziert I/O-Schreiblast drastisch.
- **Entlastung der Download-Schleife ([`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - Entfernen der Blockade `if getattr(self, "_active_dialog", None) is not None: continue`. Hintergrundprozesse laufen auch bei geöffneten Modaldialogen ungestört weiter.
- **Manuelles Video-Trim-Feature ([`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py), [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Neuer Dialog `open_manual_trim_dialog()`: Ermöglicht das Setzen beliebiger Start- und End-Schnittpunkte mit Button zur Übernahme der aktuellen Abspielposition (`position_ms`).
  - Führt verlustfreien Stream-Copy-Schnitt (`ffmpeg -c copy`) im Hintergrund aus und ist direkt über das Optionenmenü lokaler Videokacheln aufrufbar.
- **Verifikation:**
  - `check_flet_api.py`: **54/54 PASS**.
  - `pytest tests/player/test_packet1_player_card_controls.py`: **6/6 PASS**.
  - `pytest tests/ui/test_packet3_download_status_and_panel.py`: **4/4 PASS**.
  - `verify_player_grid.py`: **100 % ALL PASS**.

- **Entkopplung von Stream-Offline & Player-Wiedergabe ([`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py), [`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py), [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - **Weiterlauf der lokalen Aufnahme bis zum echten EOF:** Geht ein aktiver Stream offline (`ended`, `offline`, `private`, `password`), wird die Auto-Aufnahme im Hintergrund gestoppt (`_stop_auto_record_for_entry`), die laufende Player-Wiedergabe jedoch **nicht** abgewürgt. Der Player spielt die wachsende lokale Datei bzw. verbleibende Part-Dateien (`.partN` ➔ `.part(N+1)`) bis zum echten Dateiende (`EOF`) weiter.
  - **Pufferung & Part-Handoff bei Stream-Offline:** `_refresh_growing_file_players` und `_on_player_video_complete` überführen auch bei offline gegangenem Stream nahtlos in Folge-Parts, solange noch ungespieltes Videomaterial vorliegt.
  - **Kein automatisches Dialog-Aufpoppen bei Stream-Ende:** Weder beim Offline-Gehen noch beim Erreichen des finalen EOF poppt der Dialog „Aufnahme behalten oder löschen?“ automatisch auf. Nach Erreichen des Dateiendes pausiert das Video sauber und zeigt die Kachel-Überlagerung *„STREAM BEENDET“*.
- **Keep/Delete-Abfrage erst beim Schließen der Kachel ([`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py), [`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py)):**
  - Der Bestätigungsdialog für unbestätigte Aufnahmen (`pending_recording_job`) erscheint jetzt ausschließlich und gezielt, wenn der Nutzer die Kachel aktiv über den Schließen-Button schließt (`_remove_source_after_snapshot`) oder die gesamte PlayerGrid-Anwendung beendet (`close_window` / `_active_auto_record_entries`).
- **Roomcards Web-UI: Persistenz der Favoriten-Thumbnails ([`src/runtime/settings.py`](../../src/runtime/settings.py), [`src/roomcards/web_api.py`](../../src/roomcards/web_api.py), [`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js), [`src/roomcards/web/static/style.css`](../../src/roomcards/web/static/style.css)):**
  - Neuer Settings-Key `roomcard_favorite_thumbnails` in `DEFAULT_APP_SETTINGS` und `normalize_app_settings()` registriert.
  - Automatisches Caching des letzten bekannten Thumbnails beim Favorisieren, sodass auch offline befindliche Favoriten mit Bild und ansprechendem Offline-Placeholder in der Web-UI dargestellt werden.
- **Verifikation:**
  - `pytest tests/player/test_stream_lifecycle.py tests/player/test_stream_reconnect_nonblocking.py`: **18/18 PASS**.
  - `verify_player_grid.py`: **ALL PASS**.

## 2026-10-16 (Download-Lifecycle Optimierung: Beseitigung von Grid-Freezes)

- **Deaktivierung störender Modaldialoge (`download_prompt_on_complete`):**
  - Bestätigungsdialoge nach Download-Abschluss (`_show_download_complete_prompt`) bleiben standardmäßig in `settings.py` deaktiviert (`download_prompt_on_complete = False`).
  - Verhindert, dass Modaldialoge den UI-Fokus an sich reißen und `_download_refresh_loop` über `self._active_dialog` dauerhaft pausieren lassen.
- **Entlastung des Download-Refresh-Loops (`_download_refresh_loop` & `refresh_downloads` in [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - **Entkopplung von `has_active_dl`:** `page.update()` wird nicht mehr stur im 1-s-Takt aufgerufen, nur weil ein Download aktiv ist. `page.update()` triggert nun ausschließlich bei strukturellen Kachel- oder Linkänderungen (`entries_sig`).
  - **Gezielte Widget-Aktualisierungen (`_update_download_widgets_targeted`):** Bei laufenden Downloads (`update_page=False`) werden isoliert nur die betroffenen Status-Controls (Top-Speed, Volumen, Download-Status-Chip, Zusammenfassung, Fortschrittsbalken und Download-Liste) per Einzel-`.update()` aktualisiert. Der schwere Kachel-Tree des Video-Grids bleibt unberührt, wodurch Render-Freezes und Frame-Drops eliminiert werden.
- **Non-blocking Datei-Löschung (`_handle_download_prompt_response_sync` in [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - Synchrone Aufrufe von `_unlink_path_with_retries` wurden in einen Daemon-Thread (`_delete_files_in_background`) ausgelagert.
  - Ein kurzes Join-Timeout (0.5 s) bedient synchrone Aufrufer/Unit-Tests, verhindert aber das vollständige Blockieren des UI-Threads bei hartnäckigen Windows-Dateisperren (`[WinError 32]`).
  - Kacheln entkoppeln sofort ihre Referenz (`entry["file_path"] = None`), sodass das Grid flüssig weiterläuft.
- **Verifikation:**
  - `verify_player_grid.py`: **ALL PASS**.
  - `pytest tests/unit/test_recording_actions.py`: **29/29 PASS**.

## 2026-10-16 (Proaktives Architektur- & Resilienz-Audit II — Feinhärtung K-1 bis G-7)

- **Kritische Fixes: mpv-Dateihandle-Flush & Dialog-Warteschlange ([`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py), [`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py)):**
  - **K-1, M-5 & G-2 (`_safe_video_stop` / `_stop_players_for_file_sync`):** Expliziter `video.update()`-Flush unmittelbar nach `video.playlist = []`, ergänzt durch `video.stop()` (1,5 s Timeout), 50 ms Yield (`await asyncio.sleep(0.05)`) und strukturiertes Fehler-Logging. Verhindert `[WinError 32]` beim Löschen/Umbenennen während geöffneter Modaldialoge.
  - **K-2 (`_show_dialog` / `_close_dialog`):** Einführung einer FIFO-Warteschlange `self._pending_dialogs` für gleichzeitige Modaldialoge (z. B. zwei zeitgleich endende Streams) sowie Reset von `self._active_dialog = None` bei fehlschlagendem `show_dialog`, damit `_download_refresh_loop` niemals dauerhaft stehenbleibt.
- **Hohe Priorität: Crash-sicheres fMP4, Hintergrund-Probing & State-Guards ([`src/runtime/hls_download.py`](../../src/runtime/hls_download.py), [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - **H-1 & M-3 (HLS-Container & Freeze-Schutz):** Umstellung von `-movflags +faststart` auf fragmentiertes MP4 (`+frag_keyframe+empty_moov+default_base_moof`), sodass durch den Stall-Watchdog gekillte Aufnahmen abspielbar bleiben; bei Freeze/Silence-Abbruch wird die Datei in `<stem>.suspect.mp4` umbenannt statt gelöscht.
  - **H-2 (`_probe_job_duration`):** Auslagerung von `probe_duration(output_file)` (bis 3,0 s `ffmpeg`-Scan) nach Download-Abschluss in einen dedizierten Daemon-Thread.
  - **H-3 (`_download_update_guard` & In-Place-Slicing):** Non-blocking `threading.Lock`-Guard verhindert reentrante/parallele Ausführungen von `_update_download_states`; `self.active_downloads[:] = still_active` mutiert die Liste in-place.
  - **H-4 & G-6 (Auto-Reconnect & Auto-Play):** `retry_count` wird beim Auto-Reconnect auf den neu gestarteten Job übertragen und der tote Alt-Job entfernt; Einrückungsfehler vor `self._auto_play_download_in_player(job)` behoben.
- **Mittlere & Geringe Priorität: Async-I/O, Job-Object-Vollabdeckung & Schema-Parität:**
  - **M-1 (`_prompt_keep_or_delete_recording_async`):** Dateisuche (`_find_recording_files`, `stat`) vor Dialogöffnung via `await asyncio.to_thread(...)` entkoppelt ([`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py)).
  - **M-2 (Job-Object-Abdeckung):** Verbleibende `subprocess.Popen`-/`subprocess.run`-Aufrufe in `player_download_mixin.py`, `room_playback.py` und `video_trim.py` auf `spawn_supervised_process` bzw. `run_supervised_process` umgestellt.
  - **M-4 & G-1 (`_prefetch_growing_files` & `_has_entry_near_part_eof`):** `st_size`-Prefetch im Worker-Thread und adaptives 1,0s-Polling nahe `.partN`-EOF in [`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py).
  - **G-3, G-4, G-5 & G-7 (`settings.py`, Mixins & Docs):** `roomcard_feed_url`, `roomcard_keywords`, `roomcard_tags` und `roomcard_tag_match_mode` in `DEFAULT_APP_SETTINGS` ergänzt; Fehler-Logging in `_atomic_write_json`; persistente `_download_state_lock`-Initialisierung via `setdefault`; Aktualisierung aller Referenzdokumente.
- **Verifikation:**
  - Gezielte Pytest-Suite (inkl. 6 neuer Unit-Tests für K-1, K-2, H-1, H-3, M-3): **69/69 PASS**.
  - `verify_player_grid.py`: **ALL PASS**.

## 2026-10-16 (Vollständige Umsetzung Resilienz- & Architektur-Audit: Phasen 1 bis 4)

- **Phase 1: HLS-Watchdog & State-Synchronisation ([`src/runtime/hls_download.py`](../../src/runtime/hls_download.py), [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - **HLS-Stall-Watchdog & Pipe-Cleanup (K1):** `subprocess.Popen` in `download_master_playlist_async` strikt mit `try ... finally` gekapselt. Im `finally` wird `process.kill()`, kooperatives `process.wait(1.0)` und `stderr.close()` garantiert. FFmpeg mit `-rw_timeout 15000000` (15s) gegen Socket-Hänger gehärtet; 30s-Watchdog bricht bei Dateistagnation kontrolliert ab; RAM-Puffer via `deque(maxlen=2000)` geschützt; Win32 Job Object Bindung sichergestellt.
  - **Thread-Safe State & Race-Condition-Schutz (H3):** Reentrantes Lock `_download_state_lock` für `active_downloads` und `completed_downloads` eingeführt. Snapshot-Isolation (`list(...)`) vor Iterationen verhindert `RuntimeError: list changed size`. Atomarer `stop_requested`-Guard gegen redundante Beendigungs-Threads bei schnellen Klicks.
- **Phase 2: Non-blocking Unlink & mpv-Safe-Stop ([`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py), [`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py), [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - **Non-blocking Retries (H1):** `_unlink_path_with_retries_async` und `_rename_path_with_retries_async` warten bei Windows-Dateisperren (`[WinError 32]`) kooperativ via `await asyncio.sleep(0.1)` bis zu 1.5s, ohne den UI-Eventloop einzufrieren. Dialog-Aktionen laufen entkoppelt via `page.run_task`.
  - **mpv-Freigabeprüfung vor File-Ops (H2):** Vor dem Löschen oder Umbenennen (`.partN` → `.mp4`) werden Kacheln via `_stop_players_for_file_async` und `_cancel_growing_monitor` gestoppt (`video.playlist = []`). Robuste URI-Erkennung (2/3 Slashes, URL-Encoding, UNC) in `_entry_matches_file`. Fehler beim Rename werden im Status gemeldet statt stumm verschluckt.
- **Phase 3: Win32 Job Object Wrapper, atomare Settings & Logs ([`src/runtime/core.py`](../../src/runtime/core.py), [`src/runtime/settings.py`](../../src/runtime/settings.py), [`src/runtime/video_converter.py`](../../src/runtime/video_converter.py)):**
  - **Universeller Job Object Wrapper (M1):** `spawn_supervised_process` und `run_supervised_process` in `core.py` implementiert; bindet alle Hilfsprozesse (Preview-Streams, Roomcards-Server, 4K-Downscaler, Trimmer) atomar an das Win32 Job Object.
  - **Kollisionsfreie Settings (M3):** Eindeutige temporäre Dateinamen mit PID und Nanosekunden-Zeitstempel (`tmp.{pid}_{timestamp}`) in `_atomic_write_json`. Thread-Sicherheit unter `_SETTINGS_LOCK`.
  - **4K-Downscale Koordination (M2):** Blindes `time.sleep(3.0)` entfernt; Vorabprüfung auf freie Player-Handles und Rollback-Schutz auf Originaldatei (`.4k_bak`) bei Umbenennungsfehlern.
  - **Strukturierte Logs für stumme Exceptions (M4):** `append_runtime_log("system_resilience", ...)` bzw. `"player_flow"` in `_download_refresh_loop`, `_dispatch_finalize_recording_task` und `close_window` integriert.
- **Phase 4: Code-Hygiene, Timeouts & Callbacks ([`src/ui/player_dialogs_mixin.py`](../../src/ui/player_dialogs_mixin.py), [`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py), [`src/roomcards/preview_stream.py`](../../src/roomcards/preview_stream.py)):**
  - **Mock-Bereinigung (G1):** Dynamischer Import von `unittest.mock.MagicMock` im Produktivcode entfernt; Typisierungen bereinigt.
  - **Ereignisbasierte Duplikat-Bestätigung (G2):** Blockierendes `answered.wait(30)` durch non-blocking `on_choice`-Callback abgelöst.
  - **Teardown-Deadline (G3):** Kooperative Join-Frist für Terminierungs-Threads auf 3.0s angehoben für sichere Video-Header-Finalisierung (Moov-Atom).
  - **Entkopplung Vorschau-Stop (G4):** `stop_async()` und `stop(wait=False)` verhindern Ruckler beim schnellen Durchscrollen von Raumkarten.
- **Verifikation:**
  - `pytest tests/unit/ tests/roomcards/ tests/ui/ tests/test_source_quality.py`: **137/137 PASS** (100%).
  - `verify_player_grid.py`: **ALL PASS** (57/57 Prüfungen erfolgreich).
  - `check_flet_api.py`: **53/53 OK**.

## 2026-10-15 (Laufzeit-Härtung Phasen 2–5: Stream-Ende Lifecycle, Windows Job Objects, I/O-Entlastung & FA-PL-12c)

- **Phase 2: Stream-Ende Lifecycle & Freeze-Entkopplung ([`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)):**
  - **Timeout-sicherer Video-Stop:** `_safe_video_stop` mit striktem `asyncio.wait_for(timeout=1.5)` gekapselt.
  - **Sofortige Windows Dateisperren-Freigabe:** Vor dem Pause-Aufruf wird `video.playlist = []` zugewiesen, sodass wachsende `.mkv`-Dateien sofort freigegeben werden.
  - **Entkopplung der Finalisierung:** `_dispatch_finalize_recording_task` entkoppelt `_finalize_or_prompt_recording` per `asyncio.create_task` vom periodischen Stream-Prüfloop.
- **Phase 3: Windows Job Objects & Exit-Härtung ([`src/runtime/core.py`](../../src/runtime/core.py), [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py), [`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py)):**
  - **Windows Job Object mit `KILL_ON_JOB_CLOSE`:** In `src/runtime/core.py` implementiert via `ctypes` (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` / `0x2000`). Kindprozesse von `ffmpeg.exe` und `yt-dlp.exe` werden bei Absturz oder Beenden des Elternprozesses automatisch durch das Betriebssystem geschlossen (keine Zombie-Prozesse mehr).
  - **Automatische Zuweisung:** Alle in `_append_download_job` registrierten Worker-Prozesse werden dem Job Object zugewiesen.
  - **Kooperativer Exit:** In `_finish_closing_window` werden Terminierungs-Threads vor dem Schließen des Fensters mit bis zu 1,5 s gebündelt abgewartet (`join`).
- **Phase 4: Event-Loop Platten-I/O Entlastung & Part-Wechsel-Handoff ([`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py), [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - **Auslagerung blockierender Platten-I/O:** `_prefetch_growing_files` und `_resolve_growing_file_for_output` verlagern Dateisuchen (`stat`, `iterdir`) via `asyncio.to_thread` aus dem Flet-UI-Loop.
  - **Prüfintervall gedrosselt:** Prüfung wachsender Dateien auf 5 Sekunden gedrosselt (`_refresh_growing_file_players_async`).
  - **Automatischer Part-Handoff:** Bei Erreichen des Dateiendes (`GROWING_EOF_TOLERANCE_MS`) einer segmentierten Aufnahme (`.part1.mkv`) schaltet der Player nahtlos auf die nächste Folgepartie (`.part2.mkv`) um, ohne stehenzubleiben.
- **Phase 5: Spezifikationsabgleich, Mixin-MRO & Test-Harmonisierung ([`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py), [`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py), [`docs/active/FUNKTIONALE_ANFORDERUNGEN.md`](FUNKTIONALE_ANFORDERUNGEN.md)):**
  - **Strikte 2K/1080p Prüfung ohne Sub-1080p Fallback (FA-PL-12c):** In `_resolve_hls_master_playlist` wurde der veraltete Fallback auf 720p/480p entfernt; bei Fehlen qualifizierender Varianten wird `RuntimeError` geworfen.
  - **Test-Aktualisierung:** `test_fallback_to_best_when_no_1080p` in `tests/ui/test_ui_improvements.py` prüft nun korrekt auf den Fehlerfall.
  - **MRO-Architektur:** `_remove_entry_from_layout` aus `player_sources_mixin.py` nach `src/ui/player_window_mixin.py` verschoben und Mixin-Typings harmonisiert.
  - **Textbereinigung:** Veraltetes Textrelikt in Zeile 82 von `FUNKTIONALE_ANFORDERUNGEN.md` bereinigt.
- **Verifikation:**
  - `run_headless_checks.ps1`: **100% ALL PASS** (Pytest, Flet API, PlayerGrid Verifier, Playwright Web-UI).

## 2026-10-15 (Laufzeit-Härtung Phase 1: HLS OS-Pipe-Deadlock Fix & Snapshot-Archivierung)

- **Behebung des OS-Pipe-Deadlocks im HLS-Downloader ([`src/runtime/hls_download.py`](../../src/runtime/hls_download.py)):**
  - In `subprocess.Popen` wurde `stdout=subprocess.DEVNULL` gesetzt (zuvor `subprocess.PIPE`). Da der HLS-Downloader nur `stderr` für Status- und Fehleranalysen zeilenweise ausliest, lief der Windows-Kernel-Pipe-Puffer für `stdout` (4–64 KB) voll und fror FFmpeg-Downloads unwiderruflich ein.
- **Sichere Archivierung des Snapshot-Features gemäß Regel 4 ([`alt/unused_src_20261015/snapshot_feature.py`](../../alt/unused_src_20261015/snapshot_feature.py)):**
  - `_take_player_snapshot` wurde aus [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py) entfernt und nach `alt/unused_src_20261015/snapshot_feature.py` archiviert.
  - Dokumentiert in [`alt/unused_src_20261015/README.md`](../../alt/unused_src_20261015/README.md) und [`README.md`](../../README.md).
  - Beseitigung der Flet-Thread-Safety-Verletzung (`self.page.update()` direkt aus separatem OS-Thread).
  - Shortcut `C` in [`src/player/player_grid.py`](../../src/player/player_grid.py) und Aktionsbuttons/Menüeinträge in `player_render_mixin.py` entfernt.
  - Shortcut-Kategorie in [`src/ui/player_dialogs_mixin.py`](../../src/ui/player_dialogs_mixin.py) zu *„Aufnahme & Tools“* harmonisiert.
- **Test-Bereinigung & Verifikation:**
  - Veraltete Snapshot-Tests in [`tests/player/test_packet1_player_card_controls.py`](../../tests/player/test_packet1_player_card_controls.py) entfernt und Kategorie-Titelprüfung in [`tests/ui/test_packet4_shortcuts_and_drag_drop.py`](../../tests/ui/test_packet4_shortcuts_and_drag_drop.py) angepasst.
  - `verify_player_grid.py`: `[RESULT] ALL PASS`.
  - Pytest: 10/10 Tests in den betroffenen Modulen grün.

## 2026-10-15 (Stream-Ende Freeze- & Crash-Behebung, Flutter-MediaKit Null-Check Fix & Modaldialog-Härtung)

- **Behebung des Flutter Dart Null-Assertions-Absturzes (`Null check operator used on a null value` / `0xc0000005`) ([`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)):**
  - **`_safe_video_stop(video)` eingeführt:** Beim endgültigen Stream-Ende wird nicht mehr das native `video.stop()` aufgerufen, da dieses in `flet_video` (media_kit/libmpv) die Textur und den Controller zerstört und beim nächsten Flutter-Repaint einen fatalen `Null check operator used on a null value`-Absturz auslöst. Stattdessen setzt `_safe_video_stop` `video.autoplay = False`, pausiert die Wiedergabe (`_safe_video_pause`) und leert die Playlist (`video.playlist = []`), wodurch alle Windows-Dateisperren freigegeben werden, während das Widget intakt bleibt.
  - **Monitor-Cancellation beim Auto-Ende:** `_cancel_growing_monitor(entry)` wird nun auch beim automatischen Reconnect-Ausstieg aufgerufen (zuvor nur beim manuellen `remove_source`).
  - **Markierung als beendet:** `entry["stream_ended"] = True` und `player_state["playing"] = False` verhindern nachfolgendes Re-Triggering oder IPC-Polling an toten Kacheln.
- **Hintergrundschleifen-Pausierung bei aktiven Modaldialogen ([`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)):**
  - **Dialog-Guard in `_download_refresh_loop`:** Wenn ein Dialog geöffnet ist (`if getattr(self, "_active_dialog", None) is not None: continue`), werden sämtliche periodischen Statusaktualisierungen (`_refresh_entry_stream_statuses`), Kacheldetail-Refreshes (`_refresh_player_detail_controls`), IPC-Snapshots (`_snapshot_player_runtime_states`) und `page.update()`-Aufrufe pausiert.
  - **Verhinderung von Session-Resets:** Beseitigt das Phänomen, dass nach ca. 1 Minute unberührtem Dialog alle Kacheln aus dem Layout verschwanden (schwarzes Fenster mit *„0 Player geladen / Bereit“*), verursacht durch parallele `page.update()`-Befehle während einer offenen `Navigator`-Dialog-Route.
- **Entkoppelte Dialogabwicklung ([`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py), [`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py)):**
  - `_close_dialog` schließt den Dialog sauber über `page.pop_dialog()` und synchronisiert den Seitenstatus, während `choose` in `player_recording_mixin.py` die Benutzerentscheidung (Speichern/Löschen) direkt ausführt.
- **Dokumentation & Test-Updates:**
  - Neue aktive Spezifikations- und Ursachendokumentation in [`docs/active/FREEZE_STREAM_ENDE_ANALYSE_UND_LOESUNG.md`](FREEZE_STREAM_ENDE_ANALYSE_UND_LOESUNG.md) angelegt und in [`docs/active/README.md`](README.md) verlinkt.
  - `tests/player/test_stream_reconnect_nonblocking.py` an den neuen `_safe_video_stop`-Vertrag angepasst (Pause + Playlist leeren statt Stop).
  - Signatur von `fake_run` in `tests/runtime/test_video_trim.py` mit `*args, **kwargs` gegen `TypeError` bei `timeout`-Übergabe abgesichert.
  - Verifikation: 368/368 Tests in Pytest bestanden, `verify_player_grid.py`: `[RESULT] ALL PASS`.

## 2026-10-15 (Stream-Status-Klassifizierung, Fast-Exit, Download-Vorrang & Dialog-Freezeschutz)

- **Differenzierte Stream-Status-Erkennung & Fast-Exit ([`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)):**
  - **Präzise Fehlerklassifizierung:** In `_classify_room_probe_failure` werden Ausfälle anhand von Plattform-Meldungen (`yt-dlp` / HTTP-Payloads) in spezifische Zustände überführt: `offline` (*„Stream ist offline.“*), `away` (*„Streamer ist abwesend.“*), `private` (*„Private Show aktiv.“*), `password` (*„Stream ist passwortgeschützt.“*), `ended` (*„Kanal gesperrt oder gelöscht.“* bzw. *„Stream ist nicht mehr verfügbar.“*), `interrupted` (*„Stream in dieser Region blockiert.“*).
  - **Spezifische UI-Badges:** Kacheln zeigen den realen Grund als Badge an (z. B. 🔴 *STREAM OFFLINE*, 🟡 *STREAMER ABWESEND*, 🟣 *PRIVATE SHOW*, 🟠 *PASSWORTGESCHÜTZT*).
  - **Fast-Exit:** Bei endgültigen Zuständen (`ended`, `offline`, `private`, `password`) bricht `_async_reconnect_stream_task` sofort nach dem 1. Fehlversuch ab (`reconnect_attempts = 0`, Status gesetzt, Aufnahme gestoppt, Dialog getriggert) und erspart dem Nutzer sinnlose 35-Sekunden-Verzögerungen.
  - **Terminal-Guard:** In `_refresh_entry_stream_statuses` werden Kacheln in terminalen Zuständen ignoriert, wodurch Endlos-Reconnect-Schleifen im Sekundentakt nach Beendigung des Streams unterbunden werden.
- **Entkopplung Download-Recorder vs. Player-Reconnect ([`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)):**
  - **Download-Vorrang:** Läuft für eine Kachel eine aktive Aufnahme (`self._entry_download_job(entry) is not None`), überspringt `_refresh_entry_stream_statuses` die Reconnect-Logik des Players vollständig.
  - **Beseitigung von Playlist-Ping-Pong-Deadlocks:** Der Recorder (`dl_cb.py`) führt den Reconnect auf Netzwerkebene autark durch. Der Player pollt weiterhin die wachsende lokale Datei via `keep-open=always`, ohne parallele HTTP-Requests und Playlist-Resets in `libmpv`.
- **Behebung des vollständigen GUI-Freeze beim Behalten/Löschen-Dialog ([`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py), [`src/runtime/video_trim.py`](../../src/runtime/video_trim.py)):**
  - **Windows Dateisperren-Freigabe (`libmpv`):** Vor dem Einblenden des modalen Dialogs *„Aufnahme behalten oder löschen?“* leert `_stop_auto_record_for_entry` die Playlist (`video.playlist = []`) und bricht den Duration-Monitor ab (`_cancel_growing_monitor`). Windows-Dateisperren (`WinError 32`), die beim Löschen oder Verschieben auftraten und den Thread blockierten, sind dadurch restlos behoben.
  - **Timeout-Absicherung in `video_trim.py`:** `_run` und `probe_duration` wurden mit einem strikten `timeout: float = 3.0` versehen. Hängende `ffprobe`-Demuxer-Scans bei unvollständigen Streams werden nach 3s abgebrochen und blockieren nicht mehr den UI-Eventloop.
- **Fehlerweiterleitung & Fallback ([`src/player/room_playback.py`](../../src/player/room_playback.py)):**
  - `resolve_chaturbate_edge_hls` liefert bei Nichterfolg `None` statt eine Exception zu werfen, sodass `resolve_room_playback_source` nahtlos auf `yt-dlp` zurückfällt und die echte Fehlermeldung (`RuntimeError(last_error)`) für die Klassifizierung erhalten bleibt.
- **Test-Erweiterung ([`tests/player/test_stream_reconnect_nonblocking.py`](../../tests/player/test_stream_reconnect_nonblocking.py)):**
  - 4 neue Unit-Tests für Fast-Exit bei Offline, Terminal-Guard gegen Re-Triggering, Download-Guard bei aktiver Aufnahme und File-Handle-Freigabe mit Monitor-Cancellation. Alle 82 Player-Tests und Verifier-Checks grün.

## 2026-10-15 (Stream Lifecycle & Growing File Architektur — Phasen 1 bis 3)

- **Nicht-blockierender Stream-Reconnect & GUI-Freezeschutz ([`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)):**
  - **Beseitigung des Loop-Freezes bei Reconnects:** `_refresh_entry_stream_statuses()` führt keine synchronen oder blockierenden `await asyncio.to_thread`-Aufrufe (`resolve_room_playback_source` / `_probe_room_stream_status`) mehr direkt im periodischen Refresh-Loop aus. Der gesamte Refresh-Loop (`_download_refresh_loop`) bleibt zu jedem Zeitpunkt unter 5 ms Laufzeit.
  - **Entkoppelte Hintergrund-Tasks (`_dispatch_stream_reconnect_task`):** Nach Ablauf des Countdowns wird der Reconnect asynchron über `page.run_task` als eigenständiger Hintergrund-Task mit Concurrency-Semaphore (max. 2 gleichzeitige Auflösungen) und striktem 8s Timeout ausgeführt.
  - **`user_paused`-Schutz:** Manuell pausierte Streams (`player_state["user_paused"] = True`) werden nicht mehr fälschlicherweise in automatische Reconnect-Schleifen gezwungen.
  - **Status-Dictionary-Integrität:** `_new_stream_status()` und `_ensure_entry_stream_status()` behalten `reconnect_attempts` und `next_reconnect_at` bei und vermeiden unnötiges Neuinstanziieren des Dictionaries.
- **Wachsende lokale .mkv-Aufnahme im Player mit 8 MB Puffer-Vorlauf & EOF-Schutz ([`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py), [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py), [`src/player/player_grid.py`](../../src/player/player_grid.py)):**
  - **8 MB Initial-Puffer (`GROWING_RECORDING_READY_BYTES`):** Beim Starten eines Streams mit Aufnahme wird die lokale `.mkv`/`.part1.mkv`-Datei in den Player eingebunden. Um zu verhindern, dass libmpv sofort ins Dateiende (`EOF`) läuft, wartet der Player in einer Puffer-Phase, bis FFmpeg mindestens 8 MB (~8–10 Sekunden Video) geschrieben hat.
  - **Visueller Puffer-Status:** Während des Pufferns zeigt die Player-Kachel transparent den Fortschritt an (*„Puffere Aufnahme (X / 8 MB)...“*).
  - **MPV EOF-Schutz:** `flet_video.Video` wird mit `VideoConfiguration(mpv_properties={"keep-open": "always"})` initialisiert, sodass der Player bei vorübergehendem Erreichen des Dateiendes nicht stoppt oder pausiert, sondern auf nachfließende Chunks wartet.
  - **Einmalige Playlist-Zuweisung:** `video.playlist` wird genau einmal beim Erreichen des Schwellenwerts auf `file_uri` gesetzt. Nachfolgendes Wachstum wird ohne Playlist-Resets über den asynchronen Duration-Monitor nachgeführt.
- **Phase 2: In-Memory O(1) Mapping & I/O-Drosselung ([`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py), [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py), [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Verknüpfung von `entry["active_download_id"]` und `job["entry_id"]` in `auto_record_source()`.
  - Schneller $O(1)$-Zugriff in `_find_auto_record_job()` und `_entry_download_job()`.
  - Timer-Schutz in `player_download_mixin.py`: `_refresh_growing_file_players()` wird im Hintergrund-Loop übersprungen, wenn keine aktiven Downloads oder Live-Cache-Kacheln existieren.
  - Fast-Exit bei Dateiprüfungen (Direkt-Check auf `.part1` und `.part` vor `iterdir()`-Ordnerscan).
  - Bereinigung von `active_download_id` beim Stoppen von Aufnahmen oder Verschieben in `completed_downloads`.
- **Phase 3: Asynchrones Duration-Monitoring wachsender MKVs ([`src/player/media_utils.py`](../../src/player/media_utils.py), [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - Hilfsfunktionen `is_growing_mkv_source()` und `probe_growing_duration()` in `src/player/media_utils.py`.
  - Asynchroner Task `_monitor_growing_duration()` in `PlayerRenderMixin`: Pollt alle 2s `video.get_duration()` bzw. `ffprobe` und aktualisiert dynamisch `player_state["duration_ms"]` sowie die UI-Zeitleiste, ohne jemals `video.playlist` neu zu laden.
  - Zombie-Task-Schutz: `_cancel_growing_monitor()` bricht den Task bei Kachelschließung (`remove_source`) und bei `stop_all` sauber ab.
- **Test-Erweiterung ([`tests/player/test_stream_lifecycle.py`](../../tests/player/test_stream_lifecycle.py), [`tests/player/test_growing_monitor.py`](../../tests/player/test_growing_monitor.py)):**
  - Gezielte Unit-Tests für Live-Stream-Schutz, O(1)-Mapping, Duration-Monitor und Task-Cancellation hinzugefügt (alle 355 Tests in pytest + Verifier grün).

## 2026-10-15 (Paket 7 Feinschliff: Web-UI Statusmeldung, Tag-Trenner & Bereinigung)

- **Entfernung des Qualitäts-Dropdowns ([`src/roomcards/web/index.html`](../../src/roomcards/web/index.html), [`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)):**
  - Dropdown `#quality-select` aus dem Header und `app.js` entfernt. Die Chaturbate-Roomlist-API liefert keine Videoauflösungsdaten im Listen-Endpoint (und nahezu alle Broadcaster streamen adaptiv in 1080p FHD/720p HD), sodass eine clientseitige Vorfilterung auf 0 Treffer führte.
- **Automatische Leerzeichen-Trennung für Tags ([`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)):**
  - `freeTextTags()` und `toggleTagChip()` teilen Tags nun flexibel über Regex `[\s,]+` (Leerzeichen und Kommas).
  - Im `#tags`-Eingabefeld wandelt das Tippen der Leertaste (`Space`) das getippte Wort sofort in einen aktiven Tag-Chip um, leert das Eingabefeld und aktualisiert die Filter.
  - Das Autocomplete filtert nun immer auf Basis des zuletzt getippten Teilworts nach dem Leerzeichen.
- **Transparente Roomcards-Statusanzeige & Lazy-Loading ([`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)):**
  - Funktion `updateRoomsLoadedStatus()` eingeführt: Zeigt beim Laden von Seiten transparent den Ladefortschritt gegenüber dem gewählten Kontingent an (z. B. `90 von 180 Rooms geladen (weitere durch Scrollen)` bzw. `180 Rooms geladen (Limit erreicht)`), anstatt starr nur die momentan im Speicher befindliche Zahl anzuzeigen.
  - Bild-Lazy-Loading: In `createRoomcard()` wurde `img.loading = 'lazy'` ergänzt, sodass Thumbnails vom Browser erst beim Scrollen in den Viewport geladen und dekodiert werden (AP-7.8 Abschluss).

## 2026-10-15 (Paket 8: GUI-Freezeschutz, Janitor-Bereinigung, Dead-Code-Archivierung & Architektur-Härtung — AP-8.3 bis AP-8.5)

- **Beseitigung aller GUI-Freezes bei Reload, Reconnect, Ingestion & Download-Stop (`AP-8.3`):**
  - **Asynchroner Reload- & Reconnect-Task ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
    - `_reload_player_source()` und `_reconnect_player_source()` wurden vollständig in die asynchrone Coroutine `_async_reconnect_source_task()` ausgelagert und via `page.run_task` ausgeführt.
    - Ephemere Master-Playlists werden im Hintergrund-Thread (`asyncio.to_thread`) über `original_src` (Raum-URL) mit 8s Timeout frisch aufgelöst, statt tote Token-URLs erneut an den Player zu übergeben.
    - Flet-Thread-Sicherheit: Entfernung aller direkten `page.update()`- und `video.playlist`-Zuweisungen aus Hintergrund-OS-Threads; UI-Zustandsübergabe erfolgt strikt im Flet-Eventloop.
    - Parallele Reconnect-Zyklen sind mit einem Concurrency-Limiter (`asyncio.Semaphore(2)`) abgesichert, um Thread-Starvation und CPU-Überlastung bei gleichzeitigen Stream-Abbrüchen zu verhindern.
  - **Subprozess-Timeouts ([`src/player/room_playback.py`](../../src/player/room_playback.py)):**
    - Strikte `timeout=8.0` für `_run_yt_dlp_url_probe` und `_run_website_playback_probe` mit kontrolliertem `subprocess.TimeoutExpired`-Handling (Exitcode 124) verhindert unendliches Blockieren bei Cloudflare Turnstile oder DNS-Hängern.
  - **Player-Coroutinen Guard ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py), [`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)):**
    - `_jump_player_to_live_task`, `_do_video_seek` und `_restore_player_runtime_state` wurden mit `asyncio.wait_for(..., timeout=2.0)` gekapselt, um Hänger bei abgestürzten libmpv-Playerinstanzen abzufangen.
  - **Demuxer-Schutz bei wachsenden Aufnahmen ([`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py)):**
    - Entfernung des hyperaktiven Neusetzens von `video.playlist` bei jedem 2KB-Dateizuwachs in `_refresh_growing_file_players()` für reguläre Aufnahmen; libmpv liest die wachsende Datei kontinuierlich ohne Demuxer-Resets und Puffer-Deadlocks weiter.
  - **Non-blocking Download-Stop ([`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py)):**
    - In `_stop_running_downloads` wird die zweistufige Prozessbaum-Beendigung (`_terminate_process_tree`) in Hintergrund-Daemon-Threads verlagert. Die synchrone 1s-Grace-Period und `taskkill`-Ausführung blockieren den Flet-UI-Thread nicht mehr.
  - **Entkopplung der URL-Ingestion ([`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py)):**
    - `add_sources()` delegiert Netzwerk-Probes (`urlopen`, `yt-dlp` und HLS-Master-Inspektion) an `_async_add_sources_task` / `_pre_resolve_sources` via `page.run_task` und `asyncio.to_thread`.
  - **Beseitigung der Stream-Start-Verzögerung ([`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py)):**
    - Die künstliche 3.0s-Wartezeit in `_refresh_growing_file_players()` entfällt für direkte Netzwerk-Streams ohne aktiven DVR-/Handoff-Job; Streams starten sofort ohne Kachel-Gedenksekunde.
  - **Mouflon-Proxy Shutdown ([`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py)):**
    - `stop_all_mouflon_proxies()` wird beim Beenden des Hauptfensters in `_finish_closing_window` aufgerufen und beendet alle lokalen HTTP-Proxy-Serverthreads sauber.

- **Janitor-Bereinigung, Dead-Code-Archivierung & Bugfixes (`AP-8.4`):**
  - **Sichere Modul-Archivierung (`git mv` nach [`alt/unused_src_20261015/`](../../alt/unused_src_20261015/)):**
    - `src/roomcards/browser_fetch.py` (426 Zeilen) und `src/roomcards/browser_settings.py` (158 Zeilen): Veraltete Flet-Roomcards-Relikte archiviert.
    - `src/ui/player_card_controls.py` (849 Zeilen): Nicht eingebundenes Steuerelemente-Modul archiviert.
    - Dokumentiert mit Rationale, Ersatzmodulen und 0 verbliebenen Aufrufern in [`alt/unused_src_20261015/README.md`](../../alt/unused_src_20261015/README.md) und [`README.md`](../../README.md).
  - **Bereinigung von 1:1 Code-Duplikaten:**
    - Redundante Hilfsfunktionen `entry_room_key` und `download_job_room_key` aus `src/player/room_playback.py` entfernt (kanonisch: [`src/player/room_keys.py`](../../src/player/room_keys.py)).
    - Ungenutztes `run_cmd_capture` aus [`src/runtime/dl_cb.py`](../../src/runtime/dl_cb.py) entfernt.
    - Konsolidierung der M3U8-Laderoutine `_load_playlist_text` zwischen [`src/runtime/download_strategy.py`](../../src/runtime/download_strategy.py) und [`src/runtime/hls_download.py`](../../src/runtime/hls_download.py).
  - **Entfernung von totem Volume-Fading & Tray-Code:**
    - 6 ungenutzte Fading-Methoden entfernt: `_start_player_fade`, `_fade_player_volume` (`player_render_mixin.py`) sowie `_start_entry_volume_fade`, `_fade_entry_volume`, `_start_master_volume_fade`, `_fade_master_volume` (`player_state_mixin.py`).
    - Ungenutzte Funktion `_create_tray_icon_image` in `player_window_mixin.py` entfernt.
    - Veraltete Checkbox-Handler `_on_history_add`, `_on_file_history_add` und Label-Formatierer `_format_file_history_label` in `player_dialogs_mixin.py` entfernt.
  - **Bugfixes:**
    - [`src/runtime/sources.py`](../../src/runtime/sources.py): `parse_m3u8_stream_inf` nutzt nun den Regex-Parser `_parse_hls_attrs`, wodurch Audio-Codecs mit internen Kommas wie `CODECS="avc1.4d401f,mp4a.40.2"` nicht mehr zerschnitten werden.
    - [`src/runtime/video_converter.py`](../../src/runtime/video_converter.py): Bare `"ffmpeg"` und `"ffprobe"` durch `resolve_command("ffmpeg")` und `resolve_command("ffprobe")` ersetzt.
    - [`src/player/player_recording_mixin.py`](../../src/player/player_recording_mixin.py): `_is_valid_room_url` auf `src.runtime.core.is_live_room_url()` umgestellt; Stripchat und xHamsterLive werden nicht mehr als ungültig abgewiesen.

- **Typisierung & Exception-Härtung (`AP-8.5`):**
  - **Typdefinitionen ([`src/runtime/types.py`](../../src/runtime/types.py)):** Vollständige Schemata für `PlayerEntryDict` und `DownloadJobDict` mit realen Feldern hinterlegt.
  - **Strukturiertes Logging:** Stumme Exceptions und Terminal-Prints durch Modul-Logger (`logger = logging.getLogger(__name__)`) mit `logger.warning(...)` ersetzt.
  - **Docstring-Qualität:** Vollständige Docstring-Abdeckung für alle inneren und neu hinzugefügten Methoden (`_do_seek`, `_watch`, `_kill_and_exit`, `PlayerMenuBuilder.__init__`); AST-Qualitätstest `test_all_source_functions_have_docstrings` besteht zu 100%.

- **Test-Suite & Verifikationsergebnisse:**
  - `tests/runtime/test_stripchat.py` und `tests/runtime/test_xhamster_live.py`: Test-Isolation gegenüber lokalen Mouflon-Key-Dateien auf Entwicklergeräten nachgerüstet.
  - Pytest-Suite: **349 von 349 Tests grün (100% PASS in 74.5s)**.
  - Flet API Check: **53 von 53 ft.*-Controls verifiziert (OK)**.
  - PlayerGrid Verifier: **Alle Checks PASS (100%)**.

## 2026-10-15 (Paket 7: Roomcards Web-UI Gesamtreform & Paging-Korrektur)

- **Dynamisches Chunk-Paging & Kontingent (`AP-7.4`, [`src/roomcards/web/index.html`](../../src/roomcards/web/index.html), [`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js), [`src/roomcards/roomlist_client.py`](../../src/roomcards/roomlist_client.py), [`src/roomcards/web_api.py`](../../src/roomcards/web_api.py)):**
  - **Gesamtkontingent:** Dropdown „Anzeige“ definiert nun das maximale Gesamtkontingent (`maxQuota`: 30, 60, 90, 180, 360, 0=alle).
  - **Paging ohne 90-Cards-Abbruch:** Chaturbate liefert maximal 90 Cards pro Page. Das starre `max_pages=1` in `fetch_rooms()` wurde entfernt; `needed_pages` wird dynamisch berechnet (`(limit + MAX_LIMIT - 1) // MAX_LIMIT`).
  - **Inkrementelles Nachladen:** `IntersectionObserver` fordert seitenweise (`page=1, 2, ...`) schrittweise an, bis `totalLoaded >= maxQuota` oder keine weiteren Seiten verfügbar sind.
  - **Präzises `has_more`:** In `web_api.py` gibt `has_more` zuverlässig zurück, ob die aktuelle Seite voll ist.
- **Globale Plattform-Suche & Entfernung lokaler Vorfilterung (`AP-7.5`, [`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)):**
  - `filterRoomsLocally()` wurde vollständig entfernt. Das Tippen im Suchfeld filterte zuvor fälschlich nur die bereits geladenen DOM-Karten im Browser-RAM.
  - Jede Sucheingabe und Tag-Auswahl wird mit 300ms Debounce global an das Backend / die Chaturbate-API übermittelt.
  - Ein animierter `#search-spinner` zeigt aktive Netzwerksuchen an; `Enter` triggert die Suche sofort ohne Wartezeit.
- **Zuschauerzahl Bereinigung (`AP-7.6`, [`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)):**
  - Redundanter Eintrag `metaParts.push(viewers + ' Z.')` aus der Metazeile (`.roomcard-meta`) entfernt. Die Zuschauerzahl verbleibt sauber und prominent im schwebenden Badge (`.roomcard-viewers`) auf dem Thumbnail.
- **Filter-Harmonisierung & Ethnie-Dropdown (`AP-7.7`, [`src/roomcards/web/index.html`](../../src/roomcards/web/index.html), [`src/roomcards/roomlist_client.py`](../../src/roomcards/roomlist_client.py), [`src/roomcards/web_api.py`](../../src/roomcards/web_api.py)):**
  - Qualitäts-Dropdown strikt auf `<option value="all">Alle</option>` und `<option value="1080p+">1080p+</option>` gekürzt (`FA-PL-12c`).
  - Serverseitige Regions-/Ethnie-Filterung (`matches_region()` mit `asian`, `ebony`, `latina`, `white`) in `roomlist_client.py` und `web_api.py` integriert; `change`-Listener registriert.
- **Usability- & Decoder-Schutz (`AP-7.8`, [`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)):**
  - 250ms Hover-Delay vor Start des Video-Previews (verhindert unnötige Streams beim schnellen Überfliegen).
  - Bei `mouseleave` wird das Video über `preview.src = ''` und `preview.load()` sofort vollständig entladen, um Decoder-Ressourcen freizugeben.
- **Test-Isolation & Verifikation ([`tests/verify_web_ui.py`](../../tests/verify_web_ui.py), [`tests/verify_player_grid.py`](../../tests/verify_player_grid.py)):**
  - `web_api.read_active_players` in `verify_web_ui.py` isoliert gemockt (beseitigt Störungen durch parallele Player-Instanzen).
  - Neue Verifier-Tests für `matches_quality("1080p+")`, `matches_region()` und Paging mit dynamischem `needed_pages` hinzugefügt.
  - **100% grün:** Playwright E2E-Suite (`13/13 PASS`) & Unit Verifier (`257/257 PASS`).

## 2026-10-15 (Asynchroner HLS-Download mit UI-Drosselung, Zen-Mode Kacheln & Settings-Härtung)

- **Asynchroner HLS-Download & Flet-GUI-Schutz ([`src/runtime/hls_download.py`](../../src/runtime/hls_download.py), [`src/player/__main__.py`](../../src/player/__main__.py)):**
  - **Non-blocking `subprocess.Popen` Pipeline:** Umstellung von blockierendem `subprocess.run()` auf zeilenweises Einlesen von FFmpeg-`stderr` via `subprocess.Popen` in `download_master_playlist_async`.
  - **1s-UI-Drosselung (Throttling):** Maximal ein UI-Statusupdate pro Sekunde (`now - last_ui_update > 1.0`), um den Flet-Eventloop bei schnellen FFmpeg-Meldungen vor Überlastung und GUI-Freezes zu schützen.
  - **Live Standbild- & Ton-Erkennung:** Direkte Erkennung von Silence- und Freeze-Events im Stream mit Live-Statusanzeige und Dateigrößen-Tracking (`MB`).
  - **CLI-Anpassung:** Aufruf in `__main__.py` für `--run-hls-download` auf `download_master_playlist_async` mit Dummy-Tracker umgestellt.
- **Kompaktes Video-Wall Layout & Zen-Mode ([`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)):**
  - **Randlose 16:9 Player-Kacheln (Punkt 29):** Kachel-Padding auf 0 gesetzt, störende Text-Columns unter dem Video entfernt. Das Video liegt mit festem Seitenverhältnis `16 / 9` direkt am Kachelrand an (optimale Bildschirmausnutzung).
  - **Kompakte Quelltexte:** Verkürzte Typanzeige (`"Lokal"`, `"Stream"`, `"NN"` statt langer Host-Strings).
  - **Pylance-Typensicherheit:** Kinomodus-Padding mit `ft.padding.Padding(0, 0, 0, 0)` typsicher refaktoriert; Event-Handling für `on_duration_change` und `on_position_change` mit expliziter `data`-Prüfung abgesichert.
- **Settings-Normalisierung & Absturz-Schutz ([`src/runtime/settings.py`](../../src/runtime/settings.py)):**
  - `_normalize_window_dimension()` und `_normalize_roomcard_window_width()` geben bei `None` oder Fehlern niemals mehr `None` zurück, sondern nutzen feste, crash-sichere Minimal-Grenzwerte (640 bzw. 800 Pixel).
- **Entwickler-Umgebung & Tooling ([`.vscode/`](../../.vscode/)):**
  - Debugger-Konfigurationen in `launch.json` und empfohlene Erweiterungen in `extensions.json` für Flet und Python aktualisiert.---

> Ältere Einträge (Juli bis 09. Oktober 2026) wurden archiviert in [docs/archive/RECENT_CHANGES_archive_202607_20261009.md](../archive/RECENT_CHANGES_archive_202607_20261009.md).
