# `src/` — Modulübersicht

Detaillierte Übersicht der aktiven Codebasis. Pfad- und Dateiinventar als
Navigationshilfe; für aktuelles Verhalten und laufende Änderungen sind
Quellcode und die aktiven Spezifikations-/Prozessdokumente maßgeblich.

Stand: **2026-10-27** · Flet 0.85–0.86 · 53 Python-Dateien unter `src/` (46 außerhalb von `src/runtime/video_dl/` und 7 darin).

**Docstrings:** Die Konvention steht in [`docs/guides/DOCSTRING_CONVENTION.md`](../guides/DOCSTRING_CONVENTION.md); die aktuelle Einhaltung wird durch `tests/test_source_quality.py` geprüft. Diese Strukturübersicht behauptet keine vollständige Coverage.

**Archivierte Module:** 
- `alt/unused_src_20261015/`: Am 15.10.2026 archivierte Module (`browser_fetch.py`, `browser_settings.py`, `player_card_controls.py`, `scripts/`, `PlayerGrid-blindtest`). Siehe [`alt/unused_src_20261015/README.md`](../../alt/unused_src_20261015/README.md).
- `alt/unused_src_20261008/`, `alt/unused_src_20261001/`, `alt/unused_src_20260921/`, `alt/unused_src_20260819/`, `alt/unused_src_20260818/`: Ältere archivierte Bestände.

---

## 1. `src/player/` — Anwendungslogik

### Kernklasse player

**`player_grid.py`** — `PlayerGridFlet`

Setzt acht Mixins zusammen und enthält selbst nur noch Konstruktion, Shortcut-Event-Routing und den Aufbau der Menüleiste über `PlayerMenuBuilder`.

```python
class PlayerGridFlet(
    PlayerStateMixin, PlayerSettingsMixin, PlayerWindowMixin, PlayerDialogsMixin,
    PlayerDownloadMixin, PlayerRecordingMixin, PlayerSourcesMixin, PlayerRenderMixin,
):
```

> **MRO-Falle:** Eine Methode, die sowohl hier als auch in einem Mixin steht,
> wird aus der Klasse genommen — die Mixin-Version läuft nie. Layout- und
> Fenstermethoden gehören nach `ui/player_window_mixin.py`.

### Mixins in diesem Paket

| Datei                       | Klasse                 | Inhalt                                                                                      |
| --------------------------- | ---------------------- | ------------------------------------------------------------------------------------------- |
| `player_state_mixin.py`     | `PlayerStateMixin`     | Laufzeitzustand je Player, Snapshot/Restore, Stall- und Terminal-Erkennung, Lautstärke-Fade |
| `player_settings_mixin.py`  | `PlayerSettingsMixin`  | Anbindung an `runtime/settings.py`, `_resolve_initial_cols()`, Fenstergröße                 |
| `player_download_mixin.py`  | `PlayerDownloadMixin`  | Download- und Recorder-Jobs, Worker-Start, Download-Panel, I/O-Throttling                   |
| `player_recording_mixin.py` | `PlayerRecordingMixin` | Aufnahmesteuerung, O(1) Job-Zuordnung, Keep/Delete-Dialog, Plattenplatzwarnung              |
| `player_sources_mixin.py`   | `PlayerSourcesMixin`   | Quellen hinzufügen/entfernen, Hijacking-Schutz für Live-Streams, Growing-File-Player         |

Die übrigen drei Mixins liegen in `src/ui/` (siehe Abschnitt 2).

### Spezialmodule

| Datei              | Inhalt                                                                                                  |
| ------------------ | ------------------------------------------------------------------------------------------------------- |
| `__main__.py`      | Einstiegspunkt: Flet-App, CLI-Auswertung, Worker-Modi, Session-Initialisierung                          |
| `cli.py`           | Argumentparser inklusive versteckter Worker-Flags                                                       |
| `room_playback.py` | `resolve_room_playback_source()` — Stream-URL über yt-dlp & Edge-HLS                                    |
| `room_keys.py`     | `entry_room_key()`, `download_job_room_key()` — Eindeutige Zuordnung Entry ↔ Job                        |
| `media_utils.py`   | Re-Exports aus `runtime/sources.py` sowie Growing-File-Prüfung (`is_growing_mkv_source`, `probe_growing_duration`) |

### Worker-Modi

`__main__.py` ist zugleich Einstieg für Kindprozesse. Die Flags sind in `cli.py`
mit `argparse.SUPPRESS` versteckt:

| Flag                         | Ziel                      |
| ---------------------------- | ------------------------- |
| `--run-recorder`             | `runtime/dl_cb.py`        |
| `--run-hls-download`         | `runtime/hls_download.py` |
| `--run-video-dl`             | `runtime/dl_video_dl.py`  |
| `--run-roomcards-web-server` | `roomcards/web_server.py` |

Start immer über `build_main_entry_command()` aus `runtime/core.py`.

---

## 2. `src/ui/` — Flet-Oberfläche

| Datei                     | Klasse                 | Inhalt                                                                           |
| ------------------------- | ---------------------- | -------------------------------------------------------------------------------- |
| `player_render_mixin.py`  | `PlayerRenderMixin`    | Aufbau und Aktualisierung der Player-Karten, Detailzeilen, Asynchroner Duration-Monitor |
| `player_menu_builder.py`  | `PlayerMenuBuilder`    | Aufbau und Verwaltung aller Flet-Menüleisten (Datei, Verlauf, Downloads, Roomcards) |
| `player_window_mixin.py`  | `PlayerWindowMixin`    | `on_page_resized()`, `set_cols()`, Grid-Layout, Download-Panel-Höhe, Soft-Close   |
| `player_dialogs_mixin.py` | `PlayerDialogsMixin`   | Dialoge: Link, Mehrfachquellen, Verlauf, Datei, Aufnahme, Duplikatsabfrage       |

*(Hinweis: Der alte Flet-Roomcards-Renderpfad `browser_render.py` und `player_card_controls.py` wurden archiviert; aktiv ist die HTML/JS Web-UI).*

---

## 3. `src/roomcards/` — Raumliste & Web-UI

### Komponenten & Server

| Pfad                 | Inhalt                                                                          |
| -------------------- | ------------------------------------------------------------------------------- |
| `web_api.py`         | Flask-API Endpunkte (`/api/rooms`, `/api/window-size`, `/api/download`, `/api/open`, `/preview/<id>`) |
| `web_server.py`      | Flask-Server, liefert `web/` aus                                                |
| `web_launcher.py`    | startet die Web-UI als eigenen Prozess (inkl. Port-Schutz und Private-Browser)  |
| `roomlist_client.py` | `RoomlistClient` gegen `https://chaturbate.com/api/ts/roomlist/room-list/`      |
| `roomcards_state.py` | Zustand, `ROOMCARD_TAG_OPTIONS`, `matches_keywords()`                           |
| `preview_stream.py`  | `JpegStreamer` & `PreviewStreamerGuard` — Vorschaubilder bei Hover              |
| `web/`               | ausgelieferte statische Assets: `index.html` + `static/` (app.js, style.css)    |

---

## 4. `src/runtime/` — Prozesse, Pfade, Persistenz

### Pfadauflösung

**`core.py`**

- `app_path()` / `resource_path()` — immer statt `os.getcwd()` verwenden
- `resolve_command()`, `find_bundled_tool()` — gebündelte Werkzeuge
- `build_main_entry_command()` — Kindprozesse, funktioniert aus Quellcode **und** `.exe`
- Frozen-Detection über `sys.frozen` / `sys._MEIPASS`
- `append_runtime_log()` / `runtime_log_path()`

### Quell-Klassifikation

**`download_strategy.py`** — einzige Quelle der Wahrheit für Typ, Werkzeug und
Runner einer Quelle. `get_download_strategy()`, `missing_tools()`,
`describe_source_type()`, `format_strategy_report()`.

### Download-Worker

| Datei             | Inhalt                                                                                                                                                                       |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `dl_cb.py`        | yt-dlp-Worker; benennt `.mkv` automatisch. Enthält Loudness-Messung/-Normalisierung, MOOV-Remux, Freeze-Erkennung (`freezedetect_filter()`, `parse_and_log_freeze_events()`) |
| `hls_download.py` | ffmpeg/HLS-Worker; benutzerdefinierter Dateiname möglich                                                                                                                     |
| `dl_video_dl.py`  | `run_video_dl_download()` — Einstieg in den `video_dl`-Pfad                                                                                                                  |

### Quellnormalisierung & Browser

| Datei | Inhalt |
| --- | --- |
| `sources.py` | `to_media_src()`, `media_src_to_path()`, `parse_m3u8_stream_inf()` |
| `browser.py` | `open_url()` — Öffnen von URLs im System-Browser oder privat (Brave, Edge, Chrome, Firefox) |

### Video-Transformation & Gap-Tracking

| Datei | Inhalt |
| --- | --- |
| `media_state.py` | `MediaStateTracker` — Erkennt und protokolliert Transitions/Gaps bei Bild-, Video- und Offline-Wechseln |
| `video_converter.py` | `convert_4k_to_2k()` — Automatische Konvertierung von 4K zu 2K/1440p (NVENC mit libx264-Fallback) |
| `video_trim.py` | `trim_video()`, CLI — Nicht-destruktives Entfernen von Silence- und Freeze-Intervallen via FFmpeg |

### Proxy & Netzwerk

| Datei | Inhalt |
| --- | --- |
| `mouflon.py` | Lokaler HLS-Proxy für spezifische Token-Streams inkl. kontrolliertem Lifecycle |

### Persistenz

**`settings.py`** — der einzige persistente Zustandsspeicher.

- `DEFAULT_APP_SETTINGS`, `normalize_app_settings()`, `load/save_app_settings()`
- Download-Verzeichnis, Quellenhistorie, abgeschlossene Downloads, Warteschlange
- Heartbeat/IPC: `touch_main_app_heartbeat()`, `read_main_app_heartbeat()`,
  `main_app_heartbeat_is_fresh()`
- `MIN_COLS` / `MAX_COLS` (1–8) — muss zum Spalten-Stepper der Menüleiste passen

> **Fallstrick:** `normalize_app_settings()` baut das Dict aus den Defaults neu
> auf. Ein Schlüssel, der nicht in `DEFAULT_APP_SETTINGS` steht, wird bei jedem
> Speichern verworfen — neue Einstellungen immer an **beiden** Stellen eintragen.

### `video_dl/` — eigener Extraktor

| Datei             | Inhalt                                                                                                                     |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------- |
| `extractor.py`    | Host-Adapter-Routing, yt-dlp-Anbindung                                                                                     |
| `hls.py`          | Manifest-Parsing, Variantenwahl, Segment-Download, ffmpeg-Transmux                                                         |
| `sidx.py`         | SIDX-/DASH-Indexbereiche                                                                                                   |
| `host_adapter.py` | hostspezifische Sonderfälle                                                                                                |
| `_lazy.py`        | verzögerter Import schwerer Abhängigkeiten (`yt_dlp`, `m3u8`, `requests`)                                                  |
| `cli.py`          | eigenständiges Werkzeug: `python -m src.runtime.video_dl.cli` (`extract`, `sidx-download`, `hls-download`) — kein App-Pfad |

### Handoff & Recording

**`dvr_handoff.py`** — atomare Segmentübergabe Recorder → Player.

---

## Datenflüsse

### Wiedergabe

1. Nutzer fügt URL hinzu
2. `player_sources_mixin.add_sources()` → `to_media_src()` normalisiert
3. `ui/player_render_mixin.py` baut die Karte
4. Bei Play: `room_playback.resolve_room_playback_source()` ruft yt-dlp / Edge-HLS
5. Flet-`Video`-Control spielt die Remote-URL (wird bei Aufnahmen nicht auf unvollständige lokale `.part.mkv` umgebogen)

### Download & Aufnahme

1. Automatisch über `auto_record_source()` oder manueller Dialog über `ui/player_dialogs_mixin.py`
2. `download_strategy.get_download_strategy()` klassifiziert die Quelle
3. `player_download_mixin` startet den Worker per `build_main_entry_command()`
4. Worker läuft als Subprozess (`dl_cb.py` / `hls_download.py` / `dl_video_dl.py`)
5. $O(1)$-Verknüpfung im Speicher: `entry["active_download_id"] = job["id"]`
6. `player_download_mixin` pollt den Status und aktualisiert das Download-Panel

### Roomcards Web-UI

1. Menü → Roomcards oder `python -m src.player --roomcards-only --roomcards-web`
2. `web_launcher.py` startet `web_server.py` auf Port 8001 und öffnet Browser
3. Klick auf „In Grid öffnen“ oder „Aufnehmen“ ruft `/api/open` bzw. `/api/download` auf
4. Web-API schreibt Handoff-Daten in die Inbox-Datei
5. Laufende PlayerGrid-Instanz liest die Inbox und fügt den Stream direkt ins Grid ein

---

## Einstiegspunkte für häufige Aufgaben

| Aufgabe                  | Datei(en)                                                                             |
| ------------------------ | ------------------------------------------------------------------------------------- |
| UI-Komponente ergänzen   | `ui/player_render_mixin.py`                                                           |
| Menüs anpassen           | `ui/player_menu_builder.py`                                                           |
| Grid-/Fensterlayout      | `ui/player_window_mixin.py`                                                           |
| Wiedergabefehler         | `player/room_playback.py`, `runtime/core.py`                                          |
| Download-Option ergänzen | `runtime/download_strategy.py`, `player/player_download_mixin.py`                     |
| Roomcards Web-UI         | `roomcards/web/static/app.js`, `roomcards/web_api.py`                                 |
| Roomcards-API            | `roomcards/roomlist_client.py`                                                        |
| Einstellung ergänzen     | `runtime/settings.py` (Defaults **und** normalize), `player/player_settings_mixin.py` |
| Worker-Kommunikation     | `runtime/core.py`, `runtime_log_path()`                                               |
| Flet-API-Verdacht        | `python .\tests\check_flet_api.py`                                                    |

---

## Hinweise

- **Flet-API vor jedem Fix prüfen.** `tests/check_flet_api.py` prüft jede `ft.*`-Verwendung gegen das installierte Flet.
- **`Page` hat kein `__slots__`.** Falsch benannte Attribute werden still geschluckt statt zu crashen.
- **Nur ein Settings-Layer.** Maßgeblich ist `runtime/settings.py`.
- **UI-Thread blockierungsfrei halten.** Keine synchronen `sleep()`- oder `proc.wait()`-Aufrufe im UI-Thread.
