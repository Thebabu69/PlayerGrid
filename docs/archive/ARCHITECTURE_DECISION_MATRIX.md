# Architecture Decision Matrix

## Aktuelle Empfehlung

Den bestehenden Flet-basierten Player kurzfristig behalten, die Codebasis aber als Refactor-Kandidaten behandeln — nicht als stabilen Endzustand.

Hauptgründe:
- Das größte Risiko ist nicht Flet selbst, sondern die aktuelle Kopplung in `player_grid.py`, `roomcards_ui.py` und `download_settings.py`.
- Ein Framework-Wechsel löst keine langsamen Refreshes, State-Bugs oder übergroße Module.
- Die bestehende App hat funktionierende Player-, Roomcard-, Download- und Handoff-Pfade, die inkrementell stabilisiert werden können.

## Entscheidungsmatrix: Framework

| Option | Stärken | Schwächen | Empfehlung |
|---|---|---|---|
| Flet behalten | Läuft, geringes Migrationsrisiko, geteilte Python-Logik | UI-Struktur wächst, Refresh/Control-Flow schwer zu managen | Beste Kurzfrist-Wahl |
| PySide6 / Qt | Starke Desktop-Primitiven, gutes Layout, besser für große Apps | Hohe Migrationskosten, mehr Code-Rewrite | Guter Mittelfrist-Kandidat wenn UI-Komplexität wächst |
| mpv / python-vlc | Ausgereifte Media-Wiedergabe, bessere Playback-Kontrolle | Anpassungsaufwand, löst UI-Architektur nicht | Stark wenn Playback-Stabilität Hauptziel |
| Flet + Module refactorn | Niedrigstes Risiko, bewahrt Verhalten, besser testbar | Löst Framework-Grenzen nicht vollständig | **Bester sofortiger Pfad** |

**Fazit:** Flet nicht sofort ersetzen. Erst die aktuelle Architektur kleiner und expliziter machen. Danach neu bewerten ob die UI-Schicht selbst der Engpass ist.

---

## Hybrid-Architektur: Zwei Betriebsmodi

**Stand:** 2026-06-20 — Analyse von `app_runtime.py` + `src/roomcards/`

### Ist-Zustand

**`app_runtime.py`** ist derzeit ein reiner Re-Export-Shim: importiert ausschließlich aus `src.runtime`. Keine eigene Startlogik, kein Modus-Switch. Bereit zur echten Runtime-Schaltzentrale ausgebaut zu werden.

**`src/roomcards/` – Schichten:**

| Modul | Verantwortung | Status |
|---|---|---|
| `roomcards_state.py` | Reines Datenmodell (Rooms, Filter, Selektion) | stabil, auch von der Web-UI genutzt |
| `browser.py` + `browser_fetch.py` | `RoomcardsBrowser`, Abruf und clientseitige Filterung | aktiv |
| `ui/browser_render.py` | `RoomcardsRenderMixin` – Flet-UI-Renderer | **aktiver Render-Pfad** |
| `roomlist_client.py` | Chaturbate-API-Client | aktiv |
| `preview_stream.py` | `JpegStreamer` (ffmpeg-MJPEG-Pipe) + `PreviewHandoff` | fertig |
| `web/index.html` + `web/static/app.js` | kanonische Web-Variante, ausgeliefert über `web_server.py` | aktiv |
| `web_ui/roomcards_ui.html` | Hot-Reload-Quelle für die Web-UI-Entwicklung (`dev_server.py`) | aktiv (Entwicklung) |

Die Action-Buttons im HTML-Prototyp enthalten auskommentierte `fetch()`-Aufrufe gegen `http://localhost:8765/api/open-live` und `/api/start-download` — die Hybrid-Schnittstelle ist implizit bereits vorhanden.

### Ziel-Architektur

```
app_runtime.py  (Modus-Routing-Zentrale)
      │
      ├── Modus A: CLI/IPC
      │     direkte subprocess-Calls / stdin-stdout JSON-Lines
      │
      └── Modus B: Web-UI
            BridgeServer localhost:8765
            └── roomcards_ui.html (Browser-Tab oder Webview)
```

**Modus-Erkennung (Entwurf):**
1. `--mode web | --mode cli` (Kommandozeilenargument)
2. `APP_MODE=web | APP_MODE=cli` (Umgebungsvariable)
3. Fallback: `cli`

### Gemeinsamer Kern (beide Modi)

```
RoomcardsState   ← Datenmodell, UI-unabhängig
RoomcardsFetch   ← Async-Fetch
JpegStreamer     ← ffmpeg-MJPEG-Pipe
PreviewHandoff   ← Handoff-Payload, bereits serialisierbar
```

Ein paralleler Satz `roomcards_fetch/_render/_bridge` wurde am 2026-08-18 nach
`alt/unused_src_20260818/` ausgelagert; Begründung dort im README.

Der Flet-Pfad bleibt als Rückfallebene erhalten — allerdings in Gestalt von
`browser.py` + `ui/browser_render.py`, nicht über `roomcards_bridge.py`/
`roomcards_render.py`. Dieses parallele Set wurde nie verdrahtet und war zuletzt
defekt (zwölf Stub-Methoden überschrieben die echten Implementierungen, dazu
`ft.colors`/`ft.Color`, die es in Flet 0.86 nicht gibt); es liegt seit
2026-08-18 in `alt/unused_src_20260818/roomcards/`. Siehe Nachtrag in
`docs/active/TODO_COPILOT_RUNBOOK.md`.

### IPC-Schnittstelle (Modus A)

```
Eingang (stdin, JSON-Line):
  {"action": "open_live",       "room_id": "42", "url": "https://..."}
  {"action": "start_download",  "room_id": "42", "url": "...", "dir": "/pfad"}
  {"action": "list_rooms",      "filter": {"tag": "latina"}}

Ausgang (stdout, JSON-Line):
  {"status": "ok",    "action": "open_live", "pid": 12345}
  {"status": "error", "action": "open_live", "msg": "ffmpeg nicht gefunden"}
  {"status": "rooms", "data": [...]}
```

### Bridge-Server API-Endpunkte (Modus B)

| Methode | Pfad | Funktion | Backend-Modul |
|---|---|---|---|
| GET | `/api/rooms` | Gefilterte Raumliste | `RoomcardsFetch` + `RoomcardsState` |
| POST | `/api/open-live` | Player starten | `PreviewHandoff.prepare()` → subprocess |
| POST | `/api/start-download` | Download starten | ffmpeg-Wrapper |
| GET | `/api/preview/{room_id}` | JPEG-Frame streamen | `JpegStreamer` |
| GET | `/api/status` | Health-Check | — |

### Offene Punkte

1. Bridge-Server-Bibliothek: `aiohttp` vs. `fastapi`
2. Webview-Strategie: nativer Browser-Tab vs. eingebettetes Pywebview
3. `roomcards_fetch.py` Stub auf echte Chaturbate-API umstellen
4. IPC-Protokoll-Versionierung wenn externe Tools den Pfad nutzen
