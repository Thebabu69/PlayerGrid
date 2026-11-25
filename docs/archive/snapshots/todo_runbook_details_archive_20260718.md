# TODO Runbook — archivierte Detail-Abschnitte (Stand 2026-07-18)

Ausgelagert aus `docs/active/TODO_COPILOT_RUNBOOK.md`, um die aktive Datei
schlank zu halten. Diese Abschnitte sind vollständig **Done/historisch** und
nicht mehr Teil der aktiven Planung — reine Referenz. Der Kurzstatus jeder
Lane bleibt in der Tabelle "Ausfuehrliche Lane-Liste" im aktiven Runbook.

---

## RCW4 - Web-UI Feature-Paritaet zu Flet (Done, historisch — archiviert 2026-07-18)

> Details/Prompts archiviert unter `docs/archive/rcw4_prompts/` und `docs/archive/snapshots/rcw4_phase3.10_completion.md`.

### Kontext

Aufbauend auf dem Audit 2026-07-17 (siehe "Feature-Luecken Web-UI vs. Flet" im aktiven Runbook, Punkt 13). Reihenfolge-Prinzip: erst Infrastruktur/Verdrahtung, die alle Folge-Features brauchen, dann fehlende Subsysteme nach Nutzungshaeufigkeit, zuletzt Politur.

### Phase 0 — Grundlage (Voraussetzung fuer alles Weitere)

- Embedded-Einbindung in Main-Flow: Web-UI aus `src/player/__main__.py` heraus wie Flet ansteuerbar machen (`--open-roomcards`/`--roomcards-only`-Aequivalent), inkl. `on_open_room`/`on_download_room`-Callback-Bridge zum Flet-Player.
- Settings-Persistenz: `web_api.py` an bestehenden `settings.py`-Store anbinden statt `localStorage` (Konvention: "einziger State-Store", keine neue Config-Datei).
- ~~Tests: Flask-Testclient (`app.test_client()`) fuer neue `web_api.py`-Endpoints in `tests/verify_player_grid.py`; ein Negativfall (fehlende/kaputte Settings-Datei → Default-Fallback).~~ — Done: Tests fuer fehlende und kaputte `.app_settings.json`-Datei ergaenzt (`_test_web_api_settings_missing_file_falls_back_to_defaults`, `_test_web_api_settings_corrupt_file_falls_back_to_defaults`), beide pruefen Default-Fallback ueber `app.test_client()`.

### Phase 1 — Kernfunktionen, taeglich genutzt

1. ~~Vier Tabs (all/activity/favorites_live/favorites_offline)~~ — Done: Tab-Leiste + `/api/rooms?tab=` serverseitiger Filter (all/activity per Heartbeat/favorites_live/favorites_offline per `roomcard_favorites`-Setting) in `web_api.py`, `web/index.html`, `web/static/app.js`.
2. ~~Favoriten-Management (Toggle, Filter, Offline-Lookup)~~ — Done: Toggle+Persistenz ueber `/api/favorites` (Nebenprodukt von Punkt 1); Offline-Lookup bei fehlendem Feed-Treffer jetzt via `_lookup_favorite_room()` (Keyword-Suche gegen `female-cams`-Feed, analog `browser_actions.py:276-293`) in `web_api.py`, faellt bei Fehlschlag auf Placeholder-Room zurueck.
3. ~~Feed-Overrides (`room_url`/`playback_source`/`download_source`) konsistent in `roomcards_ui.html` nachziehen (Logik existiert schon in `web/static/app.js`, muss nur gemerged werden)~~ — Done: `roomcards_ui.html` ist laut `src/CLAUDE.md` unbenutzter Prototyp (kein aktiver Serving-Pfad), aktiv ist `web/index.html`+`app.js` via `web_server.py`. Eigentliche Luecke war im Backend `web_api.py::open_room()`: Download-Handoff nutzte faelschlich `playback_source`/`room_url` statt `download_source` (inkonsistent zu `browser_actions.py`). Fix: `open_room()` waehlt je nach `action` den korrekten Override (`download_source` fuer Download, `playback_source` fuer Open, jeweils mit `room_url`-Fallback). Tests: Hauptfluss (Download-Action nutzt `download_source`) + Fehlerfall (fehlendes `room`-Feld → 400).
4. ~~Vollstaendiger Auto-Refresh (nicht nur Bild-Refresh, sondern Datenliste)~~ — Done: Intervall-Select (`web/index.html`, Werte 0/5/10/15/30/60/120s wie im Flet-Pendant `ROOMCARD_REFRESH_INTERVAL_VALUES`) in `web/static/app.js` ruft per `setInterval` `loadRoomcards()` (volle `/api/rooms`-Neuladung inkl. Tab/Filter) statt nur Bilder neu zu laden; Timer wird bei Intervall-Aenderung neu geplant. Persistenz ueber bestehenden Setting-Key `roomcard_refresh_interval_seconds` (kein neuer State-Store, Wert wird in `web_api.py` `/api/settings` GET/POST durchgereicht und via `save_app_settings()`/`_normalize_roomcard_refresh_interval()` geclampt). Tests: Hauptfluss (`/api/rooms` liefert bei zwei aufeinanderfolgenden Aufrufen mit geaendertem Feed die volle aktualisierte Datenliste, nicht nur neue Bilder) + Fehlerfall (kaputte Feed-Daten liefern 500 mit Fehlermeldung statt Crash) + Settings-Roundtrip/-Clamping fuer den Intervall-Wert in `tests/verify_player_grid.py`.

Tests: pro Feature ein Hauptfluss-Test + ein Fehlerfall (leere Treffer/fehlerhafte Feed-Daten), gespiegelt an den bestehenden Flet-Tests in `verify_player_grid.py` ("roomcards filters" etc.)

### Phase 2 — Sekundaere Features — Done (2026-07-18)

5. ~~30 vordefinierte Tag-Chips mit An/Aus-State~~ — Done: `ROOMCARD_TAG_OPTIONS` aus `browser.py` nach `roomcards_state.py` als Single-Source-of-Truth verschoben; 30 Tags enumerated; Web-UI `app.js` nutzt `renderTagChips()`, GET `/api/config` exponiert die Tags als `predefined_tags`.
6. ~~Extra-Tags-Parsing mit Deduplikation~~ — Done: `roomlist_client.py:fetch_rooms()` dedupliziert Tags case-insensitiv und normalisiert `#`-Prefix (mit `lstrip("#")`); `app.js` nutzt `mergeTags()` Funktion (Dedup unabhaengig von Gross-/Kleinschreibung).
7. ~~"Aehnliche Rooms"~~ — Done: Web-UI `app.js` implementiert `getSimilarRooms()`, `roomSimilarityScore()`, `showSimilarRooms()`, `clearSimilarRoomsView()` (Tag-Gewicht *100, Subject-Keywords *10, current_show +2, country +1, analog `browser_actions.py:451-571`); Button + Zurueck-Navigation in `index.html`.
8. ~~Download-Verzeichnis-Wahl per UI~~ — Done: POST `/api/download-dir` in `web_api.py` setzt neuen Pfad; `app.js` implementiert Modal-Dialog (`openDownloadDirDialog`, `closeDownloadDirDialog`, `saveDownloadDir`, `loadDownloadDir`), HTML hat Input-Feld + Buttons; Persistierung via `save_download_dir()` in `settings.py`.
9. ~~Room-Link oeffnen mit Status-Feedback~~ — Done: `app.js` `handleLiveStart()` und `handleDownload()` nutzen bereits `showStatus()` fuer OK- und Fehlerfaelle.

Tests pro Phase 2 Item:
- Punkt 5: `/api/config` exponiert 30 Tags
- Punkt 6: `fetch_rooms()` dedupliziert Tags (Hauptfluss + Dedup-Edgecase)
- Punkt 7: "Ähnliche Rooms" wiring + JS-Scoring-Logik
- Punkt 8: GET/POST `/api/download-dir`, Hauptfluss + Fehlerfall (leerer Pfad)
- Punkt 9: Status-Feedback in handleLiveStart/handleDownload

Verifier-Baseline nach Phase 2: bleibt 171/171 PASS (keine Regression).

### Phase 3 — Technisch aufwendig / eigenstaendiges Subsystem

10. ~~Preview/JPEG-Streamer bei Hover~~ — **Done + Verifiziert (2026-07-18, Tests erweitert 2026-07-18)**:
    - Implementation: `web_api.py` exponiert neuen Endpoint `/preview/<room_id>` mit MJPEG-Stream (`multipart/x-mixed-replace`). Guard-Klasse `PreviewStreamerGuard` verhindert parallele Streams (max. ein aktiver Streamer gleichzeitig, neue Request stoppt alten).
    - Frontendbindung: `app.js` nutzt Hover-Listener auf Roomcard-Thumbnail und zeigt/verbirgt Preview-`<img>`-Element. CSS: `.roomcard-image-container` mit absoluten Positionen fuer Overlay.
    - Tests erweitert: Ursprung waren 2 Unit-Tests, jetzt insgesamt 10 Tests (6 neue Guard/Handoff-Tests in `tests/test_rcw3_preview.py`, 4 neue Web-API-Tests in `tests/test_rcw4_web_api_preview.py` — Guard blockiert duplicate Room, ersetzt andere Rooms, Web-Endpoint Negativfaelle fuer fehlende Room/URL, Fehler-Handling). Pattern: Mocks, Fake-Objekte, Flask `test_client()` fuer API-Tests.
    - Verifikation: Code-Struktur, Integrations-Pfade, Fehler-Handling verifiziert. Verifier-Baseline bleibt unveraendert.

### Phase 4 — Politur

11. ~~Fenstergroessen-Anpassung~~ — **Done (2026-07-18)**: `app.js` laedt beim Start ueber `/api/window-size` (GET) die gespeicherte Groesse und ruft `window.resizeTo()` fuer Standalone-Fenster auf (Embedded-Iframe: `resizeTo`-Fehler wird abgefangen, kein Absturz). Bei `resize`-Events wird die aktuelle Groesse per POST persistiert. `web_api.py` liefert/speichert `roomcard_window_width`/`roomcard_window_height` in `settings.py` (Minimum 800×600, sonst 400-Fehler). Tests: 3 neue Web-API-Tests in `tests/verify_player_grid.py` (GET-Default, POST-Persistenz, Ablehnung zu kleiner Werte).
12. ~~Differenziertes Fehler-/Leertreffer-Handling~~ — **Done (2026-07-18)**: `app.js` merkt sich per `hasLoadedRoomsOnce`, ob bereits erfolgreich Rooms geladen wurden. Schlaegt ein Folge-Request fehl oder liefert leere Ergebnisse, bleibt das zuletzt gerenderte Grid stehen statt geleert zu werden; Statuszeile zeigt "Keine Ergebnisse — letzter Stand wird angezeigt." bzw. "Roomcards konnten nicht geladen werden: ... — letzter Stand wird angezeigt." Beim allerersten Laden (noch kein Stand vorhanden) bleibt das bisherige Verhalten (Empty-/Error-State) unveraendert.
13. ~~Deutsche UI-Texte in `web_api.py`-Fehlermeldungen~~ — **Done (2026-07-18)**: fuenf englische Fehlermeldungen auf Deutsch umgestellt: `_validate_feed_url` ("feed_url muss http oder https verwenden" / "feed_url loest auf eine private oder lokale Adresse auf"), `/api/favorites` POST ("Fehlender Benutzername"), `/api/open-room` ("Fehlender Room"), `/api/download-dir` POST ("Fehlender Pfad"). `tests/test_web_api.py::test_feed_url_rejects_loopback` auf den neuen deutschen Text angepasst.

**Final-Check 2026-07-18:** `verify_player_grid.py` deckt nicht alle Testdateien ab (`tests/test_web_api.py`, `tests/test_rcw4_web_api_preview.py` u.a. sind separate Pytest-Dateien). Voller `pytest tests/`-Lauf deckte 2 vorbestehende Testbugs auf, beides False-Negatives durch fehlerhafte Tests, nicht Produktionscode: `test_preview_stream_guard_stops_previous_streamer` (fehlender `set_active()`-Aufruf zwischen Guard-Instanzen) und `test_write_inbox_request_creates_file` (Monkeypatch auf falschem Modul). Beide gefixt. `pytest tests/` danach: 37 passed, 1 failed (`test_pick_local_files_creates_and_uses_filepicker`, unabhaengig von RCW4, vorbestehend).

### Teststrategie

- Kein neues Test-Framework — bestehendes Pattern aus `tests/verify_player_grid.py` fortfuehren (Mocks, Fake-Objekte), fuer `web_api.py` zusaetzlich Flask `test_client()`.
- Pro Phase: mindestens 1 Hauptfluss- + 1 Negativfall-Test (Projektkonvention).
- Am Ende jeder Phase: `py_compile` + Verifier-Lauf, Baseline darf nicht steigen.

### Gate fuer RCW4

1. ~~Alle 15 Punkte aus dem Audit 2026-07-17 geschlossen.~~ — **Erfuellt (2026-07-18):** alle 16 Punkte aus `docs/active/rcw4_prompts/INDEX.md` (Phase 0-4, deckt die 15 Audit-Luecken 1:1 ab) sind als `[x]` markiert.
2. ~~Verifier-Baseline nicht gestiegen.~~ — **Erfuellt:** `tests/verify_player_grid.py` liefert auf `main` weiterhin ALL PASS.
3. Danach erst Scope-/Zieldatum-Entscheidung fuer den eigentlichen Wechsel (Flet als Roomcards-Default abschalten) treffen — nicht Teil dieser Lane.

**Bekannte Restluecken ausserhalb des 15-Punkte-Gates** (Nachaudit-Funde B/C vom 2026-07-18, nicht Teil der urspruenglichen 15 und nicht in `rcw4_prompts/` erfasst — daher kein Gate-Blocker, aber offen):
- B: `web_api.py` `/api/rooms` ignoriert den Parameter `tag_match_mode`.
- C: `web_launcher.py` nimmt `keywords`/`tags`/`tag_mode` entgegen, reicht sie aber nicht an URL/Server weiter — Start-Filter wirkungslos.

---

## PX3 - Mini Status/Details pro Player (Done, historisch)

> Hinweis: Diese Lane wurde vor dem Refactoring geschrieben. Der Code liegt heute in `src/player/player_render_mixin.py` und `player_state_mixin.py`.

### Scope
- Aenderungsflaeche primaer `player_grid.py` (heute: `src/player/`-Mixins)
- Bestehende Source-Type-Helper wiederverwenden
- Keine neuen Netzwerkabfragen
- Kein Layout-Umbau

### Konkrete Anzeige
Immer sichtbar, kompakt, maximal drei knappe Zeilen: Quelltyp, Kurzer Status, Host und/oder aktiver Download-Status.

### Gate fuer PX3
1. Mini-Details auf normaler Kartenbreite lesbar
2. Bestehende Player-Aktionen unveraendert nutzbar
3. Mindestens ein Negativfall gegen visuelle Ueberladung oder fehlende Daten

---

## DL1 - Download Start Dialog (Done, historisch)

> Hinweis: Lane vor dem Refactoring geschrieben. Heute: `src/player/player_download_mixin.py`, `player_window_mixin.py` (Dialog), `src/runtime/download_strategy.py`.

### Scope
- Aenderungsflaeche primaer `player_grid.py` (heute: `src/player/`-Mixins)
- `src/runtime/download_strategy.py` wiederverwenden
- Kein Log-Viewer in dieser Lane

### v1 Umfang
Minimaler Dialog mit: Strategie, Anforderungen/fehlende Tools, Zielpfad, optionaler Dateiname.

### Gate fuer DL1
1. Valid-Path funktioniert
2. Invalid-Path oder Invalid-Name wird sicher abgefangen
3. Missing-Tool/Fallback-Verhalten ist fuer Nutzer klar

---

## DL3 - Log/Error View (Done, historisch)

> Hinweis: Lane vor dem Refactoring geschrieben. Heute: `src/player/player_download_mixin.py`, `src/runtime/dl_cb.py`.

### Scope
- Aenderungsflaeche primaer `player_grid.py` (heute: `src/player/`-Mixins)
- Bestehende Log-Dateien und Pfade wiederverwenden
- Kein neues Logging-Format

### Umgesetzt
1. Recorder-Jobs bekommen beim Start einen festen `dl_cb_*.log`-Pfad.
2. Die Download-Liste bietet pro Job eine direkte Aktion "Log-Datei oeffnen".
3. Fehlende oder nicht zugeordnete Logs werden mit klarer Statusmeldung behandelt.

### Gate fuer DL3
1. Mindestens eine echte Log-Quelle aus der UI erreichbar
2. Missing-Log wird sauber behandelt
3. Keine Regression im Download-Bereich

---

## RCW1 - Hybrid-Architektur festziehen (Done, historisch)

### Scope
- Player bleibt in `player_grid.py` / Flet.
- Roomcards duerfen als getrennte Web-/HTML-UI laufen.
- Bestehende Handoff-Wege (`build_main_entry_command()`, Inbox/CLI/Feed-Kontext) bevorzugt wiederverwenden.

### v1 Umfang
1. Start-/Runtime-Modell fuer separate Roomcards festlegen.
2. Packaging-Auswirkung fuer Source- und `dist`-Runtime festlegen.
3. Kommunikationsweg Roomcards -> Player/Download festlegen.
4. Klaren Fallback definieren, falls WebView/Browser-Variante in `dist` zickt.

### Gate fuer RCW1
1. Hybrid-Zielbild fuer Source und `dist` ist konkret beschrieben.
2. Player-, Live- und Download-Handoff haben einen eindeutigen Besitzer.
3. Ein Negativfall fuer Start-/Packaging-Probleme ist mitgedacht und abgesichert.

---

## RCW2 - Separate Roomcards-Web-UI v1 (Done, historisch)

### Scope
- Neue Roomcards-UI ausserhalb des Flet-Layouts.
- Bestehende Room-Daten aus `roomlist_client.py` / Custom-Feed-Format wiederverwenden.
- Deutsche UI-Texte beibehalten.

### v1 Umfang
1. Roomcards-Fenster/App startet separat.
2. Grid, Suche, Tags und Basisaktionen bleiben verfuegbar.
3. Live-Start, Download und Room-Link bleiben sichtbar und funktionieren.
4. Bestehende Feed-Overrides (`room_url`, `playback_source`, `download_source`) bleiben nutzbar.

### Gate fuer RCW2
1. Roomcards separat startbar und benutzbar.
2. Such-/Filterfluss bleibt erhalten.
3. Live-/Download-Aktionen funktionieren ueber die definierte Schnittstelle.

---

## RCW3 - Preview-Rooms/JPEG-Streamer + Handoff (Done, historisch)

### Scope
- Preview-Rooms ueber JPEG-Frame-Logik statt echter Video-Container.
- Keine Daueranimation fuer alle Cards ungefiltert.
- Handoff zur Flet-App stabil halten.

### v1 Umfang
1. Preview-URLs aus Roomnamen ableiten.
2. Animierte Preview nur gezielt fuer sichtbare/aktive/hoverte Cards nutzen.
3. Statischer Fallback bleibt vorhanden.
4. Live-/Download-Handoff bleibt auch waehrend Preview-Aktivitaet stabil.

### Gate fuer RCW3
1. Preview-Refresh funktioniert fuer den Ziel-Scope sichtbar besser als das alte reine Bild-Neuladen.
2. Keine erkennbare Regression bei Roomcard-Aktionen oder Handoff.
3. Ein Negativfall fuer langsame oder fehlende Preview-Bilder ist sauber behandelt.

### Ausgefuehrte Schritte (RCW3)
- `preview_stream.py` implementiert: `JpegStreamer` (ffmpeg-Thread, MJPEG-Frame-Parsing via SOI/EOI, stop/start-API, daemon-Thread) und `PreviewHandoff`/`StreamHandoff`.
- Hover-Handler verdrahtet: `browser_render.py` setzt `on_hover` am aeusseren Card-Container; `browser.py` implementiert `_on_card_hover()` und `_stop_active_preview()`.
- Guard: maximal ein Streamer gleichzeitig aktiv (`_active_preview_key`). Hover auf gleiche Card ist idempotent.
- Dialog-Schliessen ruft `_stop_active_preview()` auf.
- Commit: ec1e826.
- Verifikation abgeschlossen: `test_rcw3_preview.py` (5/5 unit tests PASS), `test_rcw3_handoff.py` (5/5 scenario tests PASS).
- Bericht: `docs/rcw3_verification_report.md`

---

## Audit: docs/archive/prompts_responses vs. refactor/ (2026-07-17)

Alle 24 archivierten Prompts (E1-E3, F1-F6, G1-G6, H1, I1/I5/I6/I8/I9, T16-6,
plus 9 Sonder-Prompts) wurden gegen den aktuellen `refactor/`-Code geprüft
(Read/Grep, keine Code-Änderung). Vollständiger Report inkl. Fundstellen:
`docs/archive/prompts_responses/_audit_prompt.md` (Prompt-Vorlage) und die
drei Ausführungsbatches (`audit_batch_1.md`/`_2.md`/`_3.md` im Repo-Root,
Ergebnisse siehe Zusammenfassung unten).

### Zusammenfassung

- 18 von 24 Themen umgesetzt (2 davon mit abweichender Funktions-API, aber
  funktional gleichwertig: T16-6/dvr-hand-off).
- 4 Themen teilweise umgesetzt (F4, G1, fix_download_target_validation,
  infra_structured_download_logs).
- 5 Themen nicht umgesetzt (F3, F5, F6, H1, I6, I8, I9 — H1 vermutlich
  bewusst verworfen, Rest siehe Roadmap-Punkte 10-16 in `docs/active/TODO_COPILOT_RUNBOOK.md`).
- 1 Thema nicht verifizierbar (G4 — keine zugehörige Response-Datei
  gefunden; deckt sich mit der bereits bestehenden Pending-Lane
  `av-sync-implementieren`).

### Bereits vorhandene Lanes, die abweichend vom Original-Prompt umgesetzt wurden (kein neuer Handlungsbedarf)

- **fix_download_target_validation**: Prompt forderte FolderPicker-Fallback
  und neue Fehlermeldung "Bitte Zielverzeichnis auswählen". Tatsächlich
  umgesetzt (siehe "Neue Tasks" unten, Punkt 3) wurde stattdessen die
  Portabilität von `DEFAULT_DOWNLOAD_DIR`. Fehlermeldung "Bitte Zielpfad
  angeben." und fehlender FolderPicker sind laut dortiger Doku bewusst
  außerhalb des Scopes geblieben — kein Bug, sondern dokumentierte
  Scope-Abweichung.
- **T16-6_live_cache_handoff / dvr-hand-off**: Beide Prompts forderten eine
  API mit anderen Funktionsnamen (`stage_growing_file`, `publish_handoff`,
  `write_handoff_heartbeat`, `read_latest_handoff`). Umgesetzt wurde
  `refactor/runtime/dvr_handoff.py` mit `publish_live_cache_segment`,
  `touch_live_cache_heartbeat`, `read_live_cache_heartbeat`,
  `heartbeat_is_fresh`, `get_live_cache_segment_path`,
  `cleanup_dvr_heartbeat` — inhaltlich deckungsgleich (atomarer
  `os.replace` + Heartbeat-Datei), andere Namenskonvention.
- **infra_structured_download_logs**: Für `dl_cb.py` umgesetzt als
  `log_format_fallback()` (nicht `log_download_error()` wie im Prompt
  benannt), schreibt nach `data/download_errors.log`. Für
  `hls_download.py` weiterhin offen.

---

## Roomcards-Kartenlayout — Fix 2026-07-16 (Done)

- Kontext: Roomcards-Dialog (Screenshot 2026-07-16 05:39) wirkte unproportioniert — Bildbereich zu klein im Verhaeltnis zum Textblock, Dialog zu klein fuer die Kartenmenge (dritte Reihe abgeschnitten).
- Aenderung: `src/roomcards/browser.py` — `ROOMCARD_MAX_EXTENT` 180→200, `child_aspect_ratio` 0.65→0.72, Dialog-Container 1180×760→1600×920. `src/roomcards/browser_render.py` — `ROOMCARD_IMAGE_HEIGHT` 100→150 (Bild nimmt jetzt ~54% statt ~36% der Kartenhoehe ein).
- Betrifft nur die Flet-Variante (dual-mode `RoomcardsBrowser`, embedded + standalone); `roomcards_render.py` unveraendert.
- Verifikation: `py_compile` gruen; App neu gestartet, Nutzer hat Screenshot-Vergleich bestaetigt ("viel besser").

---

## Neue Tasks (Ergebnis Log-Analyse 2026-07-10)

Die folgenden Tasks wurden aus der Log-Analyse (docs/log_analysis_20260710.md) abgeleitet und in die TODO-Liste aufgenommen. Sie sind nach Dringlichkeit (Höhe der Nutzer-Auswirkung) sortiert — oben hat höchste Priorität.

1. fix/dl_cb_format_fallback — **Done** (Commits a1e8169, abdcf56; Fallback + strukturiertes Logging in `src/runtime/dl_cb.py`, Unit-Test vorhanden)

2. infra/structured_download_logs — **Done für dl_cb** (`log_format_fallback()` → `data/download_errors.log`); offen: gleiche Anbindung in `src/runtime/hls_download.py`.

3. fix/download_target_validation — **Done** (2026-07-16)
   - Kontext: Geplanter Fix laut `docs/PR_PLAN_fix_download_target_validation.md` beschrieb Default-Dir/mkdir/save-Verhalten, das in `player_download_mixin.py` (`open_download_dialog`, `_start_download_without_dialog`, `start_download_from_dialog`) bereits vorhanden war (Default via `_display_download_dir()`, `target_dir.mkdir(parents=True, exist_ok=True)`, `save_download_dir()` bei Bestätigung). Die Blockade "Bitte Zielpfad angeben." tritt nur bei manuell geleertem Eingabefeld auf (beabsichtigt).
   - Root Cause: `DEFAULT_DOWNLOAD_DIR` in `src/runtime/settings.py` war hartcodiert auf einen maschinenspezifischen Pfad (`E:\Neuer Ordner (2)\Neuer Ordner (3)`) — kein gültiger Default auf anderen Rechnern/Installationen.
   - Umgesetzt: `DEFAULT_DOWNLOAD_DIR` → `app_path("downloads")` (Ordner neben der App/im Projektverzeichnis; erster Versuch mit `Path.home()/Downloads` wurde verworfen, da das auf `C:` liegt und dort laut Nutzer wenig Speicherplatz frei ist). Wird bei Bedarf per bestehendem `mkdir(parents=True, exist_ok=True)` angelegt.
   - Verifikation: `py_compile` gruen; beide neuen Tests PASS; Verifier-Gesamtfehlerzahl unveraendert bei 33 (keine neue Regression).

4. test/dl_cb_error_paths — **Done** (2026-07-16)
   - Umgesetzt: 6 neue Tests in `tests/test_dl_cb_errors.py` (Ffmpeg-nicht-gefunden, IO-Fehler, Format-Fallback-Szenarien).
   - Verifikation: `py_compile` gruen; 6 neue Tests PASS; Verifier-Baseline 33 (unveraendert) ✅

5. feat/video_dl_host_adapter_routing — **Done** (2026-07-16)
   - Kontext: `download_strategy.py::get_download_strategy()` routete zuvor alles außer `chaturbate_room`/`hls_master` auf Runner `dl_cb`. `dl_cb.py` ist hart auf Chaturbate zugeschnitten und fiel fuer andere Anbieter auf generisches `yt-dlp` zurueck. Parallel existierte in `src/runtime/video_dl/` bereits eine `HostAdapter`/`HostAdapterRegistry`-Architektur (`YouTubeHostAdapter` in `extractor.py:609`), die aber nirgends aufgerufen wurde.
   - Umgesetzt: `get_download_strategy()` prueft bei `hls_media`/`hls_playlist`/`direct_media`/`http_url` jetzt zuerst `get_host_adapter(url)` (`video_dl/extractor.py`); bei Treffer → `DownloadStrategy(kind="video_dl_host", runner="video_dl")`. `chaturbate_room` bleibt unveraendert auf `dl_cb`.
   - Nicht Teil dieser Lane: keine neuen HostAdapter fuer weitere Anbieter (nur bestehender YouTube-Adapter aktiv nutzbar gemacht). Weiterfuehrung: siehe `video-del-quellen-integrieren` (Done 2026-07-18) in `docs/active/TODO_COPILOT_RUNBOOK.md`.
   - Verweis: `docs/archive/planning/plan_video_dl_host_adapter_routing.md`

---

## E3 - tkinter→Flet-Dialoge (Done, 2026-07-16)

- Plan: `docs/plan_e3_tkinter_to_flet.md`; Prompt: `docs/prompts/E3_tkinter_to_flet.txt`
- Stand: Schritt 1 (pick_local_files→FilePicker) Done; WIP-Commit 6a88920 migriert Keep/Delete-Dialog, Live-Cache-Dialog und Downloadpfad-Picker. Busy-Wait in beiden Dialog-Prompts am 2026-07-11 durch `threading.Event` ersetzt.
- Stand 2026-07-16 (Commit 76384e6, auto-commit): Zusätzlich Umstellung auf awaitbare Flet-API statt Callback-Muster — `page.overlay`→`page.services`, `dlg.open`/`page.dialog`→`page.show_dialog()`/`page.pop_dialog()`, FilePicker-Methoden jetzt `async def` mit `await`.
- tkinter-Restimport in `src/runtime/dl_cb.py` entfernt (Commit `30fa26d`) — verifiziert: keine tkinter-Referenz mehr im gesamten `src/`-Baum.
- Gate: py_compile grün ✅; Verifier-Failures = Baseline (keine Regression) ✅; Dialoge funktionieren aus Worker-Threads ✅.

---

## Branch-Reconciliation PR #43 (Done, 2026-07-16)

- Kontext: PR #43 (`feat/e3-tkinter-to-flet` → `main`) bündelt sechs Lanes aus der Autosave-Branch-Historie in einem PR. Multi-Agenten-Review der 8 am stärksten betroffenen Dateien gegen ihre Archiv-Prompts (`docs/archive/prompts_responses/`), um Scope-Vermischung zwischen den Lanes zu finden, bevor gemergt wird.
- **Kritischer Fund + Fix**: `src/player/player_recording_mixin.py` — `_prompt_recording_keep_action` blockierte den Flet-Event-Loop-Thread mit `threading.Event().wait(timeout=60)` → Selbst-Deadlock. Umgebaut auf Fire-and-Forget (`_finish_recording_keep_action` direkt im `on_click`-Handler).
- **Fix**: `src/player/player_grid.py:259` — `ft.TextButton(content=...)` (Master-Volume-Presets) auf `text=...` korrigiert.
- **Fix**: `src/player/player_download_mixin.py` — Download-Warteschlange (I5-Lane) hatte keine Persistenz; Persistenz nach `completed_downloads`-Muster ergänzt.
- **Fix (Risiko-Absicherung)**: `src/roomcards/browser.py` — Roomcards-Dialog-Container war fix auf 1600×920 gesetzt, größer als das App-Default-Fenster. `_roomcards_dialog_size()` ergänzt (begrenzt sich auf Fenstergröße − 80px, Minimum 640×480).
- Verifikation: `py_compile` grün für alle 8 Dateien; `tests/verify_player_grid.py` — Baseline vor/nach Fixes unveraendert (keine Regression).

---

## fix/pr43-squash-regressions — TextButton + child_aspect_ratio wiederhergestellt (Done, 2026-07-17)

- Kontext: Stichprobenprüfung aller seit 2026-07-01 als Done markierten Lanes gegen den tatsächlichen Code-Stand. Zwei Punkte, die das Runbook bereits als erledigt/user-bestätigt dokumentiert, waren im Code nicht wirksam.
- Root Cause: `git show a60d9b4` (PR #43) ist ein Squash-Commit ohne erhaltene Merge-Historie. Ein späterer Schritt im Squash überschrieb die korrekten Werte (`text=`, `child_aspect_ratio=0.72`) mit einem veralteten lokalen Stand (`content=`, `0.6`).
- Fix: `src/player/player_grid.py:258` — zurück auf `text=f"{preset}%"`. `src/roomcards/browser.py:137` — `child_aspect_ratio` von `0.6` auf `0.72` korrigiert.
- Verifikationsschritte: `git log --all -S "0.72"` + `git show a60d9b4` geprüft, um Ursprung der Diskrepanz zu belegen; `py_compile` grün; Diff gegen Zielwerte abgeglichen.
- Verweis: PR #45 (`worktree-fix+todo-regressions` → `main`)
