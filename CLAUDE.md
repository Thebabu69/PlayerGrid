# PlayerGrid

Windows-Desktop-App (Python/Flet) für Multi-Stream Video-Playback und -Download.

## Dokumentenrollen

- [`AGENTS.md`](AGENTS.md) ist der kurze Einstieg für Agenten.
- [`.agents/rules/playergrid_core_rules.md`](.agents/rules/playergrid_core_rules.md)
  ist die verbindliche, agentenübergreifende Quelle für gemeinsame Arbeits- und
  Verifikationsregeln.
- Diese Datei ist die ausführliche Projekt- und Technikreferenz.
- [`src/CLAUDE.md`](src/CLAUDE.md) ergänzt sie für Änderungen unter `src/`.

## Befehle

- Start: `powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1`
- Roomcards standalone: `.\.venv\Scripts\python.exe -m src.player --roomcards-only`
- Build: `powershell -ExecutionPolicy Bypass -File .\build_player_exe.ps1`
- Tests: `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py`
- Web-UI-Tests (echter Browser, Playwright): `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py` (einmalig vorher: `.\.venv\Scripts\python.exe -m playwright install chromium`). Anders als verify_player_grid.py: rendert echtes HTML/JS der Roomcards-Web-UI und klickt echte Buttons, statt Flet/Flask komplett wegzumocken.
- Flet-API-Check: `.\.venv\Scripts\python.exe .\tests\check_flet_api.py` (prüft jede `ft.*`-Verwendung gegen das installierte Flet)
- Syntax-Check: `.\.venv\Scripts\python.exe -m py_compile src/player/__main__.py src/player/player_grid.py src/runtime/core.py src/runtime/dl_cb.py`
- Kein Linter konfiguriert — nicht hinzufügen

## Flet-API-Änderungen

- Vor jedem „API xy ist veraltet"-Fix erst empirisch prüfen
  (`.\.venv\Scripts\python.exe -c "import flet as ft; ft.TextButton('x')"`),
  nicht aus dem Gedächtnis migrieren — mehrere Widgets existieren weiterhin.
- `Page` hat kein `__slots__`: falsch benannte Attribute (`on_resized`, `window_width`) werden still
  geschluckt statt zu crashen. Jedes `# type: ignore[attr-defined]` in src/ ist ein Verdachtsfall.
- Korrekt in Flet 1.1.x: `page.on_resize`, `page.window.width/height`, `page.services` (nicht `page.overlay`).
- Entwicklungsrechner und CI laufen auf Flet `1.1.3` (`requirements.txt`: `>=1.1.3,<1.2`). `flet`, `flet-desktop` und `flet-video` immer auf derselben Version halten.


## Skripte im Projektroot

- `start_player_app.ps1` — startet die App (Normalfall)
- `build_player_exe.ps1` — baut `dist\PlayerGrid.exe`
- `start_dist2_manual_smoke.ps1` — manueller Rauchtest der gebauten .exe (DIST2)
*(Hinweis: Historische Werkzeuge aus `scripts/` wurden am 15.10.2026 nach `alt/unused_src_20261015/scripts/` archiviert).*

## Schlüsseldateien

- src/player/player_grid.py — Haupt-Klasse (Mixins)
- src/player/**main**.py — Einstiegspunkt + CLI
- src/ui/ — Flet-Views/Widgets (Render-, Fenster-, Dialog-Mixins, Roomcards-Rendering)
- src/roomcards/browser.py — Dual-Mode (embedded/standalone)
- src/runtime/core.py — Pfadauflösung, Frozen-App-Detection
- src/runtime/dl_cb.py — Download-Worker (yt-dlp)
- src/runtime/hls_download.py — Download-Worker (ffmpeg)
- src/runtime/download_strategy.py — Source-Klassifikation (Single Source of Truth)
- src/runtime/settings.py — Persistenz (.app_settings.json, History)
- docs/active/RUNBOOK_REVIEW_AND_TESTING.md — aktueller Ablauf für Verifikation und Dokumentationsabgleich
- docs/active/UMSETZUNGSPLAN.md — autoritativer Entwicklungsplan
- docs/active/TODO.md — Aktueller Status

## Konventionen

- to_media_src() für Source-Normalisierung
- app_path() / resource_path() für Pfade, nie os.getcwd()
- build_main_entry_command() für Child-Prozesse

## Laufzeit- & Playback-Besonderheiten

- **Refresh- & Snapshot-Loop:** `download_refresh` und `snapshot_player_runtime_states` laufen nicht-blockierend (`< 200 ms`); aktive Seeks überspringen Snapshots (`snapshot_skipped_during_seek`), und ein `RuntimeError` auf einer zerstörten Flet-Session beendet den Refresh-Task sofort.
- **Window-Lifecycle (`src/ui/player_window_mixin.py`):** `focus` und `restore` sind entprellt (idempotentes `resume_minimized_players` über `is_minimized_paused`); beim Beenden schreibt ein `atexit`-Hook den letzten Download-/Window-Status ins Log.
- **4K-Downscale-Fallback:** Schlägt `ffmpeg -c:v h264_nvenc` fehl (Exit-Code `!= 0`, z. B. `-28`), erfolgt automatischer Retry mit `-c:v libx264`.
- **Stall-Detektion:** Prüft `delta_ms > 0` bzw. `video_reports_playing == True` bei `position_ms == 0` und loggt beide Werte (`prev_pos_ms`, `curr_pos_ms`, `delta_ms`, `video_reports_playing`) bei jedem `stall_started`-Event mit.
- **Regressionstests:** Neben `tests/verify_player_grid.py` (`_case(...)` mit Mock-`flet`/`flet_video`) decken fokussierte `pytest`-Tests unter `tests/` Timing-/Lifecycle-Fälle ab (Slow-Seek-Snapshot, Destroyed-Session-Exit, Stall-False-Positives, `focus`+`restore`-Burst, FFmpeg-Fallback).


## Tests

- Regressions-Tests in tests/verify_player_grid.py
- Pattern: Mock flet/flet_video, Fake-Page-Objekte, Logik/State testen
