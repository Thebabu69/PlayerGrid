DEVELOPER — Kurzreferenz (aus CLAUDE.md)

Zweck

Kurze Entwickler-Referenz mit wichtigsten Befehlen, Architekturhinweisen und Konventionen extrahiert aus CLAUDE.md.

Schnelle Befehle

- Launch app: powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1 [sources...]
- Standalone Roomcards: python -m src.player --roomcards-only [--roomcard-feed-url "<url>"]
- Build .exe: powershell -ExecutionPolicy Bypass -File .\build_player_exe.ps1
- Headless verification: python .\tests\verify_player_grid.py
- Syntax check (fastest): python -m py_compile src/player/__main__.py src/player/player_grid.py src/runtime/core.py src/runtime/dl_cb.py src/runtime/download_strategy.py src/runtime/hls_download.py src/runtime/settings.py src/roomcards/browser.py src/roomcards/roomlist_client.py tests\verify_player_grid.py

Wichtig: Es gibt kein repositoryweites Linter- oder Einzeltest-Runner-Kommando; das Verifier-Skript läuft komplett.

Aktiver Code und Architektur

- Aktiver Code liegt in src/. Root-level Python-Dateien sind Legacy-Archive — nicht editieren.
- Alle neuen Änderungen in src/ vornehmen.

Modul-Übersicht (Kurz)

- src/player/player_grid.py — Hauptklasse PlayerGridFlet
- src/player/player_*_mixin.py — Mixins für State, Render, Download, Dialoge
- src/player/__main__.py — Entrypoint, CLI
- src/roomcards/browser.py — RoomcardsBrowser (dual-mode)
- src/roomcards/roomlist_client.py — Chaturbate-API-Client
- src/runtime/core.py — app_path(), resource_path(), resolve_command()
- src/runtime/dl_cb.py, hls_download.py — Downloadworker (yt-dlp, ffmpeg)
- src/runtime/settings.py — persistente Einstellungen, History, Heartbeat/Inbox

Wesentliche Flows

- Playback vs Download sind getrennt: Playback → room_playback.py → Player; Download → download_strategy.py → hidden worker (--run-recorder / --run-hls-download).
- download_strategy.py ist Single Source of Truth für Klassifikation, Tool-Gating und Runner-Auswahl.
- Roomcards: client holt bis zu 90 Räume pro API-Page; Mehr-Tag-/Keyword-Filter werden clientseitig angewendet.
- Roomcards-to-player: Inbox/Heartbeat (download_settings.py) wenn Main-App aktiv; sonst neuer Prozess.

Runtime-Richtlinien

- Verwende app_path()/resource_path() statt os.getcwd() für sidecar Dateien und gebundene Tools.
- Verwende build_main_entry_command() zum Starten von Child-Prozessen (funktioniert aus Source & dist).
- Frozen-App-Erkennung in src/runtime/core.py (sys.frozen / _MEIPASS).
- src/runtime/settings.py verwaltet .download_dir.txt, .app_settings.json, inbox/heartbeat.

Konventionen

- 4-space Indentation, snake_case
- Deutsche UI-Texte beibehalten
- to_media_src() für Source-Normalisierung wiederverwenden
- Player-Card-Entfernung: letztes Card in die Lücke swappen, nicht komplette Rebuilds
- Roomcards: embedded = callbacks; standalone = inbox-files/spawn

Commits & PR

- Commit-Messages: kurze imperative Subjekte (Add, Fix, Refactor)
- PRs: Kurzsummary, ausgeführte Kommandos, Screenshots/Logs falls UI-Änderung; verweise auf docs/TODO_COPILOT_RUNBOOK.md wenn relevant

Testing

- Regressionen in alt\_verify_player_grid.py hinzufügen; mocks für flet/flet_video verwenden.
- Für UI-Änderungen müssen sichtbare Endzustände geprüft werden.

Quelle: Auszüge aus CLAUDE.md (Datum der Übernahme).

---
Refactor docs — Kernauszug (aus src/docs)

Ziele & Regeln

- Kopplung reduzieren; klare Verantwortlichkeiten pro Modul.
- Kurzfristig: intra-file Gruppierung; mittelfristig: Auslagerung in separate Module.
- Langfristig: keine monolithischen UI/State/Download Dateien.

Reihenfolge der Arbeiten (Kurz)

Diese Aufteilung ist seit 2026-07 abgeschlossen; der Abschnitt bleibt als
Historie stehen. Der heutige Zuschnitt steht in `docs/reference/FILE_STRUCTURE.md`.

1. ~~app_runtime/core: Pfad- und Bundled-Tool-Helfer stabilisieren~~ — erledigt (`src/runtime/core.py`)
2. ~~player_grid aufteilen~~ — erledigt; die Mixins heissen heute `player_state_mixin`,
   `player_sources_mixin`, `player_download_mixin`, `player_recording_mixin`,
   `player_settings_mixin` (in `src/player/`) sowie `player_render_mixin`,
   `player_window_mixin`, `player_dialogs_mixin` (in `src/ui/`)
3. ~~roomcards aufteilen in fetch, state, render, bridge~~ — erledigt als
   `browser_fetch`/`roomcards_state`/`ui/browser_render`; ein paralleler
   `bridge`-Versuch wurde nie verdrahtet und liegt in `alt/unused_src_20260818/`
4. ~~download_settings trennen~~ — erledigt; alles in `src/runtime/settings.py`

Wichtige Dateien (häufig referenziert)

- src/player/player_grid.py — PlayerGridFlet (Mixins)
- src/player/player_*_mixin.py — State, Render, Download, Sources, Recording
- src/roomcards/browser.py — RoomcardsBrowser (embedded / standalone)
- src/runtime/core.py — app_path, resource_path, build_main_entry_command, resolve_command
- src/runtime/download_strategy.py — Source-Klassifikation & Runner-Auswahl
- src/runtime/dl_cb.py, hls_download.py — Download-Worker (yt-dlp, ffmpeg)
- src/runtime/settings.py — Persistente Settings, Inbox, Heartbeat (einziger State-Store)

Weiteres: docs/reference/FILE_STRUCTURE.md und ARCHITECTURE_DECISION_MATRIX.md halten die Modul-Übersicht und die Architekturentscheidungen. Der abgeschlossene Aufteilungsplan liegt in docs/archive/REFACTOR_PLAN.md.
