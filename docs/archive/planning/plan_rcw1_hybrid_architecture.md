# RCW1 — Hybrid-Architektur: Flet Player + Web-UI Roomcards

**Status:** archived (completed) — See docs/archiv_tasks_done_20260710.md  
**Ziel:** PlayerGrid (Flet Desktop) + Roomcards (Web-UI via PyWebView)  
**Timeline:** ~2 Tage (Design + Implementierung)

---

## Architektur-Übersicht

```
┌─────────────────────────────────────────────────────────┐
│         PlayerGrid (Flet Desktop)                       │
│  - Video Player Grid (Playback, Download, Recording)   │
│  - Download Panel                                       │
│  - Settings, Menus (alles Flet)                         │
│  - Embedded Roomcards Dialog (optional)                 │
│  - IPC Interface (Inbox/Heartbeat)                      │
└──────────────────────────┬──────────────────────────────┘
                           │ IPC: Heartbeat + Inbox
                           │ (JSON Files)
                           │
┌──────────────────────────┴──────────────────────────────┐
│         Roomcards (PyWebView + HTML/CSS/JS)             │
│  - Modern Web-UI (Responsive, Hot-Reload)              │
│  - Grid, Search, Tags, Live-Start, Download            │
│  - Python Backend: REST-API (localhost:8765)           │
│  - Launcher: `--roomcards-only` oder embedded          │
└─────────────────────────────────────────────────────────┘
```

---

## Implementation Details

### Backend (Python REST-API)

```python
# refactor/roomcards/web_api.py (NEW)

from flask import Flask, jsonify, request
import threading

app = Flask(__name__)

@app.route('/api/rooms', methods=['GET'])
def get_rooms():
    """Fetch rooms from Chaturbate API or custom feed."""
    feed_url = request.args.get('feed_url')
    keywords = request.args.get('keywords', '')
    tags = request.args.get('tags', '').split(',')
    limit = request.args.get('limit', 90, type=int)
    
    # Use refactor/roomcards/roomlist_client.py
    client = RoomlistClient(feed_url=feed_url)
    rooms = client.fetch_rooms(keywords=keywords, tags=tags, limit=limit)
    return jsonify({'rooms': rooms, 'total_count': len(rooms)})

@app.route('/api/open-room', methods=['POST'])
def open_room():
    """Open room in Player (via IPC Inbox)."""
    data = request.json
    room = data.get('room')
    action = data.get('action')  # 'open' or 'download'
    
    # Write to Inbox → PlayerGrid reads and handles
    from refactor.runtime.settings import write_inbox_request
    write_inbox_request({'action': action, 'room': room})
    return jsonify({'status': 'ok'})

@app.route('/api/download-dir', methods=['GET'])
def get_download_dir():
    """Get configured download directory."""
    from refactor.runtime.settings import load_download_dir
    return jsonify({'path': str(load_download_dir())})

if __name__ == '__main__':
    app.run(host='localhost', port=8765, debug=True)
```

### Frontend (HTML anpassen)

**Datei:** `refactor/roomcards/web_ui/roomcards_ui.html`

Änderungen:
```css
:root {
  --card-w: 180px;        /* War: 220px */
  --img-h: 100px;         /* War: 124px */
}
```

Backend-Integration (Ersatz für demoPayload):
```javascript
async function fetchPayload() {
  const url = (document.getElementById("feed-url").value || "").trim();
  const keywords = (document.getElementById("keywords").value || "").trim();
  const tags = (document.getElementById("extra-tags").value || "").trim();
  
  // Fetch from REST-API
  const params = new URLSearchParams({
    feed_url: url,
    keywords: keywords,
    tags: tags,
    limit: 90
  });
  const resp = await fetch(`http://localhost:8765/api/rooms?${params}`);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

function openLive(room, roomUrl) {
  fetch('http://localhost:8765/api/open-room', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action: 'open', room: room })
  }).then(r => r.json()).then(d => setStatus(`${room.username} wird geöffnet...`));
}

function startDownload(room, roomUrl) {
  fetch('http://localhost:8765/api/open-room', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action: 'download', room: room })
  }).then(r => r.json()).then(d => setStatus(`Download vorbereitet: ${room.username}`));
}
```

### Launcher (Python)

```python
# In refactor/player/__main__.py

if parsed_args.roomcards_only:
    # Neu: Start REST-API + PyWebView
    from refactor.roomcards.web_api import app
    import webview
    
    api_thread = threading.Thread(target=lambda: app.run(port=8765), daemon=True)
    api_thread.start()
    time.sleep(0.5)  # Wait for API to start
    
    webview.create_window(
        title='Roomcards',
        url='file://' + str(Path(__file__).parent / 'web_ui' / 'roomcards_ui.html'),
        width=1280,
        height=900,
    )
    webview.start()
    raise SystemExit(0)
```

### IPC (Inbox/Heartbeat — unverändert)

- PlayerGrid schreibt `.heartbeat` mit aktiven Player-Keys
- Roomcards schreiben `.inbox.json` mit Aktionen
- PlayerGrid liest `.inbox.json` und öffnet Room/Download
- Beide Seiten bleiben entkoppelt

---

## Implementierungs-Checkliste

- [ ] PyWebView installieren (`pip install pywebview`)
- [ ] `web_api.py` schreiben (REST-API Skeleton)
- [ ] HTML anpassen (CSS-Konstanten: --card-w 180, --img-h 100)
- [ ] HTML auf localhost:8765 testen
- [ ] Launcher in `__main__.py` integrieren
- [ ] `--roomcards-only` Test
- [ ] Embedded Mode (Dialog) später

---

## Vorteile

- ✓ Moderne Web-UI (CSS, schnell zu ändern)
- ✓ Hot-Reload in Entwicklung (CSS sofort sichtbar)
- ✓ Python Backend (yt-dlp, ffmpeg bleiben)
- ✓ Desktop-Fenster (nicht Browser)
- ✓ IPC mit PlayerGrid (Heartbeat/Inbox funktionieren weiter)
- ✓ Zukunftssicher (leicht zu erweitern)

---

## Nächste Schritte

1. ✓ Design-Doc (hier)
2. `web_api.py` schreiben
3. HTML testen + anpassen
4. Launcher integrieren
5. End-to-End Test

---

## Detaillierter Umsetzungsplan (Actionable)

Ziel: in 2–3 Iterationen eine minimal funktionale Hybrid-Architektur liefern (Backend REST, Web-UI, IPC-Integration).

Phase A — Backend-Skeleton (1 Tag)
- Aufgabe: `refactor/roomcards/web_api.py` fertigstellen (GET /api/rooms, POST /api/open-room, GET /api/download-dir).
- Tests: unit-test der Endpoints (pytest + requests) gegen Test-Client (Flask test_client).
- Acceptance: `POST /api/open-room` legt eine atomare `.inbox.json` mit {timestamp, action, room} ab.
- Est.: 3–5h.

Snippet: atomische Inbox-Schreibfunktion
```python
from pathlib import Path
import json, time
INBOX = Path('.inbox.json')

def write_inbox_request(payload: dict):
    payload = dict(payload)
    payload['timestamp'] = time.time()
    tmp = INBOX.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False)
        f.flush(); f.close()
    tmp.replace(INBOX)
```

Phase B — Frontend integration (0.5–1 Tag)
- Aufgabe: adapt `refactor/roomcards/web_ui/roomcards_ui.html` to call REST endpoints; enable a dev-mode flag for `hot-reload`.
- Tests: manual UI smoke (open room, trigger download) + console logs.
- Acceptance: Open Live/Download triggers an API POST and a resulting `.inbox.json` file appears.

Phase C — Launcher & Embedded mode (0.5–1 Tag)
- Aufgabe: Integrate API startup + PyWebView window in `refactor/player/__main__.py` for `--roomcards-only` and add an option to open the web UI in an embedded dialog when the Player is running.
- Tests: Run `python -m refactor.player --roomcards-only` → window appears; API reachable at localhost:8765.
- Acceptance: Player reads `.inbox.json` and handles open/download actions.

Phase D — QA, Headless checks, and PR (0.5–1 Tag)
- Tasks: update headless verifier (alt/archive/_verify_player_grid.py) with a minimal mock of web_api interactions or add a small E2E smoke that writes an inbox request and asserts Player consumed it.
- Fixes: add missing stubs if verifier fails (tab labels, _open_download_source_in_player etc.) or adapt tests to new refactor API.
- Acceptance: Headless verifier passes or the E2E smoke demonstrates inbox→player handoff.

Risiken & Mitigations
- Port collisions: choose a configurable port (default 8765) and fail-fast with a helpful message.
- Blocking API start: run Flask in a daemon thread and check readiness before opening WebView.
- Test fragility: keep verifier tests focused on logic (mock flet/flet_video) and use filesystem-based inbox/heartbeat for E2E.

Merge / PR Guidance
- Branch: `rcw1/hybrid-roomcards` from `main`.
- Commits: small, focused (backend, frontend, launcher, docs). Include Co-authored-by trailer for Copilot commits if used.
- PR description: link to this plan, show manual test steps and sample screenshots/console logs.

Optional follow-ups
- Add a small Docker-compose dev target (flask + static server) for faster UI iteration.
- Consider live-reload via `livereload` or `browser-sync` for the HTML during development.

---

Wenn du willst, erstelle ich jetzt den Branch `rcw1/hybrid-roomcards`, implementiere das `web_api.py` Skeleton und füge die atomische `write_inbox_request()` Funktion hinzu. Oder erstelle stattdessen ein PR-Template für die Änderungen.