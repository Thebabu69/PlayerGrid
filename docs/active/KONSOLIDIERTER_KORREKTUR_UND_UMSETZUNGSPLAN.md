# Konsolidierter Korrektur- und Umsetzungsplan

**Stand:** 2026-11-25

## 1. Zweck

Diese Datei konsolidiert die aktive Dokumentation, die Architekturunterlagen,
die aktuelle Quellstruktur und die neuesten Laufzeitlogs. Sie ist der
Arbeitsplan für die nächsten Umsetzungsphasen. Historische Archive ersetzen
keinen aktuellen Code- oder Lognachweis.

## 2. Aktueller Ist-Zustand

### 2.1 Architektur

- `PlayerGridFlet` ist der Zusammensetzungs- und Koordinationspunkt.
- `PlayerStateMixin` verwaltet Player-State, Snapshot, Status und Diagnose.
- `PlayerSession` kapselt native Play/Pause-, Seek-, Volume- und
  Dispose-Kommandos.
- `PlayerWindowMixin` besitzt Window-, Grid-, Viewport-, Reflow- und
  Close-Lifecycle.
- `PlayerDownloadMixin` verwaltet Download-Status, Refresh und Worker.
- `PlayerSourcesMixin` verwaltet Quellen und Growing-Media-Einstieg.
- `PlayerRenderMixin` verwaltet Karten, Controls, Overlays und UI-Synchronisation.
- `runtime/settings.py` bleibt die einzige Settings-Persistenzquelle.
- Die Mixin-MRO bleibt eine zentrale Fehlerquelle. Gleichnamige Layout- und
  Window-Methoden dürfen nicht in `PlayerGridFlet` liegen.

Die Ownership-Karte in `docs/architecture.md` ist grundsätzlich konsistent:
Layoutmethoden sind ausschließlich im Window-Mixin aktiv, und Session-Aktionen
werden über `PlayerSession` geführt. Die weitere Entflechtung ist jedoch
nicht abgeschlossen.

### 2.2 Modularisierung

Die größte aktuelle Refactor-Risikofläche sind große Mixins:

| Datei | Zeilen | Rolle |
|---|---:|---|
| `src/player/player_download_mixin.py` | 3.717 | Download-/Refresh-/Worker-Orchestrierung |
| `src/player/player_state_mixin.py` | 2.828 | State, Snapshot, Stall und Reconnect |
| `src/ui/player_render_mixin.py` | 2.938 | Karten, Controls und UI-Synchronisation |
| `src/ui/player_window_mixin.py` | 1.374 | Fenster, Layout und Reflow |
| `src/player/player_sources_mixin.py` | 1.195 | Quellen und Growing-Media |

Der Entwurf `docs/architecture/SRC_MODULARIZATION_PLAN.md` ist noch unverbindlich.
Zielmodule wie `download_file_ops.py`, `download_metrics_formatter.py`,
`player_audio_controller.py`, `player_duration_tracker.py` und
`runtime/event_dispatcher.py` sind nicht als aktive Umsetzungsmodule zu
betrachten. Die Größenangaben des Plans sind veraltet.

### 2.3 Reaktive Migration

Der 5-Sekunden-IPC-/Download-UI-Loop und der Player-Runtime-Fallback sind nun
getrennte Tasks. `_download_refresh_cycles()` enthält keine Snapshot- oder
Growing-Player-Abfragen mehr. `_player_runtime_fallback_loop()` führt
Snapshot-/Streamstatus-Abfragen mit je 250 ms Zeitgrenze aus; Growing-Segmente
und Prozessende dispatchen gezielt betroffene Einträge. Der globale
Growing-Fallback ist auf 30 Sekunden gedrosselt (eine Sekunde nahe Part-EOF).
Fehler bei einem Streamstatus-Eintrag werden protokolliert und blockieren nicht
die übrigen Einträge. Der Runtime-Fallback beendet sich bei zerstörter Session.

### 2.4 Eingeordnete Konsolidierungsquellen

- [`verbindungsabriss.md`](../archive/20261125_konsolidierung/verbindungsabriss.md)
  enthält den konkreten Arbeitsauftrag für
  Netzwerkreconnect, Frozen-Frame-Endzustand, Window-Debounce, Test-Isolation
  und Flet-API-Signaturprüfung.
- [`PlayerGrid_Log_Analyse_und_Testplan.md`](../archive/20261125_konsolidierung/PlayerGrid_Log_Analyse_und_Testplan.md)
  dokumentiert ältere reproduzierte
  Probleme wie Seek-Freeze, Stall-Spam, Zombie-Refresh und NVENC-Fallback.
- [`PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md`](../archive/20261125_konsolidierung/PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md)
  bleibt als historische Vergleichs- und Entscheidungsquelle erhalten. Die
  noch offenen Verbesserungsarbeiten daraus sind in Abschnitt 7.1 dieses
  Plans übernommen; widersprüchliche Statusangaben der Quelle sind nicht
  maßgeblich.
- `TODO.md`, `UMSETZUNGSPLAN.md`, `FUNKTIONALE_ANFORDERUNGEN.md` und
  `RECENT_CHANGES.md` beschreiben Status und manuelle Abnahmelücken.
- Die Referenzdatei beschreibt Phase 4 als abgeschlossen. Das ist nur als
  Ownership-/MRO-Härtung belastbar, nicht als Abschluss aller Layout-,
  Session-, Storage- und Diagnoseteile.

### 2.5 Konsolidierte Rollen der aktiven Dokumente

| Datei | Rolle |
|---|---|
| `FUNKTIONALE_ANFORDERUNGEN.md` | Maßgebliche Soll-Spezifikation und Nutzerentscheidungen |
| `UMSETZUNGSPLAN.md` | Autoritativer Schrittplan und historische Nachweisstruktur |
| `TODO.md` | Kurzstatus und Priorisierung; kein zusätzlicher Technikkatalog |
| `RECENT_CHANGES.md` | Chronik tatsächlich umgesetzter Änderungen |
| `RUNBOOK_REVIEW_AND_TESTING.md` | Verifikations- und Abnahmeablauf |
| `DEAD_ENDS.md` | Verworfene Ansätze und bekannte Sackgassen |
| `KONSOLIDIERTER_KORREKTUR_UND_UMSETZUNGSPLAN.md` | Aktive Konsolidierung von Debugging-Befund, Korrekturplan und Umsetzungsreihenfolge |

Der detaillierte Referenzvergleich liegt im Archiv:
[`docs/archive/20261125_konsolidierung/PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md`](../archive/20261125_konsolidierung/PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md).
Nur die noch offenen, weiter relevanten Verbesserungen daraus bleiben als
Arbeitspunkte in Abschnitt 7.1 dieses Plans aktiv.

Bei widersprüchlichen Aussagen gilt diese Rangfolge:

1. Reproduzierbarer aktueller Code und konkrete Log-/Dateiendstände.
2. `FUNKTIONALE_ANFORDERUNGEN.md` für Soll-Entscheidungen.
3. `UMSETZUNGSPLAN.md` für Nachweise und Umsetzungsstatus.
4. `KONSOLIDIERTER_KORREKTUR_UND_UMSETZUNGSPLAN.md` für laufende Fehlerkorrektur.
5. `TODO.md` für Priorisierung und Cockpitübersicht.
6. `RECENT_CHANGES.md` und `DEAD_ENDS.md` nur als Historie beziehungsweise
   Vermeidungswissen.

## 3. Belege aus den neuesten Logs

Die Auswertung gilt als Ist-Beobachtung, nicht als Beleg einer Ursache.

| Befund | Messbarer Nachweis |
|---|---|
| Wiederholte Snapshot-Fehler | `player_flow.log`: 577-mal derselbe Mock-/Timeout-Fehler |
| Stall-Fehlalarme | `player.log`: 1.487 `stall_started`-Ereignisse |
| Wiedergabefehler | `player.log`: 54 `video_play_failed`, davon 35 `TimeoutError` |
| Reconnect-/Statusfehler | `system_resilience.log`: 2.197 Refresh-/Statusfehler |
| Reconnect-/Snapshot-Timeouts | Aktuelle Logs enthalten 23 Reconnect-Auflösungsfehler und 4 Player-Snapshot-Timeouts |
| Minimierung ohne Restore | 225 Minimierungen gegenüber 147 Restores in `window_event.log` |
| Prozessende | `download.log`: 17 Terminierungen und 44 ignorierte Mock-Returncodes |
| FFmpeg-Fallback | 23 NVENC-Fallback-Events in `system_resilience.log` |

Die zwei neuen Loggergruppen zeigen zusätzlich:

- Das `Could not resolve host`-/Transport-Retry-Verhalten ist nicht vollständig
  durch die vorhandene Markerliste abgedeckt.
- Die Stall-Meldungen enthalten reale Einträge mit unveränderter Position,
  `delta_ms: 0` und teilweise `video_reports_playing: true`.
- Refresh-Snapshot- und Growing-Timeouts kommen weiterhin in der realen
  Laufzeit vor.
- Prozessabbrüche, 403-Responses und nicht verfügbare Formate sind in den
  `dl_cb_20261124_*.log`-Dateien nachweisbar.

Die neuen Screenshots in `docs/active/` zeigen einen sichtbaren
„Streamstatus wird geprüft“-Zustand und anschließend fortlaufende Live-Zeit.
Sie belegen die Sichtbarkeit des Vor- und Nachzustands, nicht die vollständige
Ursachenbehandlung bei Internetabbruch.

## 4. Kritische Widersprüche

1. `REACTIVE_PUSH_MIGRATION_PLAN.md` beschrieb Snapshot- und Growing-Refresh
   zuvor fälschlich als vollständig entfernt. Die Doku ist nun auf den
   getrennten Runtime-Fallback und die ereignisnahen Growing-Callbacks
   aktualisiert.
2. `PLAYERGRID_REFERENZVERGLEICH...` beschreibt die fünf Logfixes teilweise als
   bearbeitet, während aktuelle Logs weiterlaufende 577 Timeout-/Snapshot-
   Fehler und 1.487 Stall-Ereignisse enthalten.
3. `TODO.md` markiert den Reconnect-/Freeze-Blocker als weitgehend behoben,
   verlangt aber weiterhin echte Flet-/Live-Abnahme. Diese Abnahme ist für den
   Abschluss noch erforderlich.
4. Der Modularisierungsplan nennt veraltete Dateigrößen und Zielmodule, die
   noch nicht existieren.
5. Die Architektur-Ownership-Tabelle ist konsistent, aber die tatsächliche
   Verringerung der großen Mixins ist noch nicht umgesetzt.
6. Die Dokumentation trennt noch nicht konsequent zwischen automatisiert
   verifiziertem Verhalten und echter Desktop-/Live-/Clean-Windows-Abnahme.
7. `FA-DL-25` war laut historischem Archiv als erfüllt markiert, obwohl der
   aktuelle Panel-Aufbau die dokumentierten Layoutkriterien verfehlt. Der
   Status wurde auf offen gesetzt; Soll-Ist-Befund und Flet-Abnahmekriterien
   stehen in [Schritt 4 des Umsetzungsplans](UMSETZUNGSPLAN.md#schritt-4).
8. `FA-DL-26` war trotz Archivstatus und ungeprüfter Tests als erfüllt
   markiert; der Filter-/Zeitstempelpfad ist nur in `hls_download.py`
   nachgewiesen. `FA-RC-30` beschreibt eine historische Roomcards-Anordnung,
   die durch die aktuelle UI ersetzt wurde; sie ist jetzt als Referenz statt
   als aktives Soll eingeordnet.

## 5. Korrekturen der Dokumentation

### 5.1 Sofort korrigieren

- `docs/architecture/README.md` und
  `docs/architecture/REACTIVE_PUSH_MIGRATION_PLAN.md`: Status auf getrennten
  Player-Runtime-Fallback und ereignisnahen Growing-Refresh aktualisieren
  (umgesetzt).
- `docs/active/TODO.md`: Anzahl und Status von 225 Minimierungen und 147
  Restores nicht als vollständigen Restore-Nachweis interpretieren.
- `docs/active/RECENT_CHANGES.md`: Abgeschlossene Automationsnachweise
  weiterhin von externen Flet-/Live-/Clean-Windows-Abnahmen trennen.
- `docs/architecture/SRC_MODULARIZATION_PLAN.md`: Dateigrößen aktualisieren
  und Zielmodule erst aufnehmen, wenn ein konkreter Aufrufpfad existiert.
- `docs/active/PLAYERGRID_REFERENZVERGLEICH...`: „Logfixes bearbeitet“
  weiterhin als Teilfix kennzeichnen, nicht als abgeschlossenen
  Produktionsnachweis.

### 5.2 Neue Regel

Für jeden Statuspunkt gilt:

1. **Implementiert** bezeichnet nur existierenden Produktivcode.
2. **Automatisiert verifiziert** bezeichnet einen erfolgreichen Testnachweis.
3. **Abgenommen** bezeichnet eine sichtbare reale Desktop-/Browser-/Systemprüfung.
4. Diese drei Zustände dürfen nicht zu „erfüllt und abgeschlossen“
   zusammengefasst werden.

## 6. Produktivcode-Prioritäten

### Phase A: Recorder-Reconnect

**Betroffen:** `src/runtime/dl_cb.py`

**Fix:**

- DNS-, Socket- und Transportfehler als transient klassifizieren.
- Zuverlässige Marker: `Could not resolve host`, `TransportError`,
  `Connection reset`, `Failed to establish a new connection`, `timed out`.
- Backoff bei drei Versuchen über 5/10/20 Sekunden weiterhin respektieren.
- Echte permanente Zustände wie private Show oder Offline nicht transient
  behandeln.

**Red-Tests:**

- DNS-Fehler wird transient und löst weitere Versuche aus.
- Private Show wird permanent und setzt keine unnötigen Retries fort.
- Room offline wird permanent.

### Phase B: Frozen-Frame und Dateiende

**Betroffen:** `src/player/player_state_mixin.py`,
`src/player/growing_file_manager.py`, `src/ui/player_render_mixin.py`

**Fix:**

- Wiedergabe pausieren, wenn die Growing-Datei nicht wächst und die Position
  innerhalb von 500 ms der echten Medien-/Dateidauer erreicht.
- Beim laufenden Reconnect das Overlay „Verbindung unterbrochen – verbinde
  neu…“ einmalig setzen.
- Nach Finalisierung „Stream beendet“ einmalig setzen.
- Wiedergabe erst nach neuen Segmenten/Daten fortsetzen.
- Übergangsereignisse einmalig loggen und nicht sekündlich wiederholen.

**Red-Tests:**

- Recorder beendet, Datei wächst nicht, Position erreicht Dauer:
  `video.pause()` genau einmal.
- Laufender Reconnect setzt den Unterbrechungszustand einmalig.
- Finalisierung setzt „Stream beendet“ und keine weitere Pause.

### Phase C: Snapshot- und Stall-Stabilität

**Betroffen:** `src/player/player_state_mixin.py`,
`src/player/player_download_mixin.py`

**Fix:**

- Jeden Player isoliert mit höchstens 0,2 Sekunden abfragen.
- Aktive Seeks überspringen und `snapshot_skipped_during_seek` loggen.
- Builtin-`TimeoutError` und `asyncio.TimeoutError` gemeinsam behandeln.
- Position erst nach der Delta-Auswertung aktualisieren.
- Ein Stall nur bei realer unveränderter oder rückläufiger Position melden.
- Stall- und Refresh-Spam pro Übergang begrenzen.

**Red-Tests:**

- Zwei-Sekunden-Player-Abfrage überschreitet keinen 250-ms-Zyklus.
- `asyncio.TimeoutError` und Builtin-`TimeoutError` werden beide abgefangen.
- Steigende Position erzeugt kein `stall_started` mit `delta_ms: 0`.
- Position gleich null plus `video_reports_playing: true` bleibt ohne
  Fehlalarm, wenn kein Underflow vorliegt.

### Phase D: Window- und Restore-Debounce

**Betroffen:** `src/ui/player_window_mixin.py`

**Fix:**

- `is_minimized_paused` als eindeutiges Minimierungs-/Restore-Zustandsflag
  erhalten.
- Scroll-/Viewport-Pausen strikt von Minimierungspausen trennen.
- Ein Burst aus `minimized`, `focus` und `restore` darf
  `resume_minimized_players` genau einmal auslösen.
- Restore darf manuell pausierte Player nicht fortsetzen.

**Red-Tests:**

- Minimieren gefolgt von gleichzeitigem Focus/Restore: genau ein Resume.
- Wiederholtes Restore: kein zweites Resume.
- Manuell pausierter Player bleibt nach Restore pausiert.

### Phase E: Logging und Testisolation

**Betroffen:** `tests/conftest.py`, `src/runtime/core.py`,
`tests/check_flet_api.py`

**Fix:**

- Tests schreiben durch `PLAYERGRID_LOG_DIR` ausschließlich nach `tmp_path`.
- Stall-, Frozen-Frame- und Reconnect-Events enthalten `entry_id`,
  `source_type`, `run_id`, `prev_pos_ms`, `curr_pos_ms`, `delta_ms` und
  `video_reports_playing`.
- Übergänge werden einmalig oder begrenzt protokolliert.
- `ftv.Video(...)` wird gegen `inspect.signature(ftv.Video.__init__)`
  bzw. gültige Control-Properties geprüft.

**Red-Tests:**

- Kein Produktivlog wird von pytest geschrieben.
- Ungültige Keyword-Argumente werden im Flet-API-Check gefunden.
- Übergangswiederholungen erzeugen keine sekundlichen Duplicate-Events.

**Umsetzungsstand:** `PLAYERGRID_LOG_DIR` wird für Runtime-Logs unterstützt;
pytest setzt je Test ein eigenes `tmp_path`. Der API-Checker prüft jetzt auch
`flet_video.Video`-Keywords. Die fokussierten Core-/Runtime-Tests bestehen
(27 passed); der Flet-API-Check und Player-Regressionen konnten wegen fehlendem
`flet` nicht ausgeführt werden.

### Phase F: Reaktive Refresh-Vereinfachung

**Betroffen:** `src/player/player_download_mixin.py`,
`src/player/player_sources_mixin.py`, `src/player/player_state_mixin.py`,
`src/player/growing_file_manager.py`

**Fix:**

- Snapshot-/Growing-Scans erst nach konkreten Ereignissen oder als begrenzten
  Fallback ausführen.
- Download-Prozessende ereignisnah auf ausgewählte Jobs dispatchen.
- Growing-Segment-/Prozess-Ende-Callbacks als Primärpfad verwenden.
- Der 5-Sekunden-Loop wird nur noch für IPC, Warteschlange, UI-Fallback und
  externe Lebenszeichen verwendet.
- Kein globaler Player-Snapshot darf einen anderen Player oder den UI-Thread
  dauerhaft blockieren.

**Abnahme:**

- Langsamer oder blockierter Snapshot erhöht den Refresh-Zyklus nicht über
  250 ms.
- Ein Spielerfehler verhindert keine Aktualisierung anderer Player.
- Prozessende aktualisiert den betroffenen Job unmittelbar.
- Der Fallback looppt nicht weiter, wenn die Flet-Session zerstört ist.

**Umsetzungsstand:** Der IPC-/Download-UI-Loop ist vom begrenzten
Player-Runtime-Fallback getrennt; Prozessende- und Segment-Callbacks bleiben
ereignisnah. Growing-Fallbacks sind gedrosselt, und Streamstatusfehler werden
pro Eintrag isoliert. Die fokussierten Player-Regressionen sind geschrieben
und syntaktisch geprüft, konnten in dieser Umgebung wegen fehlendem `flet`
aber nicht ausgeführt werden. Eine echte Flet-/Live-Abnahme bleibt offen.

## 7. Modularisierung nach den Stabilitätsfixes

Erst nach Abschluss der Phasen A bis F und einer stabilen Baseline beginnen:

1. Download-Dateiaktionen und Metrikformatierung aus dem Download-Mixin lösen.
2. Audio-, Duration- und Growing-Tracking aus dem Render-Mixin lösen.
3. Session-, Watchdog- und Reconnect-Aufgaben klar an `PlayerSession` binden.
4. Layout-/Reflow-Aufgaben ausschließlich im Window-Mixin belassen.
5. Statusableitung weiterhin aus einer kanonischen Quelle speisen.
6. Keine neuen Zielmodule auf Basis einer veralteten Dateigröße entwerfen.

Jeder Extraktionsschritt benötigt einen eigenen Thin-Wrapper, gezielte Tests und
einen unveränderten Mixin-/MRO-Vertrag.

### 7.1 Offene Verbesserungen aus dem Referenzvergleich

Der archivierte Vergleich bleibt die Detailquelle für Referenzbeobachtungen
und bereits verworfene Übernahmen. Folgende Punkte sind weiterhin aktive
Arbeit und werden nicht durch die Archivierung als erledigt betrachtet:

1. **Zentrale Grid-Geometrie:** `PlayerWindowMixin` soll die verfügbare Fläche
   unter Berücksichtigung von Header, Downloadpanel, Player-only und
   Fullscreen zentral berechnen. Spalten, Zeilen, Mindestbreite und 16:9-
   Verhältnis müssen über Resize, Spaltenänderung, Add und Remove konsistent
   angewendet werden; Control-Skalierung und sequentielles Left-Shift bleiben
   erhalten. Abnahme: sichtbare Kachelgrößen und Reihenfolge bei Resize sowie
   Add/Remove prüfen.
2. **Player-Session-Lifecycle:** `PlayerSession` bleibt der Einstieg für
   Player-Aktionen und besitzt die Lebensdauer der zugehörigen Tasks. Noch
   nicht vollständig zugeordnete Watchdog- und Reconnect-Aufgaben sind an
   diesen Lifecycle zu binden; beim Entfernen müssen Tasks enden und verspätete
   Callbacks wirkungslos bleiben. Growing-Media-Task-Ownership ist gegen den
   aktuellen Code zu verifizieren, nicht aus älteren Statushaken abzuleiten.
3. **Kanonischer Player-Status:** Sichtbares Badge/Overlay, Retry-Aktion und
   Diagnose sollen dieselbe Statusableitung verwenden. Abnahme: Statuswechsel
   bleiben in UI und strukturierten Logs konsistent und pro Player
   korrelierbar.
4. **Baseline und MRO-Vertrag:** Vor größeren Layout-/Session-Änderungen
   bestehende Grid-, Control-, Seek-, Volume-, Status- und Remove-Prüfungen
   klassifizieren und Ownership/MRO gegen doppelte aktive Implementierungen
   absichern. Verifikation erfolgt gezielt pro Änderung; reale UI-Abnahmen
   bleiben zusätzlich erforderlich.

Die archivierte Quelle erwog außerdem eigene Controls-/Tile-Komponenten,
Layoutadapter, einen separaten Storage-Owner und einen Event-Loop-Lag-Monitor.
Diese Elemente werden nicht parallel eingeführt: Sie gelten nur dann erneut
als Kandidaten, wenn ein konkreter, nicht bereits durch PlayerGrid
abgedeckter Vorteil nachgewiesen wird.

## 8. Verifikationsreihenfolge

### Rot vor Grün

Für jede Phase zuerst gezielte Red-Tests schreiben und reproduzierbar ausführen.

### Gezielt

```bash
python3 -m pytest tests/player/test_player_diagnostic_logging.py tests/player/test_window_minimize_throttle.py tests/player/test_stream_reconnect_nonblocking.py -q
python3 -m pytest tests/player/test_growing_monitor.py tests/player/test_stream_lifecycle.py tests/test_duration_and_progress.py -q
python3 -m pytest tests/runtime tests/player/test_player_download_mixin.py -q
```

### Produktivverträge

```bash
python3 tests/check_flet_api.py
python3 tests/verify_player_grid.py
python3 tests/verify_web_ui.py
```

### Kanonisch

```bash
python3 -m pytest tests/
git diff --check
```

Hinweis: Der aktuelle Codespace enthält kein Projekt-Virtualenv.
Auf einem Windows-Arbeitsrechner kann ein vorhandenes Projekt-Python gezielt
verwendet werden; es ist hier keine Voraussetzung für Dokumentationsbefehle
oder für die Verwaltung dieser Datei.

Die kanonische Suite darf erst nach gezielten Red/Green-Prüfungen als
Abschlussnachweis verwendet werden.

## 9. Manuelle Abnahmen

Diese Punkte bleiben außerhalb aller Unit-/Mock-Nachweise offen:

- Flet-Fenster nach Internetabbruch mit laufender und beendeter Aufnahme.
- Resume-/Pause-Verhalten nach Minimize, Focus und Restore.
- Sichtbares Frozen-Frame-Ende und Overlaywechsel.
- Reconnect mit neuen Segmentdaten und Wiederaufnahme der Wiedergabe.
- Keep/Delete-Close im realen Flet-Fenster.
- Roomcards-Vorschau mit Hover-Start, Abbruch und Cleanup.
- Roomcard-Größe und Aktionsbutton bei echten Viewportgrößen.
- Clean-Windows-/DIST2-/DIST2B-Packaging ohne Python.
- Kachel-Resize, Reflow und Left-Shift mit 1 bis 8 Spalten.

## 10. Empfohlene Umsetzungsreihenfolge

1. C: Timeout-/Exception-/Stall-Snapshot-Schutz.
2. A: Recorder-DNS-/Socket-/Transportklassifikation.
3. B: Frozen-Frame-/Growing-File-/Endzustand.
4. D: Window-Restore-Debounce.
5. E: Testisolierung, Logging und Flet-API-Signaturprüfung.
6. F: Reaktive Refresh-Vereinfachung.
7. Dokumentationsabgleich und Statuspflege.
8. Fehlerrisikoarme Modularisierung.
9. Manuelle und externe Abnahmen.

Die Reihenfolge beginnt bei den beobachtbaren Produktionsfehlern. Modularisierung
darf erst folgen, wenn die Laufzeitpfade stabilisiert und reproduzierbar geprüft
sind.
