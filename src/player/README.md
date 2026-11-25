# `src/player/` — Anwendungslogik

Die Extraktion aus der früheren Monolithdatei `player_grid.py` ist abgeschlossen.
`PlayerGridFlet` besteht heute aus Mixins; die Klasse selbst enthält nur noch
Konstruktion und Menüleistenaufbau.

## Mixin-Verbund

`player_grid.py` setzt die Klasse in dieser Reihenfolge zusammen:

```python
class PlayerGridFlet(
    PlayerStateMixin,      # player/player_state_mixin.py
    PlayerSettingsMixin,   # player/player_settings_mixin.py
    PlayerWindowMixin,     # ui/player_window_mixin.py
    PlayerDialogsMixin,    # ui/player_dialogs_mixin.py
    PlayerDownloadMixin,   # player/player_download_mixin.py
    PlayerRecordingMixin,  # player/player_recording_mixin.py
    PlayerSourcesMixin,    # player/player_sources_mixin.py
    PlayerRenderMixin,     # ui/player_render_mixin.py
):
```

**Reihenfolge beachten:** Definiert eine Methode sowohl im Klassenkörper als auch
in einem Mixin, gewinnt die Klasse (Python-MRO) — die Mixin-Variante wird dann nie
aufgerufen. Das war bereits mehrfach Fehlerquelle. Layout- und Fenstermethoden
gehören nach `ui/player_window_mixin.py`, nicht in `player_grid.py`.

## Dateien

| Datei | Rolle |
| --- | --- |
| `player_grid.py` | Hauptklasse, Menüleiste, Konstruktion |
| `player_state_mixin.py` | Laufzeitzustand, Snapshot/Restore, Stall-Erkennung |
| `player_download_mixin.py` | Download- und Recorder-Jobs, Download-Panel |
| `player_sources_mixin.py` | Quellen hinzufügen/entfernen, Live-Cache |
| `player_settings_mixin.py` | Anbindung an `runtime/settings.py` |
| `player_recording_mixin.py` | Aufnahmesteuerung, Keep/Delete-Dialog |
| `__main__.py` | Einstiegspunkt, Flet-App, Worker-Modi |
| `cli.py` | Argumentparser inkl. versteckter Worker-Flags |
| `room_playback.py` | Stream-URL-Auflösung für die Wiedergabe |
| `room_keys.py` | Raum-Schlüssel (Entry ↔ Download-Job) |
| `media_utils.py` | Hilfsfunktionen für Quell-Pfade und Growing-File-Probing |
| `player_session.py` | Session-Fassade für Player-State, native Video-Kommandos und Lifecycle-Ownership |

## Worker-Modi

`__main__.py` dient zugleich als Einstieg für Kindprozesse. Die Flags sind in
`cli.py` mit `argparse.SUPPRESS` versteckt:

| Flag | Wirkung |
| --- | --- |
| `--run-recorder` | Recorder-Prozess (`runtime/dl_cb.py`) |
| `--run-hls-download` | HLS-Download (`runtime/hls_download.py`) |
| `--run-video-dl` | Download über `runtime/dl_video_dl.py` |
| `--run-roomcards-web-server` | Flask-Server der Roomcards-Web-UI |

Kindprozesse immer über `build_main_entry_command()` aus `runtime/core.py`
starten — nur so funktioniert der Aufruf sowohl aus dem Quellcode als auch aus
der gepackten `.exe`.

## Konventionen

- Zustand ausschließlich über `runtime/settings.py` persistieren.
- Neue Einstellungsschlüssel in `DEFAULT_APP_SETTINGS` **und**
  `normalize_app_settings()` eintragen, sonst gehen sie beim Speichern verloren.
- Deutsche UI-Texte.
- Bei Änderungen an Player-Flow, Downloads oder Layout: Regressionstest in
  `tests/verify_player_grid.py` ergänzen.

Die laufende Session-/Ownership-Übernahme aus `Gridplayer-main/` steht im
[Referenzvergleich und Umsetzungsplan](../../docs/active/PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md).
