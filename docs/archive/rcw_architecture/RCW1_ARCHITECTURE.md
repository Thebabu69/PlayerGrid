# RCW1 – Hybrid-Architektur: Player (Flet) + Roomcards (Web/HTML)

## Ziel

Definiere das Runtime-Modell, die Packaging-Strategie und die Kommunikationswege zwischen dem **Flet-Player** und einer **separaten Roomcards-UI** (Web-/HTML-basiert).

Nach RCW1:
- Start-Modell und CLI-Wege sind eindeutig festgelegt
- Handoff-Schnittstelle ist dokumentiert (welche Daten fließen, über welchen Kanal)
- Packaging-Auswirkungen sind bekannt
- Fallback-Verhalten bei fehlender Web-UI ist definiert

---

## 1. Runtime-Modell (Source und dist)

### 1.1 Source-Mode (`python -m src.player ...`)

**Szenarien:**
- `--roomcards-only`: Startet **nur** Roomcards-UI (aktuell: Flet), keine Player-Instanz
- `--open-roomcards`: Startet Player + öffnet Roomcards als **eingebettete Flet-Dialog** im selben Prozess
- Standard (Player ohne Roomcards): Nur Player-Fenster, Roomcards über Menu erreichbar

**Für RCW2/RCW3 (Web-UI-Version):**
- `--roomcards-only --roomcards-web`: Startet Roomcards als **separate Web-App** (z. B. `http://localhost:8001`)
  - Roomcards-Prozess: Python HTTP-Server oder FastAPI, lädt HTML-UI
  - Kein Player-Prozess

- `--open-roomcards --roomcards-web`: Startet Player + öffnet Roomcards in **eingebettetem WebView/Browser-Tab**
  - Oder: Öffnet Roomcards im **separaten Browser-Fenster**, verbunden über gemeinsame Inbox-Dateien

---

### 1.2 Packaged-Mode (`dist\PlayerGrid.exe ...`)

**Szenarien:**
- `PlayerGrid.exe`: Standard Player, Roomcards über Menu
- `PlayerGrid.exe --roomcards-only`: Startet **nur** bundled Roomcards-Web-Server
  - Server läuft im Hintergrund
  - Default-Browser öffnet `http://localhost:8001`

- `PlayerGrid.exe --open-roomcards`: Startet Player + öffnet Roomcards in separatem Browser
  - Web-Server läuft im Hintergrund (Port 8001 oder auto-assign)
  - Default-Browser öffnet die Roomcards-URL

**Bundling:**
- Roomcards-Web-Assets (HTML, CSS, JS) sind im `_internal/` oder `assets/roomcards/` der `.exe` enthalten
- Python-Server (FastAPI/Flask/http.server) lädt diese Assets
- Bei `dist/PlayerGrid.exe` starten: Beide Prozesse können über `build_main_entry_command()` spawnen oder als Subprozesse gestartet werden

---

## 2. Kommunikationswege (Handoff)

### 2.1 Inbox-basierte Kommunikation (bereits implementiert)

**Dateien** (in `src/runtime/settings.DATA_DIR/.../`):

| Datei | Zweck | Format | Richtung | Nutzer |
|-------|-------|--------|----------|--------|
| `.inbox.json` | Roomcards → Player (Live/Download/Link-Aktionen) | JSON (siehe unten) | Roomcards → Player | Standalone Roomcards |
| `.main_app_heartbeat` | Player → Roomcards (aktive Streams zeigen) | JSON: `{timestamp, active_player_keys}` | Player → Roomcards | Standalone Roomcards |

**`.inbox.json` Format (Roomcards → Player):**
```json
{
  "action": "open_room",
  "room_url": "https://chaturbate.com/username",
  "playback_source": "https://... HLS URL ...",
  "room_metadata": {
    "username": "username",
    "room_key": "username",
    "room_url": "..."
  },
  "filter_state": {
    "keywords": "tag1,tag2",
    "tags": "latina,teen",
    "tag_mode": "all"
  },
  "timestamp": 1234567890
}
```

oder 

```json
{
  "action": "download_room",
  "room_url": "https://chaturbate.com/username",
  "download_source": "https://... HLS URL ...",
  "output_filename": "optional_custom_name.mp4",
  "timestamp": 1234567890
}
```

**`.main_app_heartbeat` Format (Player → Roomcards):**
```json
{
  "timestamp": 1234567890,
  "active_player_keys": ["https://...hls1", "https://...hls2"]
}
```

---

### 2.2 Direct-Callback-Kommunikation (für eingebettete UI, RCW1 vorerst behalten)

Wenn Roomcards als Flet-Dialog im Player eingebettet sind (`--open-roomcards` im Source-Mode):
- `RoomcardsBrowser` erhält Callbacks: `on_open_room()`, `on_download_room()`
- Player ruft diese direkt auf (kein Inbox nötig)
- Diese Logik bleibt unverändert für RCW1

---

## 3. Startfluss und CLI-Gates

### 3.1 Quellen-Modus (`python -m src.player`)

```
python -m src.player
  → build_app(..., open_roomcards_on_start=False)
  → Player-Fenster, keine Roomcards

python -m src.player --open-roomcards
  → build_app(..., open_roomcards_on_start=True)
  → Player + eingebettete Roomcards-Dialog (Flet)
  
python -m src.player --roomcards-only
  → build_roomcards_only_app(...)
  → Nur Roomcards-UI (aktuell: Flet)

python -m src.player --roomcards-only --roomcard-feed-url "http://..."
  → Roomcards mit Custom-Feed geladen
```

**Für RCW2+ (Web-Version), neue Flags:**
```
python -m src.player --roomcards-only --roomcards-web --web-port 8001
  → Startet Roomcards-Web-Server auf http://localhost:8001
  → Öffnet Browser zu dieser URL
  
python -m src.player --open-roomcards --roomcards-web
  → Startet Player
  → Startet Roomcards-Web-Server (eigener Prozess, Port 8001 oder ähnlich)
  → Öffnet Browser zu http://localhost:8001 (nicht als eingebettete Dialog)
```

---

### 3.2 Packaged-Modus (`dist\PlayerGrid.exe`)

```
dist\PlayerGrid.exe
  → build_app(...) mit Standard-Defaults
  → Player-Fenster

dist\PlayerGrid.exe --open-roomcards
  → build_app(...) mit `open_roomcards_on_start=True`
  → Player + Roomcards-Dialog (oder Web-Browser-Window, siehe 3.3)

dist\PlayerGrid.exe --roomcards-only
  → build_roomcards_only_app(...)
  → Nur Roomcards (Web-UI in packaged Mode)
  
dist\PlayerGrid.exe --roomcards-only --roomcard-feed-url "..."
  → Roomcards mit Custom-Feed
```

---

## 4. Packaging-Strategie

### 4.1 Assets und Bundling

**Roomcards-Web-Assets (neue, für RCW2+):**
- HTML: `src/roomcards/web/index.html`
- CSS: `src/roomcards/web/static/style.css`
- JS: `src/roomcards/web/static/app.js`
- Python-Server (FastAPI/minimal): `src/roomcards/web_server.py`

**PyInstaller-Bundle:**
- `--add-data "src/roomcards/web:roomcards/web"` im `build_player_exe.ps1`
- Assets landen in `dist/_internal/roomcards/web/` oder `dist/assets/roomcards/web/`

**Runtime-Pfad-Auflösung (für `dist`):**
- `src/runtime/core.py` hat `resource_path(relative_path)` zur Auflösung bundled Assets
- Server lädt: `resource_path("roomcards/web/index.html")`

---

### 4.2 Server-Start in packaged Mode

**Option A (empfohlen): Subprozess via `build_main_entry_command()`**
```python
# In __main__.py oder player_grid.py
if roomcards_web:
    server_cmd = build_main_entry_command(
        ["--run-roomcards-web-server", "--web-port", "8001"]
    )
    subprocess.Popen(server_cmd, ...)  # daemon=False, start_new_session=True
```

**Option B: In-process Server Thread**
- Flask/FastAPI läuft in eigenem Thread
- Weniger Overhead, aber weniger Isolation

---

## 5. Fallback-Verhalten

### 5.1 Wenn Browser/WebView nicht verfügbar (packaged Mode)

**Szenario:** User installiert PlayerGrid auf System ohne Standard-Browser.

**Fallback-Strategie:**
1. Versuche `webbrowser.open(url)` → Default-Browser/System-UI
2. Falls fehlschlag: Zeige Meldung mit direkter URL: `http://localhost:8001`
3. User muss manuell Browser öffnen oder CLI-Tool nutzen

**Code-Ort:** `src/player/__main__.py` oder `src/roomcards/web_server.py`

---

### 5.2 Wenn Roomcards-Web-Server nicht startet

**Szenario:** Port 8001 ist belegt, oder Server crash.

**Fallback:**
1. Versuche nächsten Port: 8002, 8003, ...
2. Nach 5 Versuchen: Error mit Hinweis ("Port belegt, bitte Browser manuell öffnen")
3. Ini-Datei speichert ggf. den letzten funktionierenden Port

---

## 6. Handoff von Roomcards → Player

### 6.1 Live-Start (Roomcard ankl.)

**Flow:**
1. Roomcards-UI: Benutzer klickt "Live öffnen" auf Roomcard
2. Roomcards schreibt JSON in `.inbox.json`: `action: "open_room"`, `room_url`, `playback_source`
3. Player liest Inbox-Datei (Poll oder via Datei-Watcher)
4. Player: `add_sources([playback_source], room_metadata=...)`
5. UI aktualisiert mit neuem Stream

---

### 6.2 Download-Start

**Flow:**
1. Roomcards-UI: Benutzer klickt "Download" auf Roomcard
2. Roomcards schreibt `.inbox.json`: `action: "download_room"`, `room_url`, `download_source`, optional `output_filename`
3. Player: Öffnet Download-Dialog mit vorgefüllten Werten
4. Benutzer bestätigt oder ändert Parameter
5. Download startet

---

## 7. Merge-Points: Was bleibt gleich, was ändert sich

### 7.1 Kein Change (RCW1 Scope)

- `src/roomcards/browser.py` bleibt unverändert (das ist die Flet-UI)
- `src/player/player_grid.py` bleibt unverändert (außer evtl. web-server subprocess starten)
- `src/runtime/settings.py` Inbox/Heartbeat-Infrastruktur bleibt
- Callbacks (`on_open_room`, `on_download_room`) bleiben

### 7.2 Neue Files (RCW2, ab dann)

- `src/roomcards/web/` (Verzeichnis)
  - `index.html`, `app.js`, `style.css`
  - Server-Code: `web_server.py` (FastAPI/Flask)

### 7.3 Änderungen in existing Files (RCW1+)

- `src/player/__main__.py`: Neue Flags `--roomcards-web`, `--web-port`
- `src/player/cli.py`: CLI-Parser erweitern
- `build_player_exe.ps1`: `--add-data` für Web-Assets

---

## 8. Entscheidungsmatrix: RCW1 v1 Design-Choices

| Entscheidung | Option A | Option B | Gewählt | Begründung |
|---|---|---|---|---|
| **Web-Framework** | FastAPI | Flask / http.server | FastAPI | Async, einfach, klein |
| **Server-Start** | Subprozess | In-process Thread | Subprozess | Isolation, weniger Deadlock-Risiko |
| **Asset-Bundling** | PyInstaller `--add-data` | Runtime `zipfile.extract()` | PyInstaller | Standard, wartbar |
| **Port-Fallback** | Auto-Increment (8001→8002→...) | Fixer Port 8001 + Error | Auto-Increment | Robuster |
| **Heartbeat-Poll** | Player schreibt alle 5s | Web-Server fragt ab | Player schreibt | Weniger Netzwerk-Chatter |

---

## 9. Definition of Done: RCW1

✅ Dieses Dokument ist die Architektur-Spec für RCW1.

Implementierungs-Schritte für RCW2+ folgen diesem Plan:
1. **RCW1**: Architektur-Spec ✓ (du liest das gerade)
2. **RCW2**: Web-UI + Handoff implementieren (separate Taskgruppe)
3. **RCW3**: Preview-Bilder/JPEG-Streaming (falls erforderlich)

---

## 10. Offene Fragen / Entscheidungsvorschläge

1. **FastAPI oder Flask?** → Empfehlung: FastAPI (async, einfach, zeitgemäß)
2. **Separate Roomcards-Web-Server binary?** → Nein, integriert in PlayerGrid.exe (weniger Komplexität)
3. **WebView (Electron-Style) oder Browser?** → Browser + webbrowser.open() (einfacher, cross-platform)
4. **Filter-State beim Handoff?** → Ja, `.inbox.json` trägt `filter_state` (Keywords, Tags) mit sich
5. **Welcher Port?** → 8001 (oder auto-fallback), reserviert in docs

---

## Referenzen

- **Runbook:** `docs/TODO_COPILOT_RUNBOOK.md` (RCW1, RCW2, RCW3 Specs)
- **Inbox-Implementierung:** `src/runtime/settings.py` (ROOMCARDS_INBOX_FILE, touch_main_app_heartbeat)
- **Aktuelle Roomcards:** `src/roomcards/browser.py` (RoomcardsBrowser)
- **CLI-Parsing:** `src/player/cli.py`
- **Runtime-Pfade:** `src/runtime/core.py` (app_path, resource_path)
