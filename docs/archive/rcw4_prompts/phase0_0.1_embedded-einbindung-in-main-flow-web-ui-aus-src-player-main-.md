# RCW4 Punkt 0.1: Embedded-Einbindung in Main-Flow: Web-UI aus `src/player/__main__.py` heraus wie Flet ansteuerbar machen (`--open-roomcards`/`--roomcards-only`-Aequivalent), inkl. `on_open_room`/`on_download_room`-Callback-Bridge zum Flet-Player.

## Kontext
Lane RCW4 ("Web-UI Feature-Paritaet zu Flet") aus `docs/active/TODO_COPILOT_RUNBOOK.md`,
Phase 0 — Grundlage (Voraussetzung fuer alles Weitere). Ziel dieser Lane: die Roomcards-Web-UI (`src/roomcards/web/`) auf
Feature-Paritaet zur Flet-`RoomcardsBrowser`-Variante (`src/roomcards/browser.py`)
bringen.

## Aufgabe
Embedded-Einbindung in Main-Flow: Web-UI aus `src/player/__main__.py` heraus wie Flet ansteuerbar machen (`--open-roomcards`/`--roomcards-only`-Aequivalent), inkl. `on_open_room`/`on_download_room`-Callback-Bridge zum Flet-Player.

## Vorgaben
- Deutsche UI-Texte (Labels, Dialoge, Statusmeldungen) gemaess CLAUDE.md.
- `settings.py` bleibt einziger State-Store, keine neue Config-Datei.
- Keine Aenderungen an `alt/` oder Root-Level-Python-Dateien.
- Aenderungsflaeche primaer `src/roomcards/web/`, `src/roomcards/web_server.py`,
  `src/roomcards/web_api.py`; bei Bedarf `src/player/__main__.py` fuer Verdrahtung.
- Bestehendes Verhalten der Flet-`RoomcardsBrowser`-Variante nicht veraendern.

## Tests
Mindestens 1 Hauptfluss- + 1 Negativfall-Test.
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
