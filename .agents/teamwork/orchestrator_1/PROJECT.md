# Project: PlayerGrid Specification Conformance & Verification

## Architecture
- **Desktop Application (Flet)**:
  - Entry points: `src/player/__main__.py`, `src/player/player_grid.py` (`PlayerGridFlet`)
  - Mixin hierarchy: `PlayerWindowMixin`, `PlayerSourcesMixin`, `PlayerRenderMixin`, `PlayerStateMixin`, `PlayerDownloadMixin`, `PlayerRecordingMixin`, `PlayerDialogsMixin`, `PlayerSettingsMixin`
  - Shortcuts: `src/player/player_grid.py` (`_on_keyboard_event`)
- **Runtime & Engines**:
  - `src/runtime/settings.py`: Single Source of Truth for settings (`.app_settings.json`, `.download_history.json`, `.active_players.json`). Atomic writes via `.tmp` and `os.replace`.
  - `src/runtime/dl_cb.py`: Recording engine (yt-dlp + ffmpeg, strict 2K/1080p, Loudnorm).
  - `src/runtime/download_strategy.py`: Source classification and tool requirements.
  - `src/runtime/hls_download.py`: Direct HLS muxing with audio/video sync filters.
  - `src/runtime/video_trim.py`: Lossless video trimming CLI.
  - `src/runtime/video_converter.py`: GPU NVENC / CPU downscaling.
  - `src/runtime/dvr_handoff.py`: DVR buffer & handoff.
  - `src/player/room_playback.py`: Chaturbate / xHamster stream resolution.
  - `src/player/room_keys.py`: Canonical room keys preventing duplicate recorders.
- **Roomcards Web-UI**:
  - `src/roomcards/web/`: Modern HTML/CSS/JS frontend (Tabs, Tag Chips, Debounce, Preview Streamer).
  - `src/roomcards/`: `web_api.py`, `web_server.py`, `web_launcher.py`, `roomlist_client.py`, `preview_stream.py`.
  - Event-based sync: `data/.active_players.json` with `psutil.pid_exists` app-PID validation.
- **Verification Suites**:
  - `pytest tests/`: Unit tests (183+ tests)
  - `tests/verify_player_grid.py`: 255 verification checks
  - `tests/check_flet_api.py`: 52 Flet 0.85/0.86 controls check
  - `tests/verify_web_ui.py`: 13 Playwright browser scenarios
  - `tests/ui/test_nonblocking_ui_handlers.py`: AST verification for non-blocking UI handlers

---

## Feature Inventory

| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| 1 | FA-PL-01 | Multi-Stream Grid: 1–8 Spalten, Stepper und Zifferntasten | M1 | Survey 1 |
| 2 | FA-PL-02 | Quellen hinzufügen (URL, Datei, Mehrfach-Eingabe, Normalisierung) | M1 | Survey 1 |
| 3 | FA-PL-03 | Playback-Auflösung Chaturbate Edge-HLS / yt-dlp | M1 | Survey 1 |
| 4 | FA-PL-04 | Sequentieller Links-Shift & dynamische Grid-Schrumpfung beim Schließen | M1 | Survey 1 |
| 5 | FA-PL-05 | Karten-Identität nach Schließen (`player-card-<id>`) | M1 | Survey 1 |
| 6 | FA-PL-06 | Nahtloses Nachladen neuer Quellen nach Schließen | M1 | Survey 1 |
| 7 | FA-PL-07 | Pro-Karten-Steuerung & Hover-Overlays (Mute, Play/Pause, Tempo, Vollbild) | M1 | Survey 1 |
| 8 | FA-PL-08 | Synchrone Lautstärkeregelung & Mute-Icon-Synchronisation | M1 | Survey 1 |
| 9 | FA-PL-09 | Sauberer leerer App-Start ohne störende Wiederherstellungspopups | M1 | Survey 1 |
| 10 | FA-PL-10 | Responsive Resize (`on_resize`) mit Mindestdimensionen | M1 | Survey 1 |
| 11 | FA-PL-11 | [Verworfen] Hover-Thumbnail auf Playerkarte (nur in Roomcards) | M1 | Survey 1 |
| 12 | FA-PL-12a | [Verworfen] Tag-Pills auf Playerkarte | M1 | Survey 1 |
| 13 | FA-PL-12b | Reconnect-Verhalten bei Netzwerkunterbrechung (max 3x) | M1 | Survey 1 |
| 14 | FA-PL-12c | Strikte 2K/1080p Prüfung ohne sub-1080p Fallback mit deutscher Meldung | M1 | Survey 1 |
| 15 | FA-PL-12d | Duration-Retry (3x 1.5s Pause, dann ffprobe Fallback) | M1 | Survey 1 |
| 16 | FA-PL-13 | Stumm-Start neuer Streams & synchrone Lautstärkeregelung | M1 | Survey 1 |
| 17 | FA-PL-14 | Chaturbate Master Edge-HLS (`#EXT-X-MEDIA:TYPE=AUDIO`) | M1 | Survey 1 |
| 18 | FA-PL-15 | Autoplay neuer Streams (`autoplay=True`) | M1 | Survey 1 |
| 19 | FA-PL-16 | Unterer Videobalken (Zeit MM:SS / MM:SS Ende HH:MM, Fortschritt) | M1 | Survey 1 |
| 20 | FA-PL-17 | Kein Neustart/Reset verbleibender Player bei Shift | M1 | Survey 1 |
| 21 | FA-PL-18 | Wachsende Aufnahmedatei ab erstem Byte im Player | M1 | Survey 1 |
| 22 | FA-PL-19 | Favoriten-Stern auf Karte für HTTP-Rooms mit Persistenz | M1 | Survey 1 |
| 23 | FA-PL-20 | Playback-only Anbieter (Pornhub/xHamster via yt-dlp) ohne Download-Button | M1 | Survey 1 |
| 24 | FA-PL-21 | xHamster-Live URLs Auflösung zu HLS-Master | M1 | Survey 1 |
| 25 | FA-PL-22 | Menüs Datei & Aufnahmen getrennt, Klickkarten statt Checkboxen | M1 | Survey 1 |
| 26 | FA-PL-23 | Medientyp-Zustand (MediaStateTracker video/image/none mit Gap-Logging) | M1 | Survey 1 |
| 27 | FA-PL-24 | Stream-Ende Erkennung & Speicher-/Lösch-Dialog | M1 | Survey 1 |
| 28 | FA-PL-25 | Master-Lautstärke: Proportionale Skalierung V_eff = V_p * V_m / 100, Mute bei 0% | M1 | Survey 1 |
| 29 | FA-PL-26 | Schließen & Abschlussabfrage mit physikalischer Löschung (.mkv + .part*) | M1 | Survey 1 |
| 30 | FA-PL-27 | Fortschrittsbalken (P10) RED_500, Anti-Jitter beim Seeking | M1 | Survey 1 |
| 31 | FA-TK-01 | Player Tastenkürzel: 1–8, F/F11 Vollbild, Esc, D, R, Strg+O/L/W/, | M1 | Survey 1 |
| 32 | FA-TK-02 | Roomcards Web-UI Shortcuts: / oder S, R, 1–4, Esc, Enter | M1 | Survey 1 |
| 33 | FA-TK-03 | Taste R im Player öffnet Web-UI | M1 | Survey 1 |
| 34 | FA-TK-04 | Strg+W sicheres Schließen des gehoverten/letzten Players | M1 | Survey 1 |
| 35 | FA-TK-05 | M / Leertaste (Hover) vs. Umschalt+M / Umschalt+Leertaste (Global) | M1 | Survey 1 |
| 36 | FA-DL-01 | Quellenklassifikation & Download-Strategie | M1 | Survey 2 |
| 37 | FA-DL-02 | Chaturbate / Web-URL Download via dl_cb.py | M1 | Survey 2 |
| 38 | FA-DL-03 | HLS Master-Playlist Download & anpassbarer Dateiname | M1 | Survey 2 |
| 39 | FA-DL-04 | Portable Validierung des Download-Pfads in settings.py | M1 | Survey 2 |
| 40 | FA-DL-05 | Auto-Aufnahme für Live-Streams in Downloadordner | M1 | Survey 2 |
| 41 | FA-DL-06 | Sichtbare Aufnahmefehler (rote Statuspillen, keine Falscherfolge) | M1 | Survey 2 |
| 42 | FA-DL-07 | Download-Panel Realtime-Aktualisierung (1s-Loop) | M1 | Survey 2 |
| 43 | FA-DL-08 | Duplikatschutz: Exakt ein Recorder pro Raum via Canonical Room Key | M1 | Survey 2 |
| 44 | FA-DL-09 | Kaskadiertes zweistufiges Prozessbaum-Beenden (q an stdin, taskkill /T /F) | M1 | Survey 2 |
| 45 | FA-DL-10 | Persistente Downloadliste in .download_history.json atomar | M1 | Survey 2 |
| 46 | FA-DL-11 | Unbegrenzte Download-Parallelität ohne künstliche Drosselungen | M1 | Survey 2 |
| 47 | FA-DL-12 | Video-Trim CLI & NVENC 4K->2K Konvertierung mit CPU-Fallback | M1 | Survey 2 |
| 48 | FA-DL-13 | DVR-Segment-Handoff (Reserve) | M1 | Survey 2 |
| 49 | FA-DL-14 | Silence- und Freeze-Erkennung (JSON-Logging) | M1 | Survey 2 |
| 50 | FA-DL-15 | Dialog „Aufnahme behalten?“ (Speichern vs. physisches Löschen .mkv/.part*) | M1 | Survey 2 |
| 51 | FA-DL-16 | Sammel-Dialog bei Beenden mit aktiven Aufnahmen (Alle behalten/löschen/einzeln) | M1 | Survey 2 |
| 52 | FA-DL-17 | Auto-Aufnahme nur für Live-Streams (keine lokalen Dateien) | M1 | Survey 2 |
| 53 | FA-DL-18 | Downloadpanel Metriken & Aggregation aller .part*-Segmente | M1 | Survey 2 |
| 54 | FA-DL-18b| Metadaten-Finalisierung bei Abschluss (size_bytes, duration_seconds, ended_at) | M1 | Survey 2 |
| 55 | FA-DL-19 | Panel-Aktionen (Listenbereinigung) vs. physische Dateilöschung | M1 | Survey 2 |
| 56 | FA-DL-20 | Bewährte Audiobasis in dl_cb.py (AAC, Loudness) | M1 | Survey 2 |
| 57 | FA-DL-21 | Verlustfreies Video-Trim CLI (`python -m src.runtime.video_trim`) | M1 | Survey 2 |
| 58 | FA-DL-22 | Download-Logs nach EXE-Gate (kompakte Nutzermeldungen) | M1 | Survey 2 |
| 59 | FA-DL-23 | Vollständige Stilllegung von Queue-Drosselungen | M1 | Survey 2 |
| 60 | FA-DL-24 | Strikte 2K/1080p Auflösung & Loudnorm in dl_cb.py | M1 | Survey 2 |
| 61 | FA-DL-25 | Download-Panel Layout (3 Tabs, blaue Chips, grüne Pillen) | M1 | Survey 2 |
| 62 | FA-DL-26 | Muxing Audio/Video-Synchronität (aresample=async=1, avoid_negative_ts) | M1 | Survey 2 |
| 63 | FA-DL-27 | [Verworfen] Cookies & SQLite Ausschluss | M1 | Survey 2 |
| 64 | FA-DL-28 | Speicherwarnung unter 5 GB im Status ohne Abbruch | M1 | Survey 2 |
| 65 | FA-QS-01 | Deutsche Benutzeroberfläche (alle Labels, Dialoge, Statusmeldungen) | M1 | Survey 2 |
| 66 | FA-QS-02 | Single Source of Truth für Einstellungen: src/runtime/settings.py | M1 | Survey 2 |
| 67 | FA-QS-03 | Portable Pfadauflösung (app_path, resource_path) | M1 | Survey 2 |
| 68 | FA-QS-04 | Standardisierte Kindprozess-Befehle (build_main_entry_command) | M1 | Survey 2 |
| 69 | FA-QS-05 | Strikt non-blocking UI-Eventhandler (AST-geprüft) | M1 | Survey 2 |
| 70 | FA-QS-06 | Vollständige Werkzeugbündelung in PlayerGrid.spec (ffmpeg, yt-dlp) | M1 | Survey 2 |
| 71 | FA-QS-07 | Flet 0.85/0.86 API-Kompatibilität (geprüft durch check_flet_api.py) | M1 | Survey 2 |
| 72 | FA-QS-08 | Manuelle Abnahmegrenzen (Hardware Audio/Video) | M1 | Survey 2 |
| 73 | FA-QS-09 | Release-Validierung DIST2/DIST2B (Clean-Windows) | M3 | Survey 2 |
| 74 | FA-QS-10 | Feste Produktentscheidungen (Flet Player, Web-UI Roomcards, MJPEG/JPEG) | M1 | Survey 2 |
| 75 | FA-QS-11 | Hohe Testqualität & Red-before-Green bei Fehlerbehebungen | M1 | Survey 2 |
| 76 | FA-QS-12 | 100% Pass aller Test-Suiten | M3 | Survey 2 |
| 77 | FA-RC-01 | Web-UI ist Standard über Menü und CLI --open-roomcards | M2 | Survey 3 |
| 78 | FA-RC-02 | Einbindung eingebettet (Callbacks) und standalone (Inbox JSON) | M2 | Survey 3 |
| 79 | FA-RC-03 | Einstellungen nur über src/runtime/settings.py (kein localStorage) | M2 | Survey 3 |
| 80 | FA-RC-04 | Vier Haupt-Tabs: Alle, Derzeit abgespielt, Favoriten live, Favoriten offline | M2 | Survey 3 |
| 81 | FA-RC-05 | Favoritenverwaltung (Stern umschalten ohne Full-Reload, Offline-Lookup) | M2 | Survey 3 |
| 82 | FA-RC-06 | Feed-Overrides bei Übergabe an Player | M2 | Survey 3 |
| 83 | FA-RC-07 | Auto-Refresh (0, 5, 10, 15, 30, 60, 120s) und Sofortfilterung | M2 | Survey 3 |
| 84 | FA-RC-08 | 30 vordefinierte Tag-Chips als Pillen | M2 | Survey 3 |
| 85 | FA-RC-09 | Extra-Tags Parsing, Normalisierung, Deduplikation | M2 | Survey 3 |
| 86 | FA-RC-10 | Filtermodus AND / OR (mathematisch AND <= OR) | M2 | Survey 3 |
| 87 | FA-RC-11 | Mehrere Tags nacheinander ohne Race Conditions | M2 | Survey 3 |
| 88 | FA-RC-12 | Getrennte Suche (Text) & Tags (Hashtags) | M2 | Survey 3 |
| 89 | FA-RC-13 | Ähnliche Rooms mit Ähnlichkeits-Score | M2 | Survey 3 |
| 90 | FA-RC-14 | Download-Verzeichnis ausgeblendet (Obfuskation auf max 2 Segmente) | M2 | Survey 3 |
| 91 | FA-RC-15 | Room-Link öffnen mit sofortiger visueller Statusrückmeldung | M2 | Survey 3 |
| 92 | FA-RC-16 | MJPEG Hover-Preview & PreviewStreamerGuard (max 1 backendweit) | M2 | Survey 3 |
| 93 | FA-RC-17 | Reservierung beim Start (30s Timeout, Release bei Fehler) | M2 | Survey 3 |
| 94 | FA-RC-18 | Fenstergröße Debounce 300ms, Mindestgröße 800x600, HTTP 400 | M2 | Survey 3 |
| 95 | FA-RC-19 | Fehler vs. Leertreffer (letzter Stand vs. leerer Filterzustand) | M2 | Survey 3 |
| 96 | FA-RC-20 | Deutsche Fehlermeldungen in web_api.py | M2 | Survey 3 |
| 97 | FA-RC-21 | HTML-Bereinigung Subjects via strip_html() | M2 | Survey 3 |
| 98 | FA-RC-22 | API-Limits (max 90 Rooms, max 1 Upstream-Tag) | M2 | Survey 3 |
| 99 | FA-RC-23 | Privates Browserfenster standardmäßig (private=True) | M2 | Survey 3 |
| 100| FA-RC-24 | Subprozess-Terminierung des Roomcards-Servers bei App-Ende | M2 | Survey 3 |
| 101| FA-RC-25 | Ereignisbasierte Aktiv-Sync (.active_players.json, app_pid Validierung) | M2 | Survey 3 |
| 102| FA-RC-26 | Tab „Derzeit abgespielt“ ignoriert Filter, sperrt Duplikat-Klick | M2 | Survey 3 |
| 103| FA-RC-27 | HTML-Bereinigung Tags/Subjects (clean_tag, strip_html) | M2 | Survey 3 |
| 104| FA-RC-28 | Hover-Vorschau für alle Karten (MouseEnter/Leave Cleanup, threaded=True) | M2 | Survey 3 |
| 105| FA-RC-29 | Lokaler Tab-Cache verhindert erneute 20s Timeouts bei Tab-Wechsel | M2 | Survey 3 |
| 106| FA-RC-30 | Layout nach Vorlage (Toolbar, Status, Tabs, Karten-Grid) | M2 | Survey 3 |

---

## Milestones

| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Core Remediation & Gap Closure | Behebung der 3 identifizierten Diskrepanzen: GAP-TK-01 (Shortcut `D`), GAP-TK-02 (`window.full_screen` Escape), GAP-DL-01 (`duration_seconds`/`log_file` in `settings.py`) + Unit Regression Tests | None | IN_PROGRESS |
| M2 | Comprehensive E2E Test Suite Track | Erstellung und Konsolidierung der umfassenden 4-Tier Test-Suite (Tiers 1–4) über alle 106 Features, Erstellung von `TEST_INFRA.md` und `TEST_READY.md` | None (parallel) | PLANNED |
| M3 | Final E2E Test Pass & Adversarial Hardening | Phase 1: 100% Pass aller E2E- und Regressions-Suiten (Pytest, Verifier, Flet API, Playwright); Phase 2: Tier 5 Adversarial Coverage Hardening via Challengers | M1, M2 | PLANNED |
| M4 | Final Victory Audit & Completion Report | Forensisches Audit durch Forensic Auditor (teamwork_preview_auditor) und Synthese des Abschlussberichts an Sentinel | M3 | PLANNED |

---

## Interface Contracts

### `src/player/player_grid.py` ↔ `src/ui/player_window_mixin.py`
- Methode zum Öffnen/Schließen des Download-Panels:
  `PlayerWindowMixin.toggle_download_panel(self, _=None) -> None`
  Aufruf in `player_grid.py:679`: `self.toggle_download_panel()` (ohne führenden Unterstrich).

### `src/player/player_grid.py` ↔ `src/ui/player_render_mixin.py` ↔ `flet.Window`
- Flet 0.85/0.86 Window Fullscreen Property:
  `window.full_screen: bool`
  `player_render_mixin.py`: liest und setzt `window.full_screen` (nicht `window.fullscreen`).
  `player_grid.py`: prüft `getattr(self.page.window, "full_screen", False)`.

### `src/runtime/settings.py` ↔ `src/player/player_settings_mixin.py`
- `_normalize_completed_download_entry(entry: dict) -> dict`:
  Muss Schlüssel `"duration_seconds"` und `"log_file"` normalisieren und im Rückgabe-Dictionary erhalten:
  ```python
  "duration_seconds": _parse_duration_seconds(entry.get("duration_seconds")),
  "log_file": _clean_str(entry.get("log_file")),
  ```
  Dadurch bleiben Spieldauer und Logpfad in `.download_history.json` persistent gespeichert.

---

## Code Layout
- Active Source: `src/` exclusively
- Legacy Archives: `alt/` (READ-ONLY, never edit)
- Tests: `tests/` exclusively
- Settings/Data Store: `data/` exclusively (via `src/runtime/settings.py`)
- Documentation: `docs/active/`
- Coordination & Metadata: `.agents/teamwork/` exclusively
