# `tests/roomcards/` — Tests für Raumliste & Web-UI

Testsuite für die Chaturbate-Raumliste und die Flask-Web-Oberfläche in `src/roomcards/`.

## Testdateien

| Datei | Fokus |
| --- | --- |
| `test_active_players_event_sync.py` | Ereignisbasierte Aktiv-Synchronisation in `.active_players.json` mit App-PID-Crashschutz (`FA-RC-25`) |
| `test_roomlist_contract.py` | API-Client (`RoomlistClient`), Paginierung (max. 90 Räume je Seite), Hashtag-Übergabe |
| `test_rcw3_handoff.py` | Übergabe von Räumen an den Player / Download-Dialog via Inbox & Heartbeat |
| `test_rcw3_preview.py` | JPEG-Vorschaustreamer (`JpegStreamer`) bei Mouse-Hover |
| `test_rcw4_web_api_preview.py` | `PreviewStreamerGuard` (verhindert gleichzeitige unkontrollierte Vorschau-Streams) |
| `test_web_api.py` | Flask-API Endpunkte (`/api/rooms`, `/api/window-size`, `/api/download`, `/api/open`) |
| `test_web_api_e2e.py` | End-to-End API-Szenarien mit Filterung, Tag-Matching und Paginierung |
| `test_web_subprocess.py` | Starten und Beenden des Web-Servers als Subprozess (`web_launcher.py`, `web_server.py`) |

## Ausführen

```powershell
.\.venv\Scripts\python.exe -m pytest tests\roomcards\
```
