# RCW4 Punkt 10: Preview/JPEG-Streamer bei Hover — groesster Einzelposten, da `preview_stream.py` (ffmpeg-Thread, MJPEG-Parsing) browserseitig als MJPEG-Stream-Endpoint in `web_api.py` neu exponiert werden muss (`<img src="/preview/<room>">` mit `multipart/x-mixed-replace` oder WebSocket-Frame-Push). Guard "max. ein Streamer gleichzeitig" muss serverseitig nachgebaut werden.

## Kontext
Lane RCW4 ("Web-UI Feature-Paritaet zu Flet") aus `docs/active/TODO_COPILOT_RUNBOOK.md`,
Phase 3 — Technisch aufwendig / eigenstaendiges Subsystem. Ziel dieser Lane: die Roomcards-Web-UI (`src/roomcards/web/`) auf
Feature-Paritaet zur Flet-`RoomcardsBrowser`-Variante (`src/roomcards/browser.py`)
bringen.

## Aufgabe
Preview/JPEG-Streamer bei Hover — groesster Einzelposten, da `preview_stream.py` (ffmpeg-Thread, MJPEG-Parsing) browserseitig als MJPEG-Stream-Endpoint in `web_api.py` neu exponiert werden muss (`<img src="/preview/<room>">` mit `multipart/x-mixed-replace` oder WebSocket-Frame-Push). Guard "max. ein Streamer gleichzeitig" muss serverseitig nachgebaut werden.

## Vorgaben
- Deutsche UI-Texte (Labels, Dialoge, Statusmeldungen) gemaess CLAUDE.md.
- `settings.py` bleibt einziger State-Store, keine neue Config-Datei.
- Keine Aenderungen an `alt/` oder Root-Level-Python-Dateien.
- Aenderungsflaeche primaer `src/roomcards/web/`, `src/roomcards/web_server.py`,
  `src/roomcards/web_api.py`; bei Bedarf `src/player/__main__.py` fuer Verdrahtung.
- Bestehendes Verhalten der Flet-`RoomcardsBrowser`-Variante nicht veraendern.

## Tests
Unit-Test fuer Guard-Logik (kein zweiter Streamer parallel), ein Negativfall (Preview-Quelle langsam/leer/fehlerhaft, analog `test_rcw3_preview.py`).
- Pattern aus `tests/verify_player_grid.py` fortfuehren (Mocks, Fake-Objekte,
  fuer `web_api.py` zusaetzlich Flask `test_client()`).

## Gate (RCW4 gesamt, nicht nur dieser Punkt)
- Alle 15 Punkte aus dem Audit 2026-07-17 geschlossen.
- Verifier-Baseline nicht gestiegen.
- Danach erst Scope-/Zieldatum-Entscheidung fuer den eigentlichen Wechsel (Flet als Roomcards-Default abschalten) treffen — nicht Teil dieser Lane.

## Nach Abschluss
- `python -m py_compile` fuer betroffene Dateien.
- `python .\tests\verify_player_grid.py` (Baseline darf nicht steigen).
- Runbook-Zeile fuer diesen Punkt aktualisieren, falls Status sich aendert.
