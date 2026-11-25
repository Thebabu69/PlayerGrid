# RCW4 Prompt-Index
Automatisch erzeugt aus dem Runbook. Zeilen ausser den `[x]`/`[ ]`-Markern nicht manuell editieren — die werden beim naechsten Lauf ueberschrieben, der Erledigt-Status bleibt jedoch erhalten.

## Phase 0 — Grundlage (Voraussetzung fuer alles Weitere)
- [x] [0.1. Embedded-Einbindung in Main-Flow: Web-UI aus `src/player/__main__.py` heraus wie Flet ansteuerbar machen (`--open-roomcards`/`--roomcards-only`-Aequivalent), inkl. `on_open_room`/`on_download_room`-Callback-Bridge zum Flet-Player.](phase0_0.1_embedded-einbindung-in-main-flow-web-ui-aus-src-player-main-.md)
- [x] [0.2. Settings-Persistenz: `web_api.py` an bestehenden `settings.py`-Store anbinden statt `localStorage` (Konvention: "einziger State-Store", keine neue Config-Datei).](phase0_0.2_settings-persistenz-web-api-py-an-bestehenden-settings-py-st.md)
- [x] [0.3. Tests: Flask-Testclient (`app.test_client()`) fuer neue `web_api.py`-Endpoints in `tests/verify_player_grid.py`; ein Negativfall (fehlende/kaputte Settings-Datei → Default-Fallback).](phase0_0.3_tests-flask-testclient-app-test-client-fuer-neue-web-api-py-.md)

## Phase 1 — Kernfunktionen, taeglich genutzt
- [x] [1. Vier Tabs (all/activity/favorites_live/favorites_offline)](phase1_1_vier-tabs-all-activity-favorites-live-favorites-offline.md)
- [x] [2. Favoriten-Management (Toggle, Filter, Offline-Lookup)](phase1_2_favoriten-management-toggle-filter-offline-lookup.md)
- [x] [3. Feed-Overrides (`room_url`/`playback_source`/`download_source`) konsistent in `roomcards_ui.html` nachziehen (Logik existiert schon in `web/static/app.js`, muss nur gemerged werden)](phase1_3_feed-overrides-room-url-playback-source-download-source-kons.md)
- [x] [4. Vollstaendiger Auto-Refresh (nicht nur Bild-Refresh, sondern Datenliste)](phase1_4_vollstaendiger-auto-refresh-nicht-nur-bild-refresh-sondern-d.md)

## Phase 2 — Sekundaere Features
- [x] [5. 30 vordefinierte Tag-Chips mit An/Aus-State](phase2_5_30-vordefinierte-tag-chips-mit-an-aus-state.md)
- [x] [6. Extra-Tags-Parsing mit Deduplikation](phase2_6_extra-tags-parsing-mit-deduplikation.md)
- [x] [7. "Aehnliche Rooms"](phase2_7_aehnliche-rooms.md)
- [x] [8. Download-Verzeichnis-Wahl per UI (FolderPicker-Aequivalent im Browser, z. B. `<input type="file" webkitdirectory>` oder Server-seitiger Picker)](phase2_8_download-verzeichnis-wahl-per-ui-folderpicker-aequivalent-im.md)
- [x] [9. Room-Link oeffnen mit Status-Feedback](phase2_9_room-link-oeffnen-mit-status-feedback.md)

## Phase 3 — Technisch aufwendig / eigenstaendiges Subsystem
- [x] [10. Preview/JPEG-Streamer bei Hover — groesster Einzelposten, da `preview_stream.py` (ffmpeg-Thread, MJPEG-Parsing) browserseitig als MJPEG-Stream-Endpoint in `web_api.py` neu exponiert werden muss (`<img src="/preview/<room>">` mit `multipart/x-mixed-replace` oder WebSocket-Frame-Push). Guard "max. ein Streamer gleichzeitig" muss serverseitig nachgebaut werden.](phase3_10_preview-jpeg-streamer-bei-hover-groesster-einzelposten-da-pr.md)

## Phase 4 — Politur
- [x] [11. Fenstergroessen-Anpassung — im Web-Kontext eher CSS/`window.resizeTo()` fuer Standalone-Fenster relevant als fuer Embedded-Iframe.](phase4_11_fenstergroessen-anpassung-im-web-kontext-eher-css-window-res.md)
- [x] [12. Differenziertes Fehler-/Leertreffer-Handling ("letzter Stand wird angezeigt")](phase4_12_differenziertes-fehler-leertreffer-handling-letzter-stand-wi.md)
- [x] [13. Deutsche UI-Texte in `web_api.py`-Fehlermeldungen (aktuell Englisch → Konventionsverstoss)](phase4_13_deutsche-ui-texte-in-web-api-py-fehlermeldungen-aktuell-engl.md)
