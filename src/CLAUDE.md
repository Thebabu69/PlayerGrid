# Architektur src/

## Module

- player/ — Mixins (state, download, settings, sources, recording); Haupt-Klasse PlayerGridFlet
- ui/ — Flet-UI-Mixins/Widgets (Render, Fenster, Dialoge, Roomcards-Rendering)
- roomcards/ — Browser-Komponente, API-Client, Web-UI (Flask); roomcards/web/ wird ausgeliefert (einzige aktive Web-UI-Variante)
- runtime/ — Core-Pfade, Download-Worker, Settings, Heartbeat/Inbox, Browser-Helper, Gap-Tracking, 4K/2K-Konverter, Trim-Tools, video_dl/

**Archiviert am 2026-08-18** (nach Erreichbarkeitsanalyse → `alt/unused_src_20260818/`):

- `roomlist/` — Gerüst-Wrapper (echte Impl.: `roomcards/roomlist_client.py`)
- `settings/` — Wrapper-Layer (echte Impl.: `runtime/settings.py`)
- `roomcards_bridge/_browser/_fetch/_render` — parallele Render-Impl. (aktiv: `ui/browser_render.py`)
- `runtime/hls_stream_extractor.py` — redundant (Logik in `download_strategy.py`)
- `runtime/audio_normalize.py` — Opt-in → inline (in `dl_cb.py`)
- `ui/player_cards.py` — Legacy (`ft.UserControl` entfernt)

**Bewusst behalten (kein Aufrufer, aber funktional):**

- `runtime/dvr_handoff.py` — Fertig getestet, noch nicht eingehängt
- `runtime/video_dl/cli.py` — Eigenständiges Werkzeug

Begründung je Datei siehe oben (kein README im Archivordner vorhanden).

## Playback-Flow

add_sources() → room_playback.py (Stream-URL) → Flet Video Card

## Download-Flow

Dialog → download_strategy.py (Klassifikation) → Worker (--run-recorder oder --run-hls-download)

- hls_download: benutzerdefinierter Dateiname möglich
- dl_cb: auto-benennt .mkv

## Roomcards

- roomlist_client.py: max 90 Rooms/API-Page, ein Hashtag an API
- Multi-Tag/Keyword-Filter: client-seitig in RoomcardsBrowser
- Handoff: Inbox/Heartbeat (standalone) oder Callbacks (embedded)
- --roomcards-only ≠ --open-roomcards (verschiedene Modi)

## Runtime

- app_path() / resource_path() für Sidecar-Files und gebundelte Tools
- build_main_entry_command() für Child-Windows/Worker
- Frozen-App-Detection (sys.frozen / _MEIPASS) in core.py
- Player-Card-Removal: sequentieller Links-Shift; nachfolgende Karten behalten
  Identität und Quelle (kein Tausch mit dem letzten Slot)
- dvr_handoff.py ist fertig + getestet, aber noch nicht in Recorder/Player eingehängt
- video_dl/cli.py ist eigenständiges Werkzeug, kein App-Pfad

## Mixin-MRO — häufige Fehlerquelle

Methoden, die sowohl im Klassenkörper von PlayerGridFlet als auch in einem Mixin
stehen, werden aus der Klasse genommen; die Mixin-Version läuft nie. Layout- und
Fenstermethoden gehören nach ui/player_window_mixin.py, nicht in player_grid.py.

### Statischer Host-Vertrag

Die Mixins werden zur Laufzeit in `PlayerGridFlet` zusammengesetzt und werden von
Pylance deshalb einzeln analysiert. Gemeinsame Attribute und Methoden, die ein
Mixin vom Host oder von einem anderen Mixin bezieht, werden in `TYPE_CHECKING`-Blöcken
beschrieben. Diese Deklarationen dürfen keinen Laufzeit-MRO verändern und benötigen
eigene Docstrings, weil die Source-Quality-Prüfung auch statische Signaturen erfasst.

## Settings

Neue Schlüssel müssen in DEFAULT_APP_SETTINGS *und* normalize_app_settings()
eingetragen werden — normalize baut das Dict aus den Defaults neu auf und
verwirft dabei jeden unbekannten Schlüssel.

## Weiterführend

- Detaillierte Datei-für-Datei-Übersicht: `docs/reference/FILE_STRUCTURE.md`
- Framework-/Architektur-Entscheidungen (archiviert, Entscheidung getroffen): `docs/archive/ARCHITECTURE_DECISION_MATRIX.md`
- Abgeschlossene Modul-Aufteilung (historisch): `docs/archive/REFACTOR_PLAN.md`
