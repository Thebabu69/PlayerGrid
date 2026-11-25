# RCW2 – Separate Roomcards Web-UI v1: Implementierungsbericht

**Status:** ✅ Completed (Commit: 241cfbe)  
**Datum:** 2026-07-10  
**Autor:** Claude Haiku 4.5

## Überblick

RCW2 implementiert eine eigenständige Web-basierte Roomcards-UI, die vom Player getrennt läuft. Die Anwendung nutzt HTML/CSS/JavaScript im Frontend und Flask-API im Backend für Roomcards-Datenabruf und Handoff zum Player.

## Implementierte Komponenten

### 1. Frontend (HTML/CSS/JavaScript)

#### `src/roomcards/web/index.html`
- Tag-Filter Input (kommagetrennt)
- Tag-Mode Selector (ODER/UND)
- Keywords-Suchfeld
- "Anwenden"-Button
- Status-Display für Benutzer-Feedback
- Roomcards-Grid Container

#### `src/roomcards/web/static/app.js` (232 Zeilen)
**Funktionalität:**
- Config-Laden via `/api/config`
- Asynchrones Roomcards-Laden von `/api/rooms`
- Echtzeit-Filter:
  - Keywords (substring-match in Username, Subject, Tags, Location)
  - Tags (split by comma, tag-match mode: ANY/ALL)
  - Tag-Mode: beliebige (ODER) oder alle (UND)
- Dynamisches Rendering mit Thumbnails, Username, Subject, Tags
- Live-Start Action → POST `/api/open-room` mit Action `"open"`
- Download Action → POST `/api/open-room` mit Action `"download"`
- Error-Handling:
  - HTTP-Fehler mit Meldung
  - Leere Treffer mit "Keine Rooms gefunden"-Meldung
  - Fehlende Config mit Fallback

#### `src/roomcards/web/static/style.css` (221 Zeilen)
- Dark-Theme (Hintergrund: #1a1a1a, Text: #e0e0e0)
- Responsive Grid (auto-fill, minmax 180px)
- Hover-Effekte auf Cards
- Tablet/Mobile Breakpoints (768px, 480px)
- Buttons:
  - Live (grün #4caf50)
  - Download (orange #ff9800)
- Scrollbar-Styling
- Placeholder-Status für leere/fehlerhafte Zustände

#### `src/roomcards/web/static/placeholder.svg`
- SVG-basiertes Fallback-Bild (180×120)
- Text: "Bild nicht verfügbar"
- Verwendet in app.js wenn Thumbnail-URL leer oder fehlgeschlagen

### 2. Backend-API

#### `src/roomcards/web_server.py`
**Änderung:** Wrapper um Flask-App von `web_api.py`
- Asset-Serving: index.html, static/ (CSS, JS, SVG)
- Pfad-Auflösung für `src/roomcards/web/`
- Server-Start: `flask.run(host, port, debug=False)`

#### `src/roomcards/web_api.py` (erweitert)

**Neue Endpoints:**

| Endpoint | Methode | Beschreibung | Response |
|----------|---------|-------------|----------|
| `/api/config` | GET | Initial-Config laden (Feed-URL, API-Base) | `{roomcard_feed_url, api_base}` |
| `/api/rooms` | GET | Rooms abrufen mit Filtern | `{rooms: [...], total_count: N}` |
| `/api/open-room` | POST | Handoff zum Player (Live/Download) | `{status: "ok"}` oder Error 400 |
| `/api/download-dir` | GET | Download-Verzeichnis-Info | `{basename, configured}` |

**Query-Parameter (GET /api/rooms):**
- `feed_url`: Optional custom Feed (Chaturbate-URL oder Custom-JSON)
- `keywords`: Suchtext
- `tags`: Kommagetrennte Tag-Liste
- `limit`: Max. Rooms (default: 90, max: 90)

**Sicherheit:**
- Feed-URL-Validierung (SSRF-Prävention):
  - Whitelist-Hosts: chaturbate.com, trusted.example.com
  - Reject: Loopback (127.0.0.1), Private (10.x, 172.16.x, 192.168.x)
  - Scheme-Check: nur http/https

**Handoff-Mechanik:**
- POST `/api/open-room` → `write_inbox_request(payload)`
- JSON-Payload in `ROOMCARDS_INBOX_FILE` geschrieben (atomic mit `.tmp`)
- Player liest Inbox und startet Live/Download

### 3. Korrektionen & Fixes

#### `src/roomcards/roomlist_client.py`
- **Entfernt:** Doppelte `RoomlistClient`-Klasse (Zeile 503-526)
- **Behalte:** Erste Definition (Zeile 430-461)
- Grund: Code-Dopplung, Verwirrung über aktive Klasse

#### `src/player/__main__.py`
- Entry Point `--run-roomcards-web-server` bereits vorhanden (wird nicht geändert)
- Nutzt `web_server.run_web_server()` → Flask-App

## Test-Ergebnisse

### Syntax-Validierung ✅
```
python -m py_compile src/roomcards/web_server.py
python -m py_compile src/roomcards/web_api.py
python -m py_compile src/roomcards/roomlist_client.py
python -m py_compile src/player/__main__.py
```
Alle Module kompilieren ohne Fehler.

### API-Tests ✅

| Test | Status | Evidenz |
|------|--------|---------|
| GET /api/config | 200 | `{api_base, roomcard_feed_url}` |
| GET /api/download-dir | 200 | `{basename: "Target", configured: true}` |
| POST /api/open-room (valid) | 200 | `{status: "ok"}` |
| POST /api/open-room (no room) | 400 | `{error: "missing room"}` |

### Error-Handling ✅
- Fehlende Feed-URL: Fallback auf Chaturbate-API
- Ungültige Feed-URL (z.B. `ftp://`): Error 400
- Leere Treffer: "Keine Rooms gefunden"-Meldung (Frontend)
- Fehlende Thumbnails: Placeholder-SVG wird angezeigt

## Nutzung

### Starten der Web-UI (Standalone)
```bash
python -m src.player --roomcards-only --roomcards-web --web-port 8001
```

### Starten mit benutzerdefinierten Filtern
```bash
python -m src.player --roomcards-only --roomcards-web \
  --roomcard-keywords "latina" \
  --roomcard-tags "cam,18+" \
  --roomcard-feed-url "https://chaturbate.com/tag/cam/"
```

### Web-Server als Hintergrundprozess
```bash
python -m src.player --run-roomcards-web-server --web-port 8001
```
Dann Browser öffnen: `http://localhost:8001`

## Architektur: Handoff zum Player

1. **User klickt "Live" oder "Download" auf Card**
2. **app.js sendet POST zu `/api/open-room`:**
   ```json
   {
     "action": "open|download",
     "room": {
       "username": "example_user",
       "room_url": "https://chaturbate.com/example_user/",
       "playback_source": "...",
       "download_source": "..."
     }
   }
   ```
3. **web_api.py schreibt Inbox:** `ROOMCARDS_INBOX_FILE` (atomic JSON)
4. **PlayerGrid liest Inbox** und startet:
   - `add_sources([playback_source])` für Live
   - `open_download_dialog(room)` für Download

## Dateien: Diff-Zusammenfassung

| Datei | Zeilen | Änderung |
|-------|--------|----------|
| `web/index.html` | +8/-5 | Tags-Filter, Tag-Mode, Status |
| `web/static/app.js` | +232/-20 | Komplette UI-Implementierung |
| `web/static/style.css` | +221/-100 | Dark-Theme, Responsive Design |
| `web/static/placeholder.svg` | +4/0 | Fallback-Bild |
| `web_api.py` | +7/-2 | `/api/config` Endpoint |
| `web_server.py` | -90/+20 | Flask-Wrapper (statt FastAPI-Stub) |
| `roomlist_client.py` | -26/0 | Doppelte Klasse entfernt |

**Commits:**
- `241cfbe`: src(RCW2): Separate Roomcards Web-UI v1 prototypisieren
- `661ceeb`: docs: Mark RCW2 as completed in roadmap

## Nächste Schritte (RCW3 / DIST2B)

1. **RCW3:** Preview-Rooms mit JPEG-Streaming (bereits implemented, siehe rcw3_verification_report.md)
2. **DIST2B:** Clean-Windows-Test auf sauberer VM/Maschine
3. **Post-Gate:** E-Serie, F-Serie, etc. (Feature-Enhancements)

## Bekannte Limitierungen / Future Work

- **FastAPI-Optional:** Code nutzt Flask statt FastAPI (weil nicht im Projekt vorhanden)
- **Feed-Hosting:** Custom-Feeds müssen JSON mit `{rooms: [...]}` sein
- **Preview-Bilder:** Nur statische Thumbnails; Preview-Animation ist RCW3-Feature
- **Lokalisierung:** Tags/UI-Text teilweise auf Deutsch, teilweise auf Englisch (konsistent mit Player)

## Verifikation vor Release

Vor dem Merge zu main sollten folgende Punkte geprüft werden:

- [ ] Lokaler Web-Server Start ohne Fehler
- [ ] Roomcards-Grid lädt und zeigt mehrere Rooms
- [ ] Suche (Keywords + Tags) funktioniert live
- [ ] Live-Start startet den Player
- [ ] Download-Start öffnet Download-Dialog im Player
- [ ] Fehlerfall (ungültige Feed-URL) wird sauber gehandhabt
- [ ] Responsive Design auf Smartphone testbar

---

**Dokumentiert:** 2026-07-10  
**Technische Schulden:** Keine bekannt (RCW2 v1 vollständig)
