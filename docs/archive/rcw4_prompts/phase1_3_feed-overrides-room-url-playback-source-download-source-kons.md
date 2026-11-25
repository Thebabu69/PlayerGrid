# RCW4 Punkt 3: Feed-Overrides (`room_url`/`playback_source`/`download_source`) konsistent in `roomcards_ui.html` nachziehen (Logik existiert schon in `web/static/app.js`, muss nur gemerged werden)

## Kontext
Lane RCW4 ("Web-UI Feature-Paritaet zu Flet") aus `docs/active/TODO_COPILOT_RUNBOOK.md`,
Phase 1 — Kernfunktionen, taeglich genutzt. Ziel dieser Lane: die Roomcards-Web-UI (`src/roomcards/web/`) auf
Feature-Paritaet zur Flet-`RoomcardsBrowser`-Variante (`src/roomcards/browser.py`)
bringen.

## Aufgabe
Feed-Overrides (`room_url`/`playback_source`/`download_source`) konsistent in `roomcards_ui.html` nachziehen (Logik existiert schon in `web/static/app.js`, muss nur gemerged werden)

## Vorgaben
- Deutsche UI-Texte (Labels, Dialoge, Statusmeldungen) gemaess CLAUDE.md.
- `settings.py` bleibt einziger State-Store, keine neue Config-Datei.
- Keine Aenderungen an `alt/` oder Root-Level-Python-Dateien.
- Aenderungsflaeche primaer `src/roomcards/web/`, `src/roomcards/web_server.py`,
  `src/roomcards/web_api.py`; bei Bedarf `src/player/__main__.py` fuer Verdrahtung.
- Bestehendes Verhalten der Flet-`RoomcardsBrowser`-Variante nicht veraendern.

## Tests
pro Feature ein Hauptfluss-Test + ein Fehlerfall (leere Treffer/fehlerhafte Feed-Daten), gespiegelt an den bestehenden Flet-Tests in `verify_player_grid.py` ("roomcards filters" etc.)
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
