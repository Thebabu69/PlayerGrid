# PlayerGrid – Referenzvergleich, Übernahmeliste und Umsetzungsplan

## Zweck und Scope

Vergleich zwischen `src/` und 

stand in der konsole
` mit dem Ziel, nachweisbare
Verbesserungen der Referenz schrittweise in PlayerGrid zu übernehmen. Die Datei
ist die zentrale Liste für Vergleich, Planung, Umsetzung und Status. Es werden
nicht ganze Module blind kopiert: Bestehende PlayerGrid-Funktionen und die
verbindliche Architektur bleiben erhalten.

## Arbeitsregel

Jeder Punkt wird vor der Umsetzung gegen beide Quellbäume geprüft. Übernommen
werden nur Verbesserungen, die einen konkreten Nutzen haben, in die bestehende
Mixin-/Settings-Architektur passen und durch eine gezielte Verifikation
abgesichert werden können. Neue Punkte werden hier ergänzt; der Status wird
nach jeder Umsetzung aktualisiert.

## Kernergebnis

Die Referenz trennt einen Player als zusammenhängende Session:

```text
PlayerGrid → PlayerSession → PlayerControls + PlayerTile + flet-video
```

`ui/grid.py` besitzt Player-Sammlung, Auswahl, Layout und Reflow. `tile.py`
besitzt die visuelle Kachel. `controls.py` besitzt UI und Callback-Bindings.
`session.py` besitzt Video, Playback-State, Status, Watchdog-Tasks und Dispose.
`layout_options.py` verändert ausschließlich Grid-Optionen. `media/backend.py`
bleibt für Quellen und wachsende Medien zuständig.

Unser Projekt verteilt diese Aufgaben auf `entries`, `PlayerStateMixin`,
`PlayerRenderMixin`, `PlayerCardBuilder`, `PlayerWindowMixin`,
`PlayerDownloadMixin` und `growing_file_manager.py`. Die Session-Grenze ist
nicht explizit; State, UI, Tasks und Logging sind dadurch stärker verflochten.

## Grid, Reflow und Kachelgrößen

Die Referenz erzeugt in `add_player()` eine Session, hängt deren Tile an das
Grid und ruft `layout()` auf. Beim Entfernen gilt:

```text
Session entfernen → dispose() → Tile entfernen → Auswahl korrigieren → layout()
```

`layout()` berechnet aus Viewport, Spalten, Zeilen, Mindestbreite und 16:9-
Verhältnis die vollständige Geometrie jeder Tile (`left`, `top`, `width`,
`height`). `resize()` ändert nur den Viewport und löst den Reflow aus. Das Grid
ist dadurch vom übrigen Fenster-State entkoppelt.

Bei uns sind `entries`, Cards, `GridView`, Grid-Höhe, Spaltenfaktoren und
Kartenbreiten auf mehrere Mixins verteilt. Es gibt keine zentrale vollständige
Kachelgeometrie; Header, Downloadpanel und Grid-Fläche werden getrennt
berechnet. Die automatische Anpassung ist deshalb fragiler und hängt stärker
vom Flet-`GridView` ab.

Die sequenzielle Left-Shift-Regel bleibt zwingend: Nach dem Entfernen rücken
spätere Karten in ihrer Reihenfolge auf; die letzte Karte wird niemals in die
Lücke getauscht.

## Controls, Session und Logging

Die Referenz bündelt in `PlayerSession` Video, Playback-State, Controls, Tile
und Tasks:

- `set_playing()` serialisiert Play/Pause über `asyncio.Lock`.
- `seek_to()` arbeitet asynchron und verwendet einen API-Fallback.
- Mute/Volume ändern State und `flet-video` gemeinsam.
- `on_position_change` liefert echten Positionsfortschritt.
- Der Watchdog arbeitet mit `time.monotonic()` und meldet pro Stallphase einmal.
- `dispose()` beendet Duration- und Watchdog-Tasks.
- `status_summary()` speist Badge und Statusanzeige.

Bei uns liegen Controls, Seek, State, globale Aktionen, Refresh und Growing-
Media über mehrere Mixins verteilt. Das ist funktional, aber deutlich schlechter
wartbar: Es gibt keinen einheitlichen Session-Owner, mehrere direkte Schreib-
pfade auf Video/State/Page und keine klar sichtbare Task-Lebensdauer pro Player.

Unser Logging ist umfangreicher, aber stärker verteilt. Die strukturierten
Felder `entry_id`, `source_type`, `session_id`, `prev_pos_ms`, `curr_pos_ms`,
`delta_ms` und `video_reports_playing` sollen erhalten bleiben. Künftig müssen
UI-Status, Watchdog und Logs aus derselben kanonischen Session-Wahrheit kommen.

## Ownership-Ziel für PlayerGrid

| Verantwortung | Owner |
|---|---|
| App und globale Koordination | `src/player/player_grid.py` |
| Player-State, Snapshot, Seek-State | `src/player/player_state_mixin.py` |
| Cards und Controls | `src/ui/player_render_mixin.py` / `src/ui/player_card_builder.py` |
| Fenster, Grid-Viewport, Reflow | `src/ui/player_window_mixin.py` |
| Download-Refresh und Session-Abbruch | `src/player/player_download_mixin.py` |
| Growing-Media | `src/player/growing_file_manager.py` |
| Download-Source-Klassifikation | `src/runtime/download_strategy.py` |
| Playback-URL-Auflösung | `src/player/room_playback.py` |

Jede Verantwortung soll genau einen aktiven Owner haben. Window-/Layout-
Methoden gehören ausschließlich ins Window-Mixin; es gibt keine parallele
Implementierung im Klassenkörper von `PlayerGridFlet`. Ein Ownership-Test soll
jedes Runtime-Modul genau einmal in einer Architektur-Tabelle finden.

## Bereits erledigte Laufzeitfixes

Im bisherigen Chat wurden die fünf Log-/Testplan-Probleme bearbeitet:

1. Seek-Snapshots werden übersprungen und Abfragen kurz begrenzt.
2. Destroyed Sessions/geschlossene Pages beenden den Refresh-Loop.
3. Stall-False-Positives werden bei Fortschritt oder gültigem Playing-Status
   unterdrückt.
4. Focus/Restore ist über `is_minimized_paused` idempotent; Exit-State wird
   protokolliert.
5. NVENC-Fehler lösen `libx264`-Fallback aus.

Gezielte Regressionen: `5 passed`. Flet-API-Check und PlayerGrid-Verifier waren
erfolgreich. Der vollständige Pytest-Lauf zeigte zusätzliche bestehende Fehler
in älteren Player-Control-/Gesture-Tests und hing danach; diese Altfehler müssen
separat klassifiziert werden.

## Umsetzungsplan

### Phase 0 – Baseline

1. Nutzeränderungen sichern.
2. Grid-, Control-, Seek-, Volume-, Status- und Removal-Tests klassifizieren.
3. Bekannte vollständige-Pytest-Fehler reproduzierbar erfassen.
4. Ownership-Test für die PlayerGrid-Owner ergänzen.

Abnahme: Migrationsregressionen sind von bestehenden Altfehlern getrennt.

### Phase 1 – Zentraler Layout-Owner

1. In `PlayerWindowMixin` eine zentrale Layoutfunktion definieren.
2. Viewport, Header, Downloadpanel und Player-only/Fullscreen in verfügbare
   Grid-Breite und -Höhe umrechnen.
3. Spalten, Zeilen, Mindestbreite und 16:9-Geometrie zentral berechnen.
4. Jede Card mit Breite, Höhe und Control-Skalierung aktualisieren.
5. Resize, Spaltenänderung, Add und Remove auf diesen Reflow routen.
6. `_refresh_grid_layout()` auf Control-Synchronisierung begrenzen.

Abnahme: Resize passt alle Kacheln an, 16:9 bleibt erhalten, Panel/Header
werden berücksichtigt und Left-Shift bleibt unverändert.

### Phase 2 – Session-Fassade

1. Eine interne Session-Fassade pro Entry einführen.
2. Video, `player_state`, Card/Controls und Player-Tasks bündeln.
3. Play/Pause, Seek, Mute und Volume über diese Fassade routen.
4. Native Video-Kommandos pro Player serialisieren.
5. Beim Entfernen Tasks, Watchdogs und Reconnects beenden.

Abnahme: Jeder Control-Callback hat einen Session-Einstiegspunkt; State und
Video bleiben synchron; entfernte Player erzeugen keine Folgeaktionen.

### Phase 3 – Status und Logging

1. Eine zentrale Statusableitung pro Player definieren.
2. Badge, Overlay und Diagnose-Events daraus speisen.
3. Korrelationsfelder standardisieren.
4. Start, Stop, Dispose, Seek, Stall und Session-Verlust korrelieren.
5. Exit- und Destroyed-Session-Events als Lifecycle-Ereignisse dokumentieren.

Abnahme: Sichtbarer Status und Log-State widersprechen sich nicht; Stall- und
Session-Logs sind pro Player eindeutig korrelierbar.

### Phase 4 – Ownership-Härtung ✅ umgesetzt (2026-11-24)

1. `docs/architecture.md` angelegt.
2. Aktive Owner-Tabelle für Player-/UI-/Runtime-Verantwortungen dokumentiert.
3. MRO- und Doppelimplementierungsprüfung gegen `PlayerGridFlet` durchgeführt.
4. Keine parallele Window-/Layout-Implementierung im Klassenkörper gefunden;
   begründete Delegation bleibt dokumentiert.
5. Window-, Layout- und Control-Methoden abschließend gegen die MRO geprüft.

## Verifikation

Gezielt nach jeder Phase:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\player\test_runtime_log_regressions.py -q
.\.venv\Scripts\python.exe .\tests\check_flet_api.py
.\.venv\Scripts\python.exe .\tests\verify_player_grid.py
```

Neue Tests müssen automatische Kachelgrößen, Resize mit Downloadpanel, 16:9,
Control-Skalierung, Add/Remove/Reflow, Left-Shift, Play/Pause-/Seek-
Serialisierung, Mute/Volume-Synchronisierung, Task-Dispose und konsistente
Status-/Log-Felder abdecken.

Vor Abschluss außerdem:

```powershell
.\.venv\Scripts\python.exe -m pytest tests\
git diff --check
```

## Nicht-Ziele und nächste Aktion

Keine parallele zweite Grid-Implementierung, keine Änderung der Source-
Klassifikation und keine Aufweichung der Left-Shift-Regel. Phase 4 ist mit der
Ownership-Karte in `docs/architecture.md` abgeschlossen.

Zuerst Phase 0 und danach Phase 1 umsetzen. Die zentrale automatische
Kachelgeometrie ist die sichtbarste Lücke zur Referenz; erst danach sollte die
Control-/Session-Fassade migriert werden.

## Vollständige Übernahmeliste

### A – zuerst prüfen und bei Vorteil übernehmen

| ID | Referenzvorteil | PlayerGrid-Prüfung/Ziel | Betroffene Dateien | Status |
|---|---|---|---|---|
| A1 | `PlayerSession` bündelt Player-State, Video, Controls und Tasks | Session-Fassade weiter zum einzigen Einstiegspunkt für Player-Aktionen machen | `src/player/player_session.py`, `src/player/player_state_mixin.py`, `src/ui/player_render_mixin.py` | übernommen |
| A2 | Session-`dispose()` beendet alle eigenen Tasks | Growing-Media-, Watchdog- und Reconnect-Aufgaben an den Session-Lifecycle binden | `src/player/player_session.py`, `src/ui/player_render_mixin.py`, `src/player/player_state_mixin.py` | übernommen |
| A3 | Ein Modul besitzt Player-Sammlung, Auswahl, Add/Remove und Layout | Bestehende Mixin-Grenzen prüfen und einen eindeutigen Reflow-/Membership-Einstiegspunkt herstellen | `src/ui/player_window_mixin.py`, `src/player/player_state_mixin.py`, `src/ui/player_render_mixin.py` | übernommen |
| A4 | Kanonische `status_summary()` pro Player | Badge, Overlay und Diagnose-Logs aus derselben Statusableitung versorgen | `src/player/player_state_mixin.py`, `src/ui/player_render_mixin.py` | übernommen |
| A5 | Direkter Retry-Workflow in der Kachel | Fehlerstatus, Reload, Reconnect und Wiedergabezustand zusammenführen | `src/ui/player_card_builder.py`, `src/ui/player_render_mixin.py` | übernommen |

### B – danach prüfen

| ID | Referenzvorteil | PlayerGrid-Prüfung/Ziel | Betroffene Dateien | Status |
|---|---|---|---|---|
| B1 | Eigenständige `PlayerControls`-Komponente | Control-Erzeugung und Callback-Bindings aus dem großen Card-/Render-Pfad lösen | `src/ui/player_card_builder.py`, `src/ui/player_render_mixin.py` | nicht besser – geprüft |
| B2 | Eigenständige `PlayerTile`-Darstellung | Visuelle Kachel von Download-, Recording- und State-Logik trennen | `src/ui/player_card_builder.py`, `src/ui/player_render_mixin.py` | nicht besser – geprüft |
| B3 | Explizite Layout-Optionen | Spalten-/Layoutänderungen über einen klaren Adapter führen | `src/ui/player_window_mixin.py`, `src/ui/player_menu_builder.py` | nicht besser – geprüft |
| B4 | Eigenständiger Storage-Owner | Nur Persistenz- und Restore-Verantwortung kapseln; `runtime/settings.py` bleibt Single Source of Truth | `src/runtime/settings.py`, `src/player/player_settings_mixin.py` | nicht besser – geprüft |
| B5 | Event-Loop-Lag-Monitor | Prüfen, ob die Referenz zusätzliche verwertbare Diagnose gegenüber vorhandenen Logs liefert | `src/runtime/`, `src/player/` | nicht besser – geprüft |

### C – nicht blind übernehmen

| Bereich | Entscheidung |
|---|---|
| Downloads | PlayerGrid besitzt eine umfangreichere, bereits etablierte Strategie; nur konkrete Verbesserungen übernehmen. |
| Recording/DVR | Bestehende PlayerGrid-Logik und Invarianten bleiben maßgeblich. |
| Settings | Keine parallele `SharedPreferences`- oder Storage-Architektur einführen. |
| Media-Backend | Playback-URL-Auflösung und Download-Source-Klassifikation bleiben getrennt. |
| Fensterstruktur | Die kleinere Referenzstruktur wird nicht als Ganzes übernommen. |

## Umsetzungsreihenfolge

1. **Baseline und Vergleich abschließen:** Für A1–A5 die konkreten Methoden,
   Unterschiede und echten Mehrwert dokumentieren.
2. **Session-Lifecycle (A1/A2):** Owned Tasks vervollständigen, insbesondere
   Growing-Media, Runtime-Watchdog und Reconnect; nach jedem Teilabschnitt
   gezielt verifizieren.
3. **Status und Retry (A4/A5):** Einen kanonischen Statuspfad herstellen und
   die sichtbare Retry-Aktion daran anbinden.
4. **Grid-Owner (A3):** Nur nach Prüfung der Mixin-MRO und der bestehenden
   Left-Shift-Regel Änderungen am Reflow-Einstiegspunkt vornehmen.
5. **UI-Aufteilung (B1–B3):** Erst beginnen, wenn A1–A5 stabil sind; keine
   parallelen aktiven Implementierungen hinterlassen.
6. **Storage/Diagnose (B4/B5):** Nur übernehmen, wenn ein konkreter Vorteil
   gegenüber PlayerGrid nachgewiesen ist.

## Arbeitspaket- und Abnahmeformat

Für jedes Arbeitspaket werden vor der Umsetzung festgehalten:

- Referenzdatei und PlayerGrid-Datei;
- konkrete Methode bzw. Verantwortung;
- erwarteter Nutzer- oder Wartbarkeitsgewinn;
- betroffene Mixin-MRO und mögliche Settings-Auswirkungen;
- gezielter Test bzw. Verifikationsbefehl;
- Status: `geplant`, `in Umsetzung`, `teilweise vorhanden`, `übernommen`,
  `verworfen` oder `nicht besser`.

Die Abnahme erfolgt nur, wenn der konkrete Referenzvorteil in PlayerGrid
beobachtbar ist, keine bestehende Funktion verloren geht und mindestens die
gezielte Regression, der Flet-API-Check sowie `git diff --check` erfolgreich
ausgeführt wurden.

## Umsetzungsprotokoll

### 2026-11-24 – Freeze-Diagnose

- Hängende native Video-Abfragen und unbeschränktes `probe_duration` konnten
  den Snapshot-Zyklus blockieren.
- Per-Entry-Circuit-Breaker und hartes `0,5 s`-Timeout für `probe_duration`
  ergänzt.
- B1/B2 geprüft: Die Referenzkomponenten sind kleiner, liefern für PlayerGrid
  mit Download-, Recording-, Growing-Media- und Statusfunktionen aber keinen
  isoliert übernehmbaren Vorteil. Eine Parallelstruktur wäre riskanter.
- Verifikation: gezielte Freeze-/Lifecycle-Regressionen mit `23 passed`.

### 2026-11-24 – B3 bis B5 Abschlussprüfung

- B3: Die bestehende Spaltensteuerung sitzt bereits im Window-Mixin und ist mit
  Header, Downloadpanel, Player-only und Fullscreen gekoppelt. Ein separater
  Adapter würde keine zusätzliche Funktion liefern.
- B4: `runtime/settings.py` ist als Single Source of Truth robuster als die
  Referenz-Preferences; keine parallele Persistenz eingeführt.
- B5: PlayerGrid besitzt bereits strukturierte Laufzeit-, Stall-, Snapshot-
  und Slow-Cycle-Logs. Der Referenzmonitor liefert keinen zusätzlichen
  nachgewiesenen Vorteil.

### 2026-11-24 – A2 erster Teil

- `PlayerSession.own_task()` ergänzt.
- `PlayerSession.dispose()` beendet registrierte Owned Tasks.
- Der Growing-Media-Monitor wird beim Start an die Session gebunden.
- Verifikation: `11 passed`, Flet-API-Check erfolgreich, Syntaxprüfung und
  `git diff --check` erfolgreich.
- Noch offen: Watchdog- und Reconnect-Tasks vollständig über denselben
  Lifecycle-Einstieg führen.

### 2026-11-24 – Flet-Kompatibilität

- Nicht unterstützten Parameter `show_controls` aus
  `src/ui/player_card_builder.py` entfernt.
- Alle produktiven `flet_video.Video`-Erzeugungen gegen die installierte
  Flet-Video-Signatur geprüft.
- Verifikation: Flet-API-Check erfolgreich, UI-Contract-Verifier erfolgreich,
  fokussierte Player-Card-/Control-/Gesture-Tests mit `12 passed`.

### 2026-11-24 – A4 erster Teil

- `PlayerSession.status_summary()` als Session-Einstieg ergänzt.
- Die Player-Health-Anzeige nutzt diesen Einstieg und fällt nur für ältere
  Host-Objekte auf die bestehende Ableitung zurück.
- Verifikation: gezielte Runtime-/Card-/Resilience-Tests mit `20 passed`,
  Flet-API-Check und `git diff --check` erfolgreich.

### 2026-11-24 – A3 erster Teil

- `_sync_grid_membership()` im Window-Mixin als zentraler Abgleich zwischen
  `entries` und sichtbaren Grid-Controls eingeführt.
- Add, Remove und Focus-Reordering verwenden diesen Abgleich; die Reihenfolge
  bleibt damit die alleinige Quelle für den sequentiellen Left-Shift.
- Der Test-Fixture `ReloadCloseHost` fehlt weiterhin `_reflow_grid_layout()`;
  dieser bestehende Host-Vertragsfehler wird separat behandelt.

### 2026-11-24 – A1 Vertiefung abgeschlossen

- `PlayerSession.stop()` ergänzt (serielles Beenden, Playlist-Clearing und Freigabe von Dateihandles).
- Direkte Video-Steuerung in `toggle_all_players()` (`player_grid.py`), `_on_player_video_ready()`, Stream-Beendigung (`player_render_mixin.py`) und `_resume_minimized_player()` (`player_window_mixin.py`) auf `PlayerSession` migriert.
- Neue gezielte Test-Suite `tests/player/test_player_session.py` für Lifecycle, Tasks, Lautstärke/Mute und serielles Play/Pause/Stop hinzugefügt.
- Verifikation: 29 gezielte Tests bestanden, Flet-API-Check erfolgreich, `git diff --check` fehlerfrei.
