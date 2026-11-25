# `src/roomcards/` — Raumliste

Die Extraktion aus der früheren `roomcards_ui.py` ist abgeschlossen.
`RoomcardsBrowser` in `browser.py` ist die Hauptklasse und arbeitet in zwei Modi.

## Zwei Betriebsarten

| Modus | Aufruf | Handoff zum Player |
| --- | --- | --- |
| **Eingebettet** | Menü → Roomcards in der Hauptanwendung | direkte Callbacks (`on_open_room`, `on_download_room`) |
| **Standalone** | `python -m src.player --roomcards-only` | Inbox-Datei + Heartbeat über `runtime/settings.py` |

`--roomcards-only` und `--open-roomcards` sind **nicht** dasselbe: Ersteres startet
nur die Raumliste als eigene Anwendung, Letzteres öffnet sie in der laufenden
Hauptanwendung.

Zusätzlich gibt es eine Web-Oberfläche:
`python -m src.player --roomcards-only --roomcards-web [--web-port 8001]`
Mit `--roomcards-private` wird sie, sofern Brave/Edge/Chrome/Firefox erkannt
wird, in einem privaten Browserfenster geöffnet.

## Dateien

| Datei | Rolle |
| --- | --- |
| `browser.py` | `RoomcardsBrowser` — Hauptklasse, setzt die Mixins zusammen |
| `browser_actions.py` | Öffnen, favorisieren, Download starten |
| `browser_fetch.py` | Datenabruf und clientseitige Filterung |
| `browser_settings.py` | Einstellungen (Intervall, Abruflimit) |
| `roomcards_state.py` | Zustand, Tag-Optionen, Keyword-Abgleich |
| `roomlist_client.py` | Chaturbate-API-Client |
| `preview_stream.py` | JPEG-Vorschaustream (`JpegStreamer`) |

Das Rendering liegt bewusst außerhalb dieses Pakets:
**`src/ui/browser_render.py`** (`RoomcardsRenderMixin`).

## Web-UI

| Pfad | Rolle |
| --- | --- |
| `web_api.py` | Flask-API (benötigt `flask`) |
| `web_server.py` | Flask-Server, liefert `web/` aus |
| `web_launcher.py` | startet die Web-UI als eigenen Prozess |
| `web/` | ausgelieferte Assets: `index.html` + `static/` — die einzige aktive Web-UI-Variante |

`dev_server.py` + `web_ui/` (Hot-Reload für einen abgelösten Prototyp,
`roomcards_ui.html`, nicht die kanonische `web/`-Variante) sind archiviert:
`alt/unused_src_20260819/roomcards/`. Details: `docs/archive/dev_hotreload.md`.

## Grenzen der API

- Höchstens **90 Räume** pro API-Seite.
- Nur **ein Hashtag** wird an die API übergeben.
- Mehrfach-Tags und Keyword-Filter laufen deshalb **clientseitig** in
  `browser_fetch.py`, nicht serverseitig.

## Konventionen

- Zustand ausschließlich über `runtime/settings.py`.
- Deutsche UI-Texte.
- Callbacks (`on_open_room`, `on_download_room`, `on_settings_changed`,
  `on_player_action`) sind Instanzattribute und dürfen `None` sein — vor dem
  Aufruf prüfen.
