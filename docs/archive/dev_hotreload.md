# Dev hot-reload for the Roomcards web UI

This document explains how to set up a local development environment for
iterating on the Roomcards web UI (`src/roomcards/web_ui/`) and the
Flask API backing it (`src/roomcards/web_api.py`), using the
`src/roomcards/dev_server.py` helper.

## What it does

`dev_server.py`:

1. Starts the Flask app from `src/roomcards/web_api.py` in a background
   thread, listening on `http://127.0.0.1:8765`.
2. Watches `src/roomcards/web_ui/` for changes to `.html`, `.css`, and
   `.js` files.
3. On any change, it touches a reload flag file at
   `src/roomcards/.reload_flag` and prints a console message. A
   front-end shell (PyWebView window, or a simple browser page that polls
   the flag/timestamp) can use this to know when to reload.

This is a lightweight helper, not a full live-reload/HMR system: there is no
websocket push. Consumers should poll the flag file or simply refresh
manually when they see the console message.

## 1. Set up the dev environment

From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

## 2. Install minimal dependencies

Only two packages are needed for the dev server itself:

```powershell
pip install watchdog Flask
```

- `Flask` is required to run `web_api.py`.
- `watchdog` enables efficient, event-based file watching. It is optional —
  see the fallback section below if you don't want to install it.

If you also want to run the full app (player grid, roomcards UI, etc.), see
the main `start_player_app.ps1` / `CLAUDE.md` instructions for the full
dependency set (`flet`, `flet-video`, `requests`, ...).

## 3. Run the dev server

```powershell
python -m src.roomcards.dev_server
```

You should see output similar to:

```
[dev_server] Flask app started at http://127.0.0.1:8765
[dev_server] Watching E:\...\src\roomcards\web_ui with watchdog
```

Edit any file under `src/roomcards/web_ui/` (for example
`roomcards_ui.html`) and save it — the console will print:

```
[dev_server] Detected UI change, reload flag updated: ...\src\roomcards\.reload_flag
```

## 4. Open the UI

You have two easy options while developing:

### Option A — Plain browser

Open `src/roomcards/web_ui/roomcards_ui.html` directly in a browser, or
serve it via the Flask app if it exposes a route for it. The page can talk
to the API at `http://127.0.0.1:8765/api/...`. Manually refresh the page
after seeing a `[dev_server]` reload message in the console.

### Option B — PyWebView

If you use PyWebView to host the UI in a native window during development,
point it at the same HTML file / local URL and poll the
`src/roomcards/.reload_flag` file's modification time from a small
script or from the page itself (e.g. via a periodic `fetch` to a small
Flask endpoint that returns the flag's timestamp), reloading the window
when the timestamp changes.

## Fallback: no `watchdog` installed

If `watchdog` is not installed, `dev_server.py` automatically falls back to
a simple polling loop (checks file modification timestamps every second)
with zero extra dependencies beyond Flask. You'll see:

```
[dev_server] watchdog not installed; polling ... every 1.0s instead. Install it for faster, event-based reloads: pip install watchdog
```

You can reproduce this fallback manually with a minimal loop, if you ever
want to write your own watcher without `watchdog`:

```python
import time
from pathlib import Path

watched_dir = Path("src/roomcards/web_ui")
last = {p: p.stat().st_mtime for p in watched_dir.rglob("*") if p.is_file()}

while True:
    time.sleep(1)
    current = {p: p.stat().st_mtime for p in watched_dir.rglob("*") if p.is_file()}
    if current != last:
        print("UI changed, reload!")
        last = current
```

This is exactly the strategy `dev_server.py` uses internally when
`watchdog` cannot be imported.
