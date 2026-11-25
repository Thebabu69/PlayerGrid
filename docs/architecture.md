# PlayerGrid-Architektur und Ownership

Stand: 2026-11-24

Dieses Dokument ist die verbindliche Ownership-Karte für die aktuelle
PlayerGrid-Struktur. Jede Verantwortung hat genau einen aktiven Owner;
Delegation über Mixins oder Builder ist erlaubt, eine zweite fachliche
Implementierung derselben Verantwortung nicht.

## Laufzeitstruktur

```text
PlayerGridFlet
├── PlayerStateMixin       Player-State, Snapshot, Statusableitung
│   └── PlayerSession      Video-Kommandos, Seek-/Dispose-Lifecycle
├── PlayerSettingsMixin   Persistente Einstellungen
├── PlayerWindowMixin     Fenster, Viewport, Layout, Reflow, Close-Lifecycle
├── PlayerDialogsMixin    Dialoge
├── PlayerDownloadMixin   Download-Refresh, Worker und Downloadpanel
├── PlayerRecordingMixin  Aufnahmeaktionen und Finalisierung
├── PlayerSourcesMixin    Quellen und Growing-Media-Einstieg
└── PlayerRenderMixin     Karten, Controls, Overlays und UI-Sync
```

`PlayerGridFlet` (`src/player/player_grid.py`) ist ausschließlich der
Zusammensetzungs- und Koordinationspunkt. Globale Aktionen dürfen dort
delegieren; Fenster-, Layout- und Player-Detail-Implementierungen gehören in
die jeweiligen Owner.

## Owner-Tabelle

| Verantwortung | Aktiver Owner | Delegaten |
|---|---|---|
| App-Komposition und globale Koordination | `src/player/player_grid.py` | Mixins, Builder |
| Player-State, Snapshot, Status und Diagnosekontext | `src/player/player_state_mixin.py` | Session, Render-Mixin |
| Native Play/Pause, Seek, Volume und Dispose | `src/player/player_session.py` | State-Mixin für Lookup |
| Karten, Controls, Badge, Overlay und UI-Sync | `src/ui/player_render_mixin.py` | `player_card_builder.py` |
| Fenster, Grid-Viewport und Reflow | `src/ui/player_window_mixin.py` | keine zweite Layout-Implementierung |
| Dialoge | `src/ui/player_dialogs_mixin.py` | Dialog-Builder |
| Download-Refresh, Session-Abbruch und Worker-Status | `src/player/player_download_mixin.py` | Downloader-Module |
| Aufnahme-Lifecycle | `src/player/player_recording_mixin.py` | Runtime-Worker |
| Quellen und Growing-Media | `src/player/player_sources_mixin.py` | `growing_file_manager.py` |
| Persistente Einstellungen | `src/player/player_settings_mixin.py` / `src/runtime/settings.py` | Settings-UI |
| Download-Quellklassifikation | `src/runtime/download_strategy.py` | keine Playback-Auflösung |
| Playback-URL-Auflösung | `src/player/room_playback.py` | keine Downloadklassifikation |

## MRO-Regeln

- Die deklarierte MRO steht in `PlayerGridFlet`; der Klassenkörper enthält nur
  Konstruktion, globale Shortcuts und Roomcards-Delegation.
- `_reflow_grid_layout`, `_refresh_grid_layout`, `set_cols` und
  `_remove_entry_from_layout` werden ausschließlich im Window-Mixin zur
  Laufzeit implementiert. Gleichnamige Einträge im `TYPE_CHECKING`-Block des
  Settings-Mixins sind nur statische Host-Verträge und verändern die MRO nicht.
- Player-Controls verwenden den Session-Einstiegspunkt.
- `_derive_player_status()` speist Overlay und Health-Badge. Lifecycle-/Seek-
  und Stall-Logs tragen, soweit ein Entry existiert, `entry_id`, `source_type`
  und `session_id`.

Eine Methode mit gleichem fachlichem Namen in Klassenkörper und Mixin ist ein
MRO-Fehler und muss verschoben oder als begründeter Wrapper dokumentiert
werden.
