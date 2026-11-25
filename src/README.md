# `src/` — Aktive Codebasis

Der aktive PlayerGrid-Anwendungscode liegt unter `src/`. Root-Python-Dateien
und `alt/` sind historische Bestände und keine Änderungsziele.

## Paketgrenzen

- `player/` — PlayerGrid-Hauptklasse und Anwendungslogik.
- `ui/` — Flet-Controls, Dialoge sowie Fenster-/Grid-Verhalten.
- `roomcards/` — Raumliste, API und Web-UI.
- `runtime/` — Settings, Pfadauflösung, Download-Worker und Prozessdienste.

Die aktuelle Datei- und Mixin-Übersicht steht in
[`docs/reference/FILE_STRUCTURE.md`](../docs/reference/FILE_STRUCTURE.md).
Für Architekturgrenzen unter `src/` siehe [`CLAUDE.md`](CLAUDE.md).
Die geplante Übernahme nachweisbarer Verbesserungen aus `Gridplayer-main/` ist in
[`../docs/active/PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md`](../docs/active/PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md)
mit Status und Abnahmekriterien dokumentiert.

## Player- und Streamstatus

Der Laufzeitstatus ist aktuell auf mehrere Felder des jeweiligen Eintrags
verteilt und wird nicht als Streamstatus in `.app_settings.json` persistiert:

- `entry["stream_status"]` enthält Streamzustand und -grund,
  Reconnect-Zähler/-Zeitpunkt sowie Medien- und Gap-Informationen. Es wird in
  `player/player_state_mixin.py` durch `_new_stream_status()`,
  `_ensure_entry_stream_status()` und `_set_entry_stream_status()` verwaltet.
- `entry["player_state"]` enthält Wiedergabezustand, Position, Dauer,
  Lautstärke und Pausierung.
- `entry["stream_offline"]` und `entry["stream_ended"]` ergänzen den
  Lebenszyklus einer Stream-/Puffer-Wiedergabe.
- Die sichtbaren Texte, Overlays und Badges werden daraus abgeleitet, unter
  anderem durch `_stream_status_display()` und
  `ui/player_render_mixin.py::_refresh_player_detail_entry()`.
- Downloadzustände liegen separat in `active_downloads` und
  `completed_downloads`; deren Verlauf wird unabhängig vom Streamstatus
  gespeichert.

Bei Fehleranalyse daher Streamstatus, Wiedergabezustand und Downloadjob
getrennt prüfen; ein sichtbarer Status ist nicht automatisch ein persistierter
App-Status.

## Wichtige Konventionen

- `runtime/settings.py` ist der persistente Zustandsspeicher. Neue Settings
  gehören sowohl in `DEFAULT_APP_SETTINGS` als auch in
  `normalize_app_settings()`.
- `runtime/download_strategy.py` klassifiziert Downloadquellen;
  `player/room_playback.py` löst Wiedergabequellen auf. Diese Flows sind
  getrennt.
- `runtime/core.py` stellt `app_path()`, `resource_path()` und
  `build_main_entry_command()` bereit; diese für Pfade und Kindprozesse nutzen.
- UI-Texte bleiben auf Deutsch und Flet-Event-Handler non-blocking.

## Einstiegspunkte

- [`../START_COMMANDS.md`](../START_COMMANDS.md) — Start- und Betriebsbefehle.
- [`../docs/INDEX.md`](../docs/INDEX.md) — zentrale Dokumentationsnavigation.
- [`../docs/active/FUNKTIONALE_ANFORDERUNGEN.md`](../docs/active/FUNKTIONALE_ANFORDERUNGEN.md) — gewünschtes Verhalten.
- [`../docs/active/UMSETZUNGSPLAN.md`](../docs/active/UMSETZUNGSPLAN.md) — Umsetzung und Nachweise.
- [`../docs/active/RUNBOOK_REVIEW_AND_TESTING.md`](../docs/active/RUNBOOK_REVIEW_AND_TESTING.md) — Verifikation und Dokumentationsprozess.
