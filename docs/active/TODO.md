# TODO — Status & Meilensteine

**Autoritative Spezifikation:** [`FUNKTIONALE_ANFORDERUNGEN.md`](FUNKTIONALE_ANFORDERUNGEN.md)  
**Autoritativer Entwicklungsplan:** [`UMSETZUNGSPLAN.md`](UMSETZUNGSPLAN.md)  
**Changelog:** [`RECENT_CHANGES.md`](RECENT_CHANGES.md)  

**Stand:** 2026-11-25

## Referenzvergleich: Phase 4 abgeschlossen (2026-11-24)

Die Ownership- und MRO-Härtung ist umgesetzt und in
[`docs/architecture.md`](../architecture.md) verbindlich dokumentiert.
`PlayerGridFlet` bleibt Koordinationspunkt; Window/Layout, Session/State und
Rendering besitzen jeweils eindeutige aktive Owner. Eine konkurrierende
Layout-Implementierung im Klassenkörper wurde nicht gefunden.

## Referenzübernahme: laufend (2026-11-24)

Der historische Vergleich und das frühere Umsetzungsprotokoll liegen im
[Dokumentationsarchiv](../archive/20261125_konsolidierung/README.md). Die noch
offenen Referenzverbesserungen sind in Abschnitt 7.1 des
[konsolidierten Korrektur- und Umsetzungsplans](KONSOLIDIERTER_KORREKTUR_UND_UMSETZUNGSPLAN.md#71-offene-verbesserungen-aus-dem-referenzvergleich)
festgehalten.

---

## 1. Aktiver Meilenstein: Stabilität, UI-Ergonomie, Trimmer & echte QA

Aktueller Umsetzungsstand: [`UMSETZUNGSPLAN.md`](UMSETZUNGSPLAN.md). Anforderungen bleiben in [`FUNKTIONALE_ANFORDERUNGEN.md`](FUNKTIONALE_ANFORDERUNGEN.md); der proportionale Prüfablauf und die optionale Koordination stehen in [`RUNBOOK_REVIEW_AND_TESTING.md`](RUNBOOK_REVIEW_AND_TESTING.md).

**Auflösungsprüfung:** Bekannte reine Unter-1080p-HLS-Angebote werden auch
bei separatem Audio vor der Kachelerstellung abgelehnt; der Roomcards-Hinweis
ist im Browser geprüft. Gemischte Qualitätsstufen mit separatem Audio bleiben
auf Nutzerentscheidung adaptiv; unbekannte Auflösungen sowie Reload/Reconnect
sind nicht vollständig abgesichert. Details und Nachweise in
[`UMSETZUNGSPLAN.md`](UMSETZUNGSPLAN.md#schritt-10).

**Review-Nachtrag (2026-11-25):**

- **Player-Stabilität:** Der dokumentierte Grid-Ausfall mit Reload-Schleife
  bleibt ursächlich ungeklärt; Logdaten und automatisierte Tests ersetzen
  keine korrelierte Flet-/Live-Abnahme (Schritt 10).
- **Downloadpanel:** FA-DL-25 war fälschlich als erfüllt markiert. Der aktuelle
  Control-Aufbau weicht vom Soll ab; die konkreten Abweichungen und
  Abnahmekriterien stehen in Schritt 4.
- **Weitere Statuskorrekturen:** FA-DL-26 ist nur für den HLS-Pfad belegt;
  der getrennte A/V-Muxpfad in `dl_cb.py` muss erst nachvollzogen werden.
  FA-RC-30 ist als historische, durch die spätere Web-UI abgelöste
  Layoutreferenz aus der Liste aktueller Soll-Erfüllungen herausgenommen.
  Dashboard-Zahlen stehen in der Spezifikation.
- **Roomcards-Semantik:** „Region/Ethnie“ ist eine heuristische Text-/Tag-
  Zuordnung, kein verlässliches Datenfeld. „Aufnahme“ startet zugleich den
  Player und die Auto-Aufnahme. Die fachliche Wortwahl und ein getrennter
  Abspielpfad bleiben offen; siehe FA-RC-32 und RC/P.

**Statuspflege bei Umsetzung:** Wird ein offener Punkt bearbeitet, den passenden TODO-Eintrag direkt gegen Soll-Anforderung, aktuellen Code und tatsächlich ausgeführte Tests bzw. Abnahme prüfen. Danach den TODO- und Planstatus mit dem belegten Ergebnis synchronisieren. Ein erledigter Implementierungspunkt ist nicht automatisch vollständig abgenommen; offene Tests oder manuelle Prüfungen bleiben separat offen. Bereits abgehakte, nicht berührte Punkte werden dabei nicht pauschal erneut auditiert. Die verbindliche Regel steht in den [Spielregeln des Umsetzungsplans](UMSETZUNGSPLAN.md#spielregeln-für-jeden-schritt).

- **P2 Keep/Delete-Fensterabschluss:** Der Event-Loop-Red-Test reproduzierte
  zuerst den Fehler (**4 failed, 37 passed**). Aufnahmen finalisieren nun
  bestätigt asynchron vor dem Teardown; ein fehlender oder fehlschlagender
  Dispatcher stoppt den Close sichtbar. Die späteren gezielten Läufe
  (**41**, **30** und **3 passed**) sowie der kanonische Headless-Lauf mit
  allen vier Checkpoints vom 09.11.2026 sind grün. Zusätzlich ignoriert der
  Close-Pfad einen Duplicate-Close während der asynchronen Finalisierung einer
  bestätigten Aufnahme; sechs fokussierte Regressionfälle belegen genau eine
  Finalisierung und einen Teardown. Die reale Flet-/Fenster-Abnahme bleibt
  offen; Details in
  [`UMSETZUNGSPLAN.md`](UMSETZUNGSPLAN.md#schritt-1).

- **Teilweise erledigte Review-/Sicherheits-Nacharbeit:** `src/roomcards/web_api.py` erzwingt nun Loopback-/Origin-/Host-Prüfungen für mutierende Endpunkte, validiert JSON-Objekte, Pfad-/Range-Grenzen und liefert den tatsächlichen Request-Port als `api_base`; nur eine optionale gemeinsame Helper-Schicht bleibt offen. Details in [`UMSETZUNGSPLAN.md`](UMSETZUNGSPLAN.md#cr-08---roomcards-api-trust-boundary).

- **Neuer priorisierter Fehlerstrang Roomcards/Web-UI:**
  - [x] **Favoriten-Tab-Latenz:** `favorites_live` und
    `favorites_offline` verwenden Cache/lokale Platzhalter ohne externe
    Nachladeaufrufe. Regressionstest und Browser-Verifier bestanden; die
    beobachtete Latenz von etwa 14 Sekunden ist im lokalen Pfad behoben.
  - [ ] **Tabs:** Der manuelle Wechsel zwischen **Alle**, **Im Grid**,
    **Favoriten Live** und **Favoriten offline** war unauffällig. Die
    reproduzierbare Browser-Prüfung mit absichtlich verzögerten und
    vertauschten Antworten ist bestanden; die externe Abnahme bleibt offen.
  - [x] **Aktivitätsanzeige (FA-RC-38):** Der echte Playwright-Browser prüft
    sichtbaren Start/Ende-Zustand innerhalb von 3 s und keinen Reload ohne
    Statusänderung; der gekoppelte Lauf mit einer echten PlayerGrid-Instanz
    bleibt offen.
  - [ ] **Vorschau:** Hover-Churn, Cleanup, `PreviewStreamerGuard` und der
    neue Vorschau-Tab ohne Reload sind automatisiert geprüft. Die externe
    Live-Media-/Flet-Abnahme bleibt ausdrücklich offen.
  - [ ] **Layout:** „Weitere Filter“ bleiben im
    800px-Browser-Viewport, Roomcards halten die Mindestbreite von **286px**
    (130 % der bisherigen 220px-Basis) und **„📥 Aufnahme“** bleibt sichtbar
    und bedienbar. Die echte Raumkarten-Größen-, Live-Media- und Fenster-/
    Desktop-Abnahme bleibt offen.
  - [ ] **Semantik:** Entscheiden, ob **„Aufnahme“** als Öffnen-und-
    Aufnehmen-Aktion beibehalten, eindeutiger benannt oder um einen
    getrennten Abspielpfad ergänzt wird.
  - [ ] **Filtersemantik:** „Region/Ethnie“ als heuristische Suche über
    mehrere Textfelder einschließlich Tags kennzeichnen oder fachlich
    präzisieren; keine exakte Ethnie-Klassifikation behaupten.
  - [ ] **Player:** Reconnect-/Seek-Freeze im echten Flet-/Live-Stream-
    Fenster mit und ohne aktive Aufnahme abnehmen; die bestehende
    Freeze-Diagnose und ihre Logs sind dokumentiert, aber der echte
    sichtbare Endzustand bleibt offen.
  - [x] Überlappende Seeks: ein älterer Seek-Abschluss kann den Zustand des
    neuesten Auftrags nicht mehr zurücksetzen; Red/Green-Regression siehe
    Schritt 10 im Umsetzungsplan.
  - [ ] Erst nach bestätigter Ursache Red-Tests und minimale Fixes planen.
    Details und Abschlusskriterien stehen in [`UMSETZUNGSPLAN.md`](UMSETZUNGSPLAN.md#offener-fehlerstrang-roomcards-web-ui-und-player-stabilität-2026-11-07).

- **Phase 1: System-Stabilität & Performance (Kritisch / Blocker)**
  - [x] P1.1: Behebung des Download-Retry-Sturms bei fehlendem 1080p (kein Dauerspawn neuer `dl_cb`-Prozesse bei permanenten Fehlern).
  - [x] P1.2: Netzwerk-Auflösung aus dem UI-Refresh ausgelagert; Reconnects laufen mit 8s Timeout und Semaphore-Limit 2.
  - [x] P1.3: Isolation des Kachel-Schließens per „X“ (Verhindern, dass `grid.controls` schlagartig geleert wird).
  - [x] P1.4: Behebung des Endlos-Loops am Part-Ende bei Offline-Streams (sauberes Stoppen & Umschalten auf `ENDED`/Offline-Overlay).
- **Phase 2: Audio & Playback-Präzision**
  - [x] P2.1: MPV-Synchronität gegen A/V-Desync (`video-sync=audio`, `autosync=30`, 16 MiB Demuxer).
  - [x] P2.2: Single-Audio („Ton folgt Mauszeiger“) Entprellung (70 ms Debounce gegen Mute-Glitches).
  - [x] P2.3: Audio-Solo Bugfix (`self.entries` statt toter Variable `self.player_entries`).
  - [x] P2.4: Sofortige Tempowirksamkeit ohne Menü-Dismiss (`video.update()`).
- **Phase 3: UI-Ergonomie & Responsive Layout**
  - [x] P3.1: Menüinhalte verschlanken (Tempozeile & URL-Ellipsis auf max. 240 px).
  - [x] P3.2: Deckelung der Aufnahme- und Aktions-Buttons auf max. 26 px.
  - [x] P3.3: Downloadpanel bei halbem Desktop verschlanken (Label „Downloads“ weg, Stats kompakt).
  - [x] P3.4: Downloadpanel Mindesthöhe auf ca. 72 px senken & historische Durchschnittsrate berechnen.
  - [x] P3.5: Einheitliches 16:9-`child_aspect_ratio` gegen Bildverzerrung.
  - [x] P3.6: Sichtbare Spaltenauswahl auf 1–8 erweitert (27.10.2026).
  - [x] P3.7: Setting `pause_on_minimize` sauber registrieren und einbinden.
- **Phase 4: Trimmer, Web-UI & echte QA**
  - [x] P4.1: Trimmer mit Playhead-Live-Sync, tolerantem Zeit-Parser und Avidemux-Starter. Aktueller Dialog: 980 px breit, Vorschau/Timeline 960 px.
  - [x] P4.2: Web-UI: Trennung von Bild-Refresh (nur Thumbnails) und Raum-Reload (Button).
  - [x] P4.3: Web-UI: Hover-Delay für Video-Previews auf 500 ms anheben.
  - [x] P4.4: Strikte 1080p-Prüfung (Abweisung von Fake-1080p Broadcastern).
  - [x] P4.5: Testqualität durch konkrete Zustands- und End-to-End-Prüfungen verbessert.
- **Phase 5: LIVE-Anzeige und begrenzter DVR-Hook**
  - [x] P5.1: LIVE-Badge Indikator (`[● LIVE]` bei <3s Versatz, `[○ -MM:SS]` bei Zurückspulen).
  - [x] P5.2: `_jump_player_to_live()` Direkt-Seek ans aktuelle Live-Ende und Wiedergabe fortsetzen, sofern nicht manuell pausiert.
  - [x] P5.3: Heartbeat-Cleanup-Hook bei Kachel-Schließen. Er löscht nicht den DVR-Segment-Cache; `dvr_handoff.py` bleibt laut FA-QS-10 Reserve und ist nicht in den Live-Playback-Flow integriert.
- **Phase 6: E2E-Reaktivierung**
  - [x] P6.1: Reaktivierung des Playwright E2E-Tests `tests/e2e/test_open_room_and_preview.py`.

---

## 2. Bisheriger Stand & Abgeschlossene Vorstufen

- **UI-Modernisierung Desktop & Roomcards Master (2026-10-17):**
  - Kompaktes Spaltenmenü Option C (`[ ⊞ 2 Spalten ▾ ]`, damals Presets 1/2/3/4; am 27.10. auf 1–8 erweitert).
  - Download-Panel mit Tabs `[Aktiv (X)]` / `[Behalten (Y)]` (damaliger Stand;
    FA-DL-25 verlangt zusätzlich „Gelöscht“ und ein separates Tab-Layout).
  - PiP-Videoplayer im Schnittdialog integriert.
  - Roomcards Web-UI mit 180px-Kompaktraster und Tag-Filterbar.
- **Entwicklungsplan Schritte 0 bis 11:** Automatisierte Umsetzung weitgehend abgeschlossen; manuelle Fenster-/Systemabnahmen sind bei den Schritten 1, 2, 3, 4, 8 und 10 noch offen. Schritt 12 wartet zusätzlich auf die externe Clean-Windows-Validierung (FA-QS-09). Maßgeblich ist der jeweilige Status in `UMSETZUNGSPLAN.md`.
- **Mouflon v2 & xHamsterLive / Stripchat:** ✅ Entschlüsselung, Proxies und Loudness-Messung aktiv.
- **AV-Sync & HLS-Muxing:** ✅ `-fflags +genpts+discardcorrupt` und Resample-Filter.
- **Proaktives Resilienz-Audit:** ✅ Win32 Job Object Kill-on-Close, reentrantes Download-State Lock, asynchrone Lösch-Retries.
- **Arbeitsablauf und Koordination (aktualisiert am 2026-11-09):**
  - Direkte Bearbeitung ist der Standard; Rollen und Koordinator-Workflow sind
    optionale Hilfen, sofern Nutzerwunsch oder Aufgabenregel sie nicht verlangt.
  - Bei koordinierter Arbeit gelten Dispatch, Handoffs und Gate-Reihenfolge aus
    [`RUNBOOK_REVIEW_AND_TESTING.md`](RUNBOOK_REVIEW_AND_TESTING.md); sie sind
    keine Voraussetzung für jede Änderung.
  - Der technische Kanal in `tools/governance_dashboard.py` und
    `tools/governance_protocol.py` bleibt verfügbar und erzwingt sein Protokoll
    nur innerhalb dieses koordinierten Ablaufs.
  - Modulare Entflechtungsplanung in [`docs/architecture/SRC_MODULARIZATION_PLAN.md`](../architecture/SRC_MODULARIZATION_PLAN.md).

---

## 3. Verbleibende finale Prüfungen

Die Reihenfolge priorisiert aktuelle Verifikations- und Trust-Boundary-Blocker,
dann Lifecycle-/Runtime-Korrektheit, anschließend Abnahmen und Wartbarkeit.
Abhängigkeiten und Abschlusskriterien stehen im
[Umsetzungsplan](UMSETZUNGSPLAN.md#empfohlene-umsetzungsreihenfolge).

**Priorisierte Stabilisierung A–F:** Die Quellkorrekturen und fokussierten
Regressionen für Recorder-Retry, Snapshot-/Growing-State, Restore-Debounce,
Testlog-Isolation und getrennte Runtime-Refresh-Pfade sind eingearbeitet.
27 fokussierte Core-/Runtime-Tests bestanden. Player-spezifische Tests und der
Flet-API-Check bleiben wegen des fehlenden `flet`-Pakets hier unbestätigt;
reale Flet-/Live-/Windows-Abnahmen und die anschließende Modularisierung sind
weiterhin offen. Details und Einzelstatus stehen im
[konsolidierten Korrektur- und Umsetzungsplan](KONSOLIDIERTER_KORREKTUR_UND_UMSETZUNGSPLAN.md).

### Aktiver Freeze-Diagnoseblocker

- [x] Seek-/Snapshot-Race behoben: ein laufender Seek wird nicht mehr durch die gemessene alte Videoposition überschrieben.
- [x] Stall-Erkennung erweitert: Live-Streams und wachsende lokale Aufnahmen benötigen tatsächlichen Positionsfortschritt; `is_playing()` allein genügt nicht.
- [x] Reconnect-/Reload-Ursachen isoliert: fehlgeschlagenes `play()` konnte als Erfolg erscheinen; der synchrone Reload-Fallback setzte keine Wiedergabe fort.
- [x] Strukturiertes Player-Logging in `logs\player.log` ergänzt.
- [x] Fokus nach Minimierung behandelt ein ausbleibendes Restore-Ereignis;
  Pausefehler und prozesslokale Grid-/Page-/Loop-Kennungen ergänzen die
  Diagnose. Die Headless-Suite besteht mit vier Checkpoints und 611 Pytests;
  der reale Fenster-/Live-Pfad und die Ursache bleiben offen.
- [x] Ursachen-Audit erweitert: Minimierungs-Restore, Growing-File-EOF-Resume,
  lokale Aufnahme-/Playlist-Handoffs und UI-Thread-sicherer Quellen-Fallback
  setzen keinen falschen `playing`-Zustand mehr und lösen keine synchrone
  Netzwerkauflösung auf dem UI-Thread aus.
- [ ] Echte Flet-/Live-Abnahme mit korrelierter Logdatei durchführen; Roomcards-Vorschau separat mit und ohne maximaler Qualität vergleichen.
- [ ] **Grid-/Streamausfall (09.11./24.11.):** Laut Nutzer springen bei
  Reconnects betroffener Langzeit-Streams die Positionsmarkierungen auf 0,
  während die Gesamtdauer weiterläuft. Das passt zu den Reload-Pfaden, die
  `position_ms` zurücksetzen, aber `duration_ms` behalten; Snapshot-Abfragen
  hielten eine bekannte Dauer für Nicht-Growing-Quellen fest. Reconnect und
  Reload setzen jetzt beide Werte zurück. Zusätzlich werden Player-Detail-
  controls im Downloadzyklus nur einmal aktualisiert und konkurrierende
  manuelle/automatische Reconnects pro Player blockiert; fehlgeschlagener
  Dispatch löst die Sperre wieder. Regressionstests sind ergänzt, aber wegen
  fehlender `.venv/Scripts/python.exe` noch nicht ausgeführt. Die
  Einzelplayer-Netzunterbrechung lief gepuffert ohne Freeze; die Mehrplayer-
  Stalls und 100-s-Refreshzyklen vom 24.11. bleiben ein separater Befund.
  Details in
  [Schritt 10](UMSETZUNGSPLAN.md#schritt-10).
- [x] **Diagnose-Logging erweitert (09.11.):** `video_play_failed` enthält bei
  zuordenbarem Video-Control jetzt Entry-ID, Label und Source-Typ.
  `growing_playback_start_failed` ergänzt den Playlist-Handoff um Dateiname
  (ohne vollständigen Pfad), Größe und Laufzeitstatus. Refresh-Fehler und
  ein zerstörter Flet-Session-Kontext werden mit Stage und Entry-IDs erfasst;
  Zyklen ab 2 s werden höchstens alle 30 s gemeldet. Der Grid-Ersatz durch
  „Letzte Aufnahmen laden“ protokolliert Start und Abschluss. Sechs gezielte
  Logging-Tests sowie Syntax- und Diff-Prüfung bestanden; die echte
  Flet-/Live-Abnahme und die Ursache des Grid-Ausfalls bleiben offen.

1. **Verifikations-Blocker erledigt:** `invoke_callback`-Docstring und Source-Quality-Prüfung sind wieder grün. Der aktuelle kanonische Lauf ist als Nachweis dokumentiert; die übrigen manuellen und fachlichen Abnahmepunkte bleiben separat offen.
2. **P1 — Roomcards/Web-UI-Races und Preview-Lifecycle (`FA-RC-33–38`):** Tab-Race, Hover-Churn, Vorschau-Tab ohne Reload, Filter-Viewport und 286px-Kachelgröße sind automatisiert browserseitig verifiziert; echte Live-Media-/Desktop-Abnahmen bleiben offen.
3. **P1 — Player-Freeze-Abnahme (Schritt 10):** Reconnect, Seek, lokale Aufnahme und Kachel-Lifecycle im echten Flet-/Live-Stream-Fenster prüfen; die vorhandene Diagnose und Logs sind kein Ersatz für die sichtbare Abnahme.
4. **P1 — Keep/Delete-Fensterabschluss (`FA-DL-16`):** Async-Orchestrierung und sichtbarer Dispatcher-Fehlerpfad sind automatisiert bestätigt; die reale Flet-/Fenster-Abnahme bleibt offen.
5. **P2 — Runtime-Verträge (CR-01/02/03):** Alle vier Bool-Settings normalisieren Textwerte explizit. Beide SIDX-Range-Pfade nutzen begrenzte Timeouts; ein Timeout des Index-Requests endet im dokumentierten `None`/`False`-Fehlerpfad und Worker-Fehler von `download_chunks_parallel()` liefern `False`.
6. **P2 — Aufnahme-Aktion (CR-07 / `FA-DL-28`):** Der wirkungslose Button für normale Downloads bleibt verborgen; die Bestätigung einer Auto-Aufnahme ist auf der Karte sichtbar. Low-Disk-Warnung, Start ohne Abbruch und der fehlende-Datei-/Keep-/Delete-Pfad sind automatisiert geprüft. Die echte Flet-Abnahme bleibt offen.
7. **P2 — Verifikationslücken (Schritt 7/8/10):** FA-PL-12d begrenzt auf drei Dauer-Abfragen mit zwei 1,5-s-Pausen und einem ffprobe-Fallback; echte Flet-/Live-Abnahmen für Minimieren/Reconnect sowie FA-PL-07/16/22 bleiben offen. Schritte 2–4 ebenfalls in den gebündelten Desktop-Lauf aufnehmen.
8. **Nachrangig — Roomcards API Trust Boundary (CR-08):** Loopback-/Origin-/Host-, JSON-, Pfad- und Größenverträge sind automatisiert verifiziert; nur eine optionale gemeinsame Helper-Schicht bleibt offen.
9. **P3 — Diagnose/Typverträge (CR-04/05):** Unerwartete Prozessfehler werden sichtbar protokolliert; TypedDicts bleiben ohne belegten Grenzfall unverändert.
10. **P4 — Architektur-/Roadmap-Punkte:** Die beiden durch MRO überschatteten Render-Definitionen `_cancel_growing_monitor()` und `_get_reconnect_semaphore()` wurden aus `PlayerRenderMixin` entfernt und gezielt verifiziert. Die breitere CR-06-Entflechtung bleibt nach den Funktionsfixes und nach Abgleich des Modularisierungsplans offen: Render-/Download-Mixins sowie separat Server/Launcher-Lifecycle und CLI-Multiplexer (Details in [`UMSETZUNGSPLAN.md`](UMSETZUNGSPLAN.md#cr-06--große-mixins-schrittweise-entflechten)). Je Änderung nur eine belegte Verantwortlichkeit. Settings-Normalisierung, API-POST-Verträge und Aufnahme-Button bleiben bei CR-01/08/07. FA-PL-31 (Drag & Drop) bleibt Machbarkeits-/Produktentscheidung; Trim-Heuristiken aus Roadmap Schritt 13 sind nicht releasekritisch.
11. **Abschluss — Clean-Windows DIST2/DIST2B (`FA-QS-03/09`):** Erst nach allen lokalen Code-Lanes, aktuellem vollständigem Headless-Lauf und manueller Abnahme; Zielsystem ohne Python. Siehe [Schritt 12](UMSETZUNGSPLAN.md#schritt-12).

**Testnachweis (2026-11-07):** `powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1` führte den vollständigen Lauf mit **546 passed** und vier bestandenen Checkpoints aus. Zusätzlich ergab `.\.venv\Scripts\python.exe -m pytest tests\test_source_quality.py -q` **4 passed**. Die neue 286px-Kachelgröße ist im Browser-Regressionsfall abgedeckt; echte Flet-/Live-Stream-, Clean-Windows- und weitere manuelle Abnahmen bleiben offen.

**Testnachweis (2026-11-09):** Der kanonische Befehl
`powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1`
bestand alle vier Checkpoints. Externe Raumkarten-, Flet-/Live-Stream- und
Clean-Windows-/DIST2-Abnahmen bleiben offen.

**Gezielte Seek-Race-Verifikation (2026-11-09):** Der neue Test
`.\.venv\Scripts\python.exe -m pytest tests\test_duration_and_progress.py::test_latest_video_seek_stays_active_until_newest_seek_completes -v`
bestand (**1 passed**); der kombinierte Lauf
`.\.venv\Scripts\python.exe -m pytest tests\test_duration_and_progress.py tests\player\test_stream_reconnect_nonblocking.py tests\test_source_quality.py -q`
bestand (**28 passed**, keine Skips). `.\.venv\Scripts\python.exe tests\verify_player_grid.py`
meldete **ALL PASS**; `py_compile` für `src\ui\player_render_mixin.py` und
`git diff --check` bestanden. Der Red-Lauf hatte zuvor reproduziert, dass der
Abschluss von Seek A den noch aktiven Seek B zurücksetzte. Nach Ergänzung der
Token-Weitergabe-Assertions bestand auch die vollständige Datei
`.\.venv\Scripts\python.exe -m pytest tests\test_duration_and_progress.py -v`
(**11 passed**). Die echte Flet-/Live-Stream-Abnahme bleibt offen.
