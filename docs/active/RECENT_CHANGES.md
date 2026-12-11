# Recent Changes — Stichpunkt-Übersicht

Diese Datei bündelt die dokumentierten Projektänderungen chronologisch. Sie
fasst die Entwicklung von PlayerGrid ab Oktober 2026 zusammen; ältere
Einzelheiten aus Juli bis Anfang Oktober stehen im verlinkten Archiv. Für den
aktuellen Implementierungs- und Abnahmestatus sind weiterhin
[`TODO.md`](TODO.md), [`UMSETZUNGSPLAN.md`](UMSETZUNGSPLAN.md) und
[`FUNKTIONALE_ANFORDERUNGEN.md`](FUNKTIONALE_ANFORDERUNGEN.md) maßgeblich.

## Gesamtübersicht

Die wesentlichen Änderungen seit Projektbeginn bis Dezember 2026:

* **Player und Wiedergabe:** Multi-Stream-Grid und Karten-Lifecycle,
  Audiofokus und Tastatur-/Playback-Steuerung, Reconnect/Reload,
  Stream-Statusdiagnose, minimierungsbewusste Wiedergabe und Trimmer.
* **Downloads und Aufnahmen:** getrennte HLS-/URL-Downloadpfade,
  Hintergrund-Worker, Retry- und Prozesshärtung, wachsende Aufnahmedateien,
  Keep/Delete-/Concat-Abläufe und Downloadpanel.
* **Roomcards:** Umstellung auf die Web-UI und Ausbau von Suche, Filtern,
  Favoriten, Vorschauen, Aktivitätsanzeige und Player-/Aufnahmeaktionen.
* **Architektur und Laufzeit:** Aufteilung der Player-Verantwortlichkeiten
  auf Mixins und Module, zentrale Session-/Settings-Verwaltung,
  Windows-/Packaging-Unterstützung sowie sichere Pfad- und Prozessauflösung.
* **Qualität und Projektpflege:** Regressionstests für Player, Runtime und
  Web-UI, Headless-/Playwright-Verifikation, konsolidierte Anforderungen und
  Umsetzungsdokumente sowie Agenten-, Governance- und Übergabeprotokolle.
* **Abnahmegrenzen:** Automatisierte Prüfungen sind nicht gleichbedeutend mit
  einer realen Flet-/Windows-/Live-Stream-Abnahme. Offene Punkte und der
  jeweils belegte Stand stehen im Umsetzungsplan und TODO.

## 2026-12-11

* **Zuletzt gepushte Änderung:** `PlayerGrid.zip` wurde aus dem Repository
  entfernt. Da die 354-MB-Datei auch in einem älteren, noch nicht gepushten
  Commit lag, wurde die lokale, noch nicht veröffentlichte `main`-Historie
  bereinigt, sodass der Blob nicht mehr übertragen wird. Der Push nach
  `origin/main` war erfolgreich; lokale und entfernte Branches sind synchron.

## 2026-11-25

* **Governance und Übergaben:** Das Repository erhielt einen
  Dispatch-/Handoff-Ablauf mit Protokoll, Statusdateien und Testanfragen.
  Diese Hilfsinfrastruktur ergänzt die Projektregeln und ändert nicht den
  PlayerGrid-Laufzeitpfad.
* **PlayerGrid-Stabilität und Roomcards:** Änderungen an Player-State,
  Download-/Growing-File-Verarbeitung, Stream-Reconnect und Roomcards
  verbesserten Fehlerbehandlung, Aktivitäts-/Roomlist-Verhalten und
  UI-Aktualisierung. Ergänzende Regressionstests decken Player-, Reload-,
  Reconnect-, Download- und Web-UI-Verträge ab. Die größeren automatisierten
  und manuellen Abnahmen sind im Umsetzungsplan getrennt ausgewiesen.
* **Erfüllungsstatus der Anforderungen nach Codeabgleich bereinigt:**
  FA-PL-12c, FA-DL-25 und FA-DL-26 stehen wieder als teilweise/offen, bis die
  bekannten Playback-, Panel- und A/V-Mux-Lücken geschlossen oder abgenommen
  sind. FA-RC-30 ist als historische, später abgelöste UI-Referenz
  gekennzeichnet. Die Dashboard-Zahlen wurden neu berechnet. Der Muxpfad von
  `dl_cb.py` und die Paneldarstellung bleiben als Arbeit offen; Produktivcode
  wurde nicht geändert.

* **Reconnect-Zeitachse vereinheitlicht:** Remote-Reconnect und Player-
  Reloads setzen Position und Dauer gemeinsam zurück; der Reconnect-Manager
  aktualisiert die neue Playlist vor dem Play-Aufruf. Fokussierte
  Regressionstests wurden ergänzt, konnten aber nicht ausgeführt werden, da
  die vorgeschriebene `.venv/Scripts/python.exe` in dieser Umgebung fehlt.
* **Doppelpfade bereinigt:** Downloadzyklen aktualisieren Player-Detailcontrols
  nicht mehr doppelt. Manueller Reload und automatischer Reconnect teilen nun
  eine Task-Sperre pro Player; ein fehlgeschlagener Dispatch gibt die Sperre
  wieder frei und wird protokolliert. Der alternative Remove-Snapshot-Pfad
  bleibt wegen seiner Regressionstest-Abdeckung erhalten. Regressionstests
  sind ergänzt, aber wegen der fehlenden Projekt-venv noch nicht ausgeführt.

### Geänderte Code-Dateien im Detail

* **Player-State und Aufnahmen:**
  [`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)
  begrenzt Runtime-Abfragen, protokolliert fehlgeschlagene Positionsmessungen
  und liefert den Erfolg sicherer Pause-Aufrufe zurück.
  [`src/player/growing_file_manager.py`](../../src/player/growing_file_manager.py)
  behandelt wachsende Aufnahmen und eingefrorene Frames am Dateiende;
  [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)
  trennt den Download-Refresh vom begrenzten Player-Runtime-Refresh und beendet
  diesen bei zerstörter Flet-Session.
* **Player-Identität und Lifecycle:**
  [`src/player/player_grid.py`](../../src/player/player_grid.py) ergänzt
  Runtime-/Session-Status; [`src/player/player_session.py`](../../src/player/player_session.py)
  übernimmt fehlgeschlagene Pause-Aufrufe in den Playerzustand.
  [`src/player/player_sources_mixin.py`](../../src/player/player_sources_mixin.py)
  markiert den aktiven Player und hält Dateipfade für wachsende Quellen aktuell.
  [`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py)
  verhindert parallele Restore-Verarbeitung und bestimmt nach dem Entfernen
  einer aktiven Kachel den nächsten aktiven Player neu.
* **Reload und Reconnect:**
  [`src/player/stream_reconnect_manager.py`](../../src/player/stream_reconnect_manager.py)
  und [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)
  verwenden eine gemeinsame Task-Sperre pro Kachel. Reload und Reconnect
  setzen Position und Dauer zurück, aktualisieren die Playlist vor der
  Wiedergabe und geben Sperren auch bei Fehlern frei. Ein fehlgeschlagener
  Task-Dispatch wird protokolliert.
* **Roomcards-Filter und Web-UI:**
  [`src/roomcards/roomlist_client.py`](../../src/roomcards/roomlist_client.py)
  unterstützt den Tag-Modus „ausschließen“ clientseitig.
  [`src/runtime/settings.py`](../../src/runtime/settings.py) normalisiert
  Web- und eingebettete Tag-Modi getrennt.
  [`src/roomcards/web/index.html`](../../src/roomcards/web/index.html),
  [`src/roomcards/web/static/app.js`](../../src/roomcards/web/static/app.js)
  und [`src/roomcards/web/static/style.css`](../../src/roomcards/web/static/style.css)
  ergänzen die verständliche Anzeige ausgeschlossener Tags, ordnen die
  Sortierung neu an und aktualisieren Vorschaubilder nach erfolgreichen
  automatischen Room-Reloads.
* **Runtime, Download und Controls:**
  [`src/runtime/core.py`](../../src/runtime/core.py) erlaubt ein konfigurierbares
  Runtime-Log-Verzeichnis über `PLAYERGRID_LOG_DIR`.
  [`src/runtime/dl_cb.py`](../../src/runtime/dl_cb.py) unterscheidet permanente
  Offline-/Privatfehler von temporären Netzwerkfehlern und behandelt Retries
  entsprechend. [`src/ui/player_card_builder.py`](../../src/ui/player_card_builder.py)
  skaliert Player-Controls proportional zur UI-Skalierung.
* **Governance-Code:** [`tools/governance_protocol.py`](../../tools/governance_protocol.py)
  und [`tools/governance_dashboard.py`](../../tools/governance_dashboard.py)
  persistieren Dispatches und Übergaben und prüfen Rollen-Scopes sowie
  geänderte Dateien; die zugehörigen Verträge stehen in
  [`tests/test_governance_protocol.py`](../../tests/test_governance_protocol.py).
* **Regressionstests:** Ergänzt bzw. erweitert wurden
  [`tests/player/test_growing_file_manager.py`](../../tests/player/test_growing_file_manager.py),
  [`tests/player/test_player_session.py`](../../tests/player/test_player_session.py),
  [`tests/player/test_runtime_log_regressions.py`](../../tests/player/test_runtime_log_regressions.py),
  [`tests/player/test_stream_reconnect_nonblocking.py`](../../tests/player/test_stream_reconnect_nonblocking.py),
  [`tests/player/test_window_minimize_throttle.py`](../../tests/player/test_window_minimize_throttle.py),
  [`tests/player/test_player_grid_multi_stream.py`](../../tests/player/test_player_grid_multi_stream.py),
  [`tests/player/test_reload_close_race.py`](../../tests/player/test_reload_close_race.py),
  [`tests/player/test_stream_reconnect_manager.py`](../../tests/player/test_stream_reconnect_manager.py),
  [`tests/roomcards/test_roomlist_contract.py`](../../tests/roomcards/test_roomlist_contract.py),
  [`tests/runtime/test_dl_cb_fallback.py`](../../tests/runtime/test_dl_cb_fallback.py),
  [`tests/runtime/test_settings_additional.py`](../../tests/runtime/test_settings_additional.py),
  [`tests/unit/test_core.py`](../../tests/unit/test_core.py) und
  [`tests/verify_web_ui.py`](../../tests/verify_web_ui.py).
  [`tests/conftest.py`](../../tests/conftest.py) isoliert Runtime-Logs pro
  Testlauf; [`tests/check_flet_api.py`](../../tests/check_flet_api.py) prüft
  zusätzlich die Keywords von `flet_video.Video` gegen die installierte API.
* **Separates Referenzprojekt:** `Gridplayer-main/` wurde als eigenständiger
  Projektbaum mit eigener `src/`-Struktur, Tests, Dokumentation und CI
  aufgenommen. Er ist kein Import- oder Laufzeitpfad der PlayerGrid-App im
  Repository-Root.

## 2026-11-24

* **Referenzübernahme – Session-Ownership & Steuerung (A1 abgeschlossen):**
  `PlayerSession` wurde um `stop()` erweitert; direkte Aufrufe von
  `_safe_video_play()`, `_safe_video_pause()` und `_safe_video_stop()` in
  `player_grid.py`, `player_render_mixin.py` und `player_window_mixin.py`
  wurden auf die `PlayerSession`-Fassade migriert. Ein neuer gezielter Testlauf
  `tests/player/test_player_session.py` sichert Lifecycle, Owned Tasks,
  Lautstärkesynchronisation und serielles Play/Pause/Stop ab. Der gezielte
  Pytest-Lauf über 4 Testmodule ergab **29 passed**; Flet-API-Check und
  `git diff --check` waren fehlerfrei.

* **Referenzübernahme – Session-Status:** `PlayerSession` stellt nun mit
  `status_summary()` einen kanonischen Status-Einstieg bereit; die Health-
  Anzeige verwendet diesen Pfad. Der gezielte Lauf bestand mit **20 passed**;
  Flet-API-Check und `git diff --check` waren erfolgreich.

* **Referenzvergleich Phase 4 abgeschlossen:** Die Ownership-Karte in
  [`docs/architecture.md`](../architecture.md) ordnet Player-State, Session,
  Rendering, Window/Layout, Downloads, Aufnahmen und Quellen jeweils einem
  aktiven Owner zu. Die `PlayerGridFlet`-MRO und die Window-/Layout-/Control-
  Methoden wurden geprüft; der Klassenkörper enthält keine konkurrierende
  Layout-Implementierung.

Kompakte Übersicht der wesentlichen Änderungen und Meilensteine
(Oktober–Dezember 2026).

> **Ausführliche Dokumentation:** Alle technischen Details, Codezeilen-Referenzen, Test-Pass-Raten und Sequenzanalysen befinden sich in [`docs/archive/RECENT_CHANGES_DETAILS_202610.md`](../archive/RECENT_CHANGES_DETAILS_202610.md).  
> **Ältere Historie (Juli – 09. Oktober 2026):** [`docs/archive/RECENT_CHANGES_archive_202607_20261009.md`](../archive/RECENT_CHANGES_archive_202607_20261009.md).

---

## 2026-11-09

* **Restore-Fallback und gezielte Grid-Diagnose:** Ein Fokusereignis nach
  Minimierung setzt markierte Player auch ohne Restore-Ereignis fort; bereits
  manuell pausierte Player bleiben pausiert. `window_event.log` enthält den
  Auslöser und prozesslokale Grid-/Page-Kennungen; Pause-Bridge-Fehler werden
  mit Entry-Zuordnung protokolliert. Refresh-Loops protokollieren Start/Ende,
  Loop-ID, beobachtete Entry-Änderungen und Teilzeiten langsamer Zyklen.
  Beobachtete Änderungen sind Stichproben, keine vollständige Änderungshistorie.
  Der gezielte Pytest-Lauf über `test_player_diagnostic_logging.py`,
  `test_window_minimize_throttle.py` und `test_stream_reconnect_nonblocking.py`
  ergab **31 passed**. Die kanonische Suite
  `powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1`
  bestand alle vier Checkpoints mit **611 passed** im Pytest-Checkpoint.
  Ein früherer Browserlauf scheiterte am Tab-Race-Test; separate und spätere
  kanonische Wiederholungen bestanden. Ursache des Grid-Ausfalls und echte
  Flet-/Live-Abnahme bleiben offen.

* **Unter-1080p-Prüfung beim Hinzufügen:** HLS-Master mit separatem Audio
  werden nicht mehr vor der Prüfung bekannter Videoauflösungen durchgelassen;
  Vorauflösungsfehler verhindern die Kachelerstellung. Der bestehende
  Roomcards-Hinweis für 720p wurde im Browser samt unterbliebenem Start geprüft.
  Der gezielte Pytest-Lauf mit `tests\player\test_hls_stream_resolver.py`,
  `tests\ui\test_ui_improvements.py` und `tests\player\test_reload_close_race.py`
  ergab **20 passed**; `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py`
  meldete **ALL PASS**. Bei gemischten Qualitätsstufen mit separatem Audio
  bleibt die adaptive Auswahl unverändert; unbekannte Auflösungen und
  Reload/Reconnect sind damit nicht vollständig abgesichert. Echte Live-
  und Flet-Media-Abnahme bleibt offen.

* **Player-Freeze-Diagnose-Logging erweitert:** Play-Fehler werden bei
  zuordenbarem Video-Control mit Entry-Kontext protokolliert; der Growing-
  Playlist-Handoff ergänzt Datei- und Playback-Status ohne vollständigen Pfad.
  Refresh-Ausnahmen und zerstörte Flet-Sessions enthalten Stage und Entry-IDs,
  langsame Zyklen werden begrenzt gemeldet, und der manuelle Grid-Ersatz durch
  „Letzte Aufnahmen laden“ erhält Start-/Abschlussereignisse. Das ändert keine
  Playback-Logik und klärt die Ursache des Grid-Ausfalls nicht. Der gezielte
  Lauf `.\.venv\Scripts\python.exe -m pytest tests\player\test_player_diagnostic_logging.py tests\player\test_stream_lifecycle.py tests\player\test_growing_monitor.py -q` bestand mit **18 passed**; echte Flet-/Live-Abnahme bleibt offen.

* **Roomcards-Aktivitätsanzeige zeitnah aktualisiert:** Der „Im Grid“-Tab
  initialisiert seinen Statusvergleich aus der gerenderten Room-Antwort und
  gleicht ihn anschließend mit der Aktivitäts-API ab. Der Watcher startet erst
  nach dem initialen Room-Load. Gleichzeitige Statusabfragen werden
  zusammengefasst; Start und Ende aktualisieren im echten Playwright-Browser
  sichtbar innerhalb des 3-s-Prüflimits, unveränderter Status löst keinen
  zusätzlichen Room-Reload aus. Ein verzögerter Initial-Load mit dazwischen-
  liegendem Player-Start wird ebenfalls korrekt abgeglichen.
  `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py` bestand mit **23 Checks**. Der Test verwendet
  einen kontrollierten API-Zustand; der gekoppelte Live-Lauf mit einer
  PlayerGrid-Instanz bleibt offen. Der Red-Lauf reproduzierte den doppelten
  Reload und die verlorene Statusänderung vor den Fixes; das Diff-Review
  ergab keine weiteren Befunde.

* **Aufnahme- und Dauer-Retry-Verträge vervollständigt:** Die Kartenaktion
  „Aufnahme am Ende behalten“ zeigt nach dem Klick direkt Check-Icon und
  bestätigenden Tooltip; ein normaler Download zeigt diese wirkungslose Aktion
  weiterhin nicht. Die 5-GiB-Warnung lässt Auto-Aufnahmen weiter starten. Für
  lokale Medien begrenzt die Dauerauflösung nun drei Abfragen mit zwei
  1,5-s-Pausen und führt danach einmal ffprobe aus. `pytest` über die
  fokussierten Recording-, Card-, Duration- und SIDX-Tests meldete
  **55 passed**. Die reale Flet-/Live-Stream-Abnahme bleibt offen.

* **SIDX-Timeout-Vertrag geschlossen:** Beide Range-Requests verwenden den
  begrenzten Timeout; ein Timeout des Index-Requests wird geloggt und als
  `None` statt als ungefangene Ausnahme zurückgegeben. Der SIDX-Gesamtpfad
  endet damit dokumentiert mit `False`.

* **Keep/Delete-Close-Reihenfolge und Dispatcher-Status verifiziert:** Der
  Event-Loop-Red-Test reproduzierte zunächst **4 failed, 37 passed**. Laufende
  Aufnahmen finalisieren jetzt bestätigt asynchron vor dem Teardown; fehlt der
  Dispatcher oder schlägt er fehl, wird das Schließen sichtbar gestoppt. Die
  gezielten Nachläufe bestanden mit **41**, **30** und **3 passed**. Der
  kanonische Befehl
  `powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1`
  bestand am 09.11.2026 alle vier Checkpoints. Die reale Flet-/Fensterabnahme
  bleibt offen.

* **Close-Fehler defensiv sichtbar:** Dispatcher- und Missing-Recording-Fehler
  rendern über `page.update`; sechs fokussierte Tests belegen für alle vier
  Fehlerpfade sichtbaren Status sowie keinen Close- oder Shutdown-Reset.

* **Duplicate-Close bei bestätigter Aufnahme abgesichert:** Ein wiederholter
  Close-Request während der asynchronen Finalisierung wird ignoriert. Die
  sechs fokussierten Regressionfälle belegen genau eine Finalisierung und
  genau einen Teardown. Dies ist ein automatisierter Lifecycle-Nachweis und
  ersetzt keine reale Flet-/Fenster- oder Live-Stream-Abnahme.

* **Settings-Normalisierung präzisiert:** `download_panel_collapsed`
  normalisiert Bool-Strings explizit; insbesondere wird `"false"` nicht als
  wahr behandelt.

* **Externe Abnahmen weiter offen:** Die automatisierten Befunde schließen
  weder Tab-Races mit verzögerten/umgeordneten Antworten noch Hover-/Preview-
  Lifecycle, reale Roomcard-Größe/Live-Media, Flet-/Live-Stream oder
  Clean-Windows-/DIST2-Abnahmen ab.

* **Gemergte Branch-Referenzen bereinigt:** 16 Remote-Branches, deren Commits
  vollständig in `main` enthalten waren, und sieben lokale gemergte Branches
  wurden entfernt. Neun weitere Remote-Branch-Namen wurden nur gelöscht, weil
  jeweils ein gleichnamiger `origin/_archived/*`-Branch mit identischer
  Commit-ID erhalten blieb. `refactor/src-modularization` ist in `main`
  enthalten. Acht nicht archivierte Remote-Branches mit nicht enthaltenen
  Commits und 16 Archiv-Referenzen blieben zum Erhalt möglicher Arbeit bestehen;
  es gab keine offenen PRs. An Produktivcode oder Projektdateien wurde bei der
  Bereinigung nichts geändert.

* **Ablaufdokumentation abgeglichen:** Direkte Bearbeitung ist der Standard;
  Koordinator-Dispatches, Rollen und Handoffs sind optionale Abläufe. Der
  frühere koordinierte Prozess bleibt für ausdrücklich koordinierte Aufgaben
  beschrieben, ist aber keine Voraussetzung für jede Änderung. Verifikation
  bleibt proportional; ein pauschales Blind-Testing- oder Anti-Mock-Gebot gilt
  nicht. Schritt 11 (FA-RC-25) und seine früheren Testläufe sind von der
  sichtbaren Aktualisierung (FA-RC-38) getrennt; deren browserseitiger
  Nachweis wurde später am selben Tag ergänzt.

---

## 2026-11-07

* **Tab-Race und Preview-Lifecycle reproduzierbar verifiziert:** Ein echter
  Playwright-Lauf verzögert und vertauscht Roomlist-Antworten und bestätigt,
  dass nur die letzte Tab-Aktion den sichtbaren DOM-Zustand verändert.
  Zusätzlich prüft ein Browserfall kurzen Hover-Abbruch, Cleanup der
  Preview-Quelle, stabilen Preview-Start und erneuten Start ohne Seiten-
  Reload. `tests\verify_web_ui.py` meldet `ALL PASS`; JavaScript- und
  Python-Syntaxprüfung sowie `git diff --check` bestanden. Echte
  Flet-/Live-Media-/Clean-Windows-Abnahmen bleiben offen.

* **Responsive Roomcards browserseitig geprüft:** Bei 800px Viewport hält
  die Roomcard die Mindestbreite von 286px, der sichtbare **„📥 Aufnahme“**-
  Button bleibt vollständig im Viewport und „Weitere Filter“ ragen nicht
  heraus. Der echte Desktop-/Live-Media-Endzustand bleibt offen.

* **Roomcards-API-Trust-Boundary vervollständigt:** Download-Verzeichnisse
  akzeptieren nur begrenzte absolute Nicht-Root-Pfade; Fenstergrößen werden
  auf Typ sowie 800–7680px Breite und 600–4320px Höhe geprüft. Relative,
  leere, zu große/kleine und falsch typisierte Eingaben sowie fremde
  Host-/Origin-Requests liefern reproduzierbar 400 bzw. 403. Der gezielte
  API-Lauf meldet 31 passed; ein optionaler gemeinsamer Helper bleibt offen.

* **Prozessstopp-Diagnose präzisiert:** Erwartete `TimeoutExpired`-Fälle
  bleiben tolerant; unerwartete Fehler aus `wait()` werden jetzt mit
  Prozess-ID, Aktion und Fehlertyp im vorhandenen Player-Runtime-Log sichtbar.
  Red-before-Green und der fokussierte Test bestanden mit 2 passed. Eine
  großflächige TypedDict-Migration wurde mangels belegtem Nutzwert nicht
  begonnen.

* **Roomcards-Tabwechsel manuell unauffällig:** Der Wechsel zwischen **Alle**,
  **Im Grid**, **Favoriten Live** und **Favoriten offline** zeigte keinen
  sichtbaren Fehler. Die gezielte Prüfung mit absichtlich verzögerten und
  vertauschten Antworten ist inzwischen automatisiert bestanden.

* **Runtime-, Aufnahme- und API-Verträge gehärtet:** Textuelle Bool-Settings
  werden eindeutig normalisiert, SIDX-/Chunk-Anfragen verwenden begrenzte
  Timeouts, Keep/Delete wartet asynchron auf Dateiaktionen und die Roomcards-
  API begrenzt mutierende Requests auf Loopback-Clients, validiert JSON-Objekte
  und meldet die tatsächliche Request-Basis. Verifiziert mit 563 pytest-Tests
  sowie dem kanonischen PlayerGrid-Verifier (`ALL PASS`).

* **Kurzzeitiger Wiedergabestall als False Positive eingeordnet:** Ein
  Screenshot zeigte kurzzeitig stehende bzw. schwarze Videobereiche bei noch
  sichtbarer Player-Oberfläche und Timeline. Die Wiedergabe setzte sich nach
  kurzer Zeit selbstständig fort; ein dauerhafter Freeze, Fensterstillstand
  oder reproduzierbarer Fehler ist damit nicht belegt. Es wurde deshalb kein
  Produktivcode geändert. Die echte Flet-/Live-Stream-Abnahme mit korrelierter
  `logs\player.log`-Zeitachse bleibt für einen belastbaren Freeze-Nachweis
  weiterhin offen.

* **Unbeabsichtigtes gleichzeitiges Verschwinden zweier Player eingegrenzt und
  abgesichert:** Bei der laufenden Instanz mit PID 11428 waren
  `zendaya_sprouse` und `chee_cha` im Log wiederholt als
  `snapshot_skipped_during_seek` sichtbar, während der Python-Prozess noch
  lief. Es gab keinen `close_window_started`-, `finish_closing`- oder
  `stop_all`-Nachweis; ein echter Fensterabschluss durch den regulären
  Schließpfad ist damit für diesen Vorfall nicht belegt. Als Schutz gegen
  einen nicht zurückkehrenden Flet-Seek-Task setzt ein 5-Sekunden-Watchdog
  `is_seeking` zurück und schreibt `seek_watchdog_reset` in
  `logs/player.log`. Zusätzlich protokollieren `stop_all`,
  `remove_source` und der eigentliche Remove-Pfad ihre Auslösung und
  Entry-ID/Anzahl. Automatisch verifiziert mit
  `pytest tests\player -q` (143 passed),
  `pytest tests\test_duration_and_progress.py -q` (10 passed),
  `tests\verify_player_grid.py` (ALL PASS), `py_compile` und
  `git diff --check`. Eine echte Flet-Fenster-/Desktop-Abnahme und die
  Korrelation eines neuen Vorfalls mit diesen Übergangslogs bleiben offen.

* **Seek-Freeze weiter abgesichert:** Der Player setzte den
  `is_seeking`-Schutz bei einem fehlgeschlagenen oder abgebrochenen Seek nicht
  zuverlässig zurück; danach wurden Laufzeit-Snapshots dauerhaft verworfen.
  Der Seek-Pfad räumt den Schutz jetzt in einem `finally`-Pfad auf und
  protokolliert fehlgeschlagene Seeks. Verifiziert mit
  `tests\test_duration_and_progress.py` (10 passed) und
  `pytest tests\player -q` (143 passed).
* **Schließen bei aktiven Aufnahmen stabilisiert:** Bei einem Close-Request
  erhält der Dialog für laufende Aufnahmen Vorrang vor bereits offenen oder
  eingereihten Dialogen. Der Close-Pfad protokolliert Start und Anzahl
  wartender Aufnahmen, damit ein scheinbar eingefrorenes Flet-Fenster
  unterscheidbar wird. Zentrale Verifikation: `tests\verify_player_grid.py`
  (ALL PASS).

* **Suche bleibt nach Live-Start stabil:** Ein gestarteter Room löst keinen
  sofortigen Refresh-Burst mehr aus und bleibt dadurch in der aktuellen
  Suchansicht sichtbar. Die Liste wird weiterhin beim nächsten Tabwechsel,
  expliziten Reload oder regulären Auto-Refresh aktualisiert. Der konkrete
  Browser-Regressionstest prüft, dass nach `open-room` innerhalb des
  Startfensters kein `/api/rooms`-Request und kein Kartenverlust erfolgt.

* **Favoriten-Tab-Latenz behoben:** `favorites_live` und
  `favorites_offline` projizieren jetzt den zuletzt erfolgreichen lokalen
  Roomlist-Cache bzw. lokale Favoriten-Platzhalter, ohne bei Cache-Miss oder
  fehlenden Favoriten synchron den externen Feed oder Einzelraum-Lookups
  nachzuladen. Dadurch entfällt die beobachtete Tab-Latenz von etwa 14
  Sekunden. Abgesichert mit `pytest tests\roomcards -q` (54 passed) und
  `tests\verify_web_ui.py` (ALL PASS); der Regressionstest prüft zusätzlich
  Cache vorhanden/leer und verbietet externe Fetches.

* **Roomcards-Web-UI-Races und Player-Freeze-Pfade behoben:** Tab-Antworten
  werden geordnet, Hover-Previews sauber beendet, Vorschau-Tabs starten mit
  Ready-/Retry-/Fehlerpfad, Filter bleiben im Viewport und Activity-Updates
  werden zeitnah gerendert. Player-seitig wurden zusätzlich
  Minimierungs-Restore, Growing-File-EOF-Resume, lokale Aufnahme-/Playlist-
  Handoffs und der UI-Thread-sichere Quellen-Fallback abgesichert.
  Nachweis: `pytest tests\roomcards -q` (50 passed),
  `pytest tests\player -q` (143 passed), `tests\verify_web_ui.py`,
  `tests\verify_player_grid.py` und `tests\run_headless_checks.ps1` mit allen
  vier Checkpoints PASS. Echte Flet-/MPV-/Live-Stream- und manuelle
  Abnahmen der vergrößerten Roomcards bleiben offen.

* **Player-Freeze-Ursachen systematisch erfasst:** Bestätigt wurden die Seek-/Snapshot-Überschreibung, eine zu großzügige Stall-Erkennung trotz stagnierender Position, ein optimistischer Reconnect-Status nach fehlgeschlagenem `play()` sowie ein synchroner Reload-Fallback ohne anschließendes `play()`. Die Roomcards-`/preview-tab`-Route fordert maximale Qualität und bleibt als indirekter Bandbreiten-/Ressourcenfaktor getrennt von direkten Player-State-Fehlern.
* **Strukturiertes Player-Laufzeitlogging ergänzt:** `logs/player.log` protokolliert Stall-Übergänge, Seek-Snapshot-Unterdrückung, `video.play()`-Fehler, Reconnect-Auflösung und Reload-Fallbacks mit Zeitstempel, Player-ID, Label und Position; vollständige Stream-URLs werden nicht geloggt. Verifiziert mit einer echten Logzeile, 27 gezielten Tests und allen vier Headless-Checkpoints. Die reale Flet-/Live-Stream-Korrelation bleibt offen.
* **Minimieren/Reconnect dauerhaft abgesichert:** Der Regressionstest startet einen echten `StreamReconnectManager`-Task mit blockierter Resolver-Systemgrenze, minimiert das Fenster und prüft Task-Abbruch, Statuszustand und unterdrückten Stream-Status-Refresh. Der vorhandene Wiederherstellungstest prüft die Fortsetzung minimierter Player. `.\.venv\Scripts\python.exe -m pytest tests\player\test_window_minimize_throttle.py -q` (4 passed). Echte Flet-/Live-Stream-Abnahme bleibt offen.
* **Live-Sprung setzt die Aufnahme-Wiedergabe fort:** Nach dem Seek ans aktuelle Dateiende wird ein nicht manuell pausierter Player wieder gestartet; Fehler beim Seek/Fortsetzen werden protokolliert und nicht als erfolgreicher Sprung gemeldet. Die Regression wurde zunächst rot reproduziert und besteht jetzt mit den Live-/Growing-Recording-Tests (10 passed). Eine echte Flet-/Live-Stream-Abnahme bleibt offen.

## 2026-11-06

* **Projektregeln und Dokumentrollen vereinheitlicht:** `AGENTS.md` ist jetzt
  ein kurzer Einstieg; agentenübergreifende Regeln bleiben in
  `.agents/rules/playergrid_core_rules.md`, während `CLAUDE.md` die technische
  Projekt- und Befehlsreferenz enthält. `.agents/README.md` verlinkt die
  Zuständigkeiten.
* **Offene Arbeit neu priorisiert:** `TODO.md` und `UMSETZUNGSPLAN.md` ordnen
  Verifikations-, Laufzeit- und Wartbarkeitsthemen nach Dringlichkeit und
  enthalten Abnahmekriterien für die Review-Befunde.
* **Reaktivitäts- und Zustandsdokumentation abgeglichen:** Der historische
  Push-Migrationsplan trennt umgesetzte Mechanismen von offenen Abnahmen;
  `src/README.md` beschreibt die getrennten Player-, Stream- und
  Downloadzustände. Am Produktcode wurde dabei nichts geändert.
* **Verifikation:** `git diff --check` und lokale Markdown-Linkprüfungen für die
  geänderten Dokumente bestanden. Keine Produkttests ausgeführt (nur
  Dokumentationsänderungen).

## 2026-10-27

* **Reload-/Reconnect-Race beim Schließen einer Playerkachel behoben:** Laufende Tasks werden beim Entfernen abgebrochen; manuelle Reloads derselben Kachel laufen nicht parallel und prüfen nach der Quellenauflösung erneut Entry- und Video-Identität. Der Regressionstest schließt die Kachel während verzögerter Auflösung und prüft, dass das Video gestoppt bleibt. Gezielte Prüfung: 32 Pytest-Fälle bestanden; `tests/verify_player_grid.py` meldet `ALL PASS`. Die manuelle Flet-/Live-Stream-Abnahme bleibt offen.
* **Reconnect bei Fensterminimierung abgesichert:** Wenn `pause_on_minimize` aktiv ist, pausieren auch die Statusprüfung und laufende Reload-/Reconnect-Tasks; dadurch wird das absichtliche Pausieren nicht mehr als Stream-Ausfall gewertet. Beim Wiederherstellen werden die pausierten Player fortgesetzt. Die Anforderung und der Umsetzungsplan wurden entsprechend präzisiert; echte Fenster-/Live-Stream-Abnahme bleibt offen.
* **Lifecycle-Dokumentation korrigiert:** FA-PL-12b hält fest, dass die Keep/Delete-Abfrage nach einem terminalen Stream-Ausfall bei Auto-Aufnahmen erst beim Schließen der Playerkachel erscheint. FA-PL-24 trennt Recorder-Prozessende und lokales Wiedergabe-EOF von der weiterhin aktiven, begrenzten Remote-Stream-Statusprüfung; ein HLS-`ENDLIST`-Pfad ist im aktiven Code nicht belegt.
* **Live-Reconnect bei beendetem Stream abgesichert:** Der Reconnect-Pfad ließ eine Kachel nach dem Offline-Befund auf der abgelaufenen Remote-Playlist, obwohl die zugehörige Aufnahme vorhanden war. Bei verfügbarer Haupt- oder Part-Datei wird die Wiedergabe jetzt auf die lokale Aufnahme umgeschaltet und – sofern die Dauer lesbar ist – an der bisherigen Position fortgesetzt; ohne Datei wird der Remote-Player beendet. `logs/dl_cb_20261027_044031.log` belegt wiederholte HLS-`403`-Antworten, danach „Room is currently offline“ und eine Aufnahme bis 02:52. Die gezielten Reconnect-Manager-Tests bestehen (6 passed); die manuelle Live-Abnahme steht aus.
* **Roomcards-Bildaktualisierung korrigiert:** Relative `/riv/...`-Thumbnails werden gegen den Chaturbate-Bildhost aufgelöst; „Bilder aktualisieren“ behält Host und Pfad der Bildquelle bei statt Anfragen an `localhost:8001` zu erzeugen. Asset-Version auf `20261027_3` erhöht. Der Regressionstest ist ergänzt; Browserlauf und Live-CDN-Abnahme stehen noch aus.
* **Roomcards-Video-Previews beschleunigt:** `/preview-video` sucht den Raum zuerst in der bereits geladenen Roomlist, statt bei jedem Hover erneut die externe Roomlist-API (20-s-Timeout) abzufragen. Der HLS-Variantenabruf ist auf 1,5 s begrenzt und fällt bei langsamer Playlist auf die Master-URL zurück. Gezielte Prüfungen: `.\.venv\Scripts\python.exe -m pytest tests\roomcards\test_rcw4_web_api_preview.py -q` (13 passed) und `.\.venv\Scripts\python.exe -m pytest tests\roomcards\test_web_api.py -q` (12 passed); echte CDN-/Live-Preview-Abnahme bleibt offen.
* **Grid und Roomcards-Web-UI an Mockups angeglichen:**
  * Playerkarten-Overlays und Steuerelemente bleiben sichtbar; die Spaltenauswahl bietet im Menü nun 1–8 Spalten.
  * Das Downloadpanel zeigt aktive Downloads kompakter, passt seine Höhe an die sichtbaren Zeilen an und benennt den Abschlusstab in „Fertig“ um.
  * Roomcards-Suche, Filter, Schnell-Tags und Tabs sind kompakter angeordnet; die Filter bleiben direkt erreichbar.
  * **Nachbesserung:** Desktop-Kopfzeile auf Mockup-Höhe mit Branding-Pille, 10-px-Gridabständen und abgerundeten Karten; Web-UI mit dunklerer Mockup-Grundfarbe und einklappbaren Zusatzfiltern, ohne Filterfunktionen zu entfernen. „Bilder aktualisieren“ ist nun eine kontrastreiche eigene Schaltfläche im Menüband; bei schmalen Fenstern umbrechen die Controls statt zu schrumpfen.
  * **Noch offen:** Der neue Browser-Layouttest und die Syntax-/Headless-Checks sind ergänzt bzw. gelaufen; der echte Chromium-Lauf und ein Desktop-Laufzeitscreenshot wurden in diesem Schritt nicht ausgeführt. Mockup-Sichtabnahme bleibt offen.
  * **Verifikation am 27.10.2026:** `.\.venv\Scripts\python.exe tests\verify_player_grid.py` (ALL PASS), `.\.venv\Scripts\python.exe tests\verify_web_ui.py` (Playwright: ALL PASS), `.\.venv\Scripts\python.exe tests\check_flet_api.py` (59 Symbole OK), `.\.venv\Scripts\python.exe -m pytest tests\test_phase2_3_playback_ui.py -k single_audio_hover_debounce_rapid_events -q` (1 passed), `.\.venv\Scripts\python.exe -m py_compile src\player\player_grid.py src\player\player_download_mixin.py src\player\player_sources_mixin.py src\ui\player_card_builder.py src\ui\download_panel_builder.py src\ui\player_window_mixin.py` und `git diff --check` bestanden. Keine manuelle Desktop-Screenshot-Prüfung.
  * **Offen:** Der vorherige kanonische Lauf war wegen einer Hover-Audio-Assertion nicht vollständig grün. Der synchrone Test erwartet sofortiges Muten, während der Debounce-Test die Verzögerung erwartet; der unveränderte HEAD-Code zeigt denselben sofortigen Zustand. Der kanonische Lauf wurde nach den UI-Änderungen nicht erneut ausgeführt.
* **Dokumentation konsolidiert:** Doppelte Governance-, Status- und Sammelplandokumente aus `docs/active/` ins Archiv verschoben. Anforderungen, Umsetzung, Kurzstatus, Changelog und Verifikationsprozess haben nun jeweils eine klar benannte Quelle. Projektregeln und Navigationsseiten wurden an diese Quellen angepasst.
* **Koordinator-Ablauf verbindlich gemacht:** Der Koordinator ist der einzige Kommunikationskanal. Dispatch, Pflicht-Handoffs, Red-before-Green, unabhängige Verifikation, Auditor-Gate und Dokumentationsabgleich dürfen nicht umgangen werden; Testumfang und Mock-Einsatz bleiben proportional und begründet.

## 2026-10-22

* **Avidemux-Style Trimmer überarbeitet (`b6ab10a`):** Vertikales 980-px-Dialoglayout mit 960-px-Vorschau und Timeline, nativen Transport-Controls und A/B-Marken. Der Verlauf unterstützt Undo; Redo ist nicht implementiert.

## 2026-10-21

* **UI-, Trimmer- & Grid-Enhancement (Phasen 1 bis 6; mit offenen Restpunkten):**
  * **Phase 1 (Freeze- & Lag-Blocker):** Permanente Fehlerkennung (`"Es werden nur 1080p und 2K unterstützt"`) bricht Jobs sofort ab, exponentieller Backoff (>=5s) bei temporären Fehlern, stabiles selektives Kachel-Entfernen ohne Grid-Flush (`b4ebff5`).
  * **Phase 2 & Phase 3 (Audio, Playback & Grid):** MPV `video-sync: audio` & 16MiB Demuxer, 70ms Hover-Debounce für Single-Audio, `self.entries`-Referenzfix für Audio-Solo, `video.update()` bei Tempowechsel und 26px Kachel-Buttons (`a25a2c4`). Das sichtbare Spaltenmenü wurde am 27.10. auf 1–8 erweitert; das Grid-Seitenverhältnis ist weiterhin fest auf 16:9 gesetzt, nicht dynamisch.
  * **Phase 4 (Avidemux-Style Video-Trimmer):** Dual-Schnitt-Aktionen (Sofort-Clip & Schnittliste), In/Out [A]/[B] mit Live-Timecode, Undo-Stack (`cut_history`) und Avidemux-Farbbalken (Grün/Rot). Der aktuelle Dialog ist 980px breit, Vorschau und Timeline 960px; Redo ist nicht implementiert (`b6ab10a`).
  * **Phase 5 (LIVE-Anzeige):** Dynamischer LIVE-Badge (`[● LIVE]` bei <3s Versatz, `[○ -MM:SS]` bei Zurückspulen), Klick-Seek ans Live-Ende via `_jump_player_to_live()` und Cleanup der Heartbeat-Datei beim Schließen (`474b839`). Der DVR-Handoff/Segment-Cache ist nicht in den Playback-Flow integriert; `dvr_handoff.py` bleibt Reserve.
  * **Phase 6 (E2E-Reaktivierung):** Playwright E2E-Suite (`tests/e2e/test_open_room_and_preview.py`) aus Archiv reaktiviert, verifiziert und ins Test-Portfolio eingebunden (`0df74a8`).
* **Strikte Trennung von Plan – Umsetzung – Test (PlayerGrid Quality Gates):**
  * Etablierung des 3-Rollen-Modells zur Unterbindung von „Mock-Theater“ und Scheintests:
    * `implementation-planner`: Reiner Software-Architekt (Pläne & Spezifikation, kein Code).
    * `code-developer`: Reine Code-Implementierung unter `src/` (striktes Verbot, Testdateien unter `tests/` zu bearbeiten).
    * `test-specialist`: Unabhängige Qualitätssicherung unter `tests/` (Anti-Mock-Pflicht, reale Controls & Prozesse, kein Zugriff auf `src/`).
  * Aktualisierung des zentralen Leitfadens [`docs/active/RUNBOOK_REVIEW_AND_TESTING.md`](RUNBOOK_REVIEW_AND_TESTING.md) und der Skills in `.agents/skills/`.
* **Fahrplan zur Stabilisierung & UI-Polishing verankert:**
  * Konsolidierung aller Logs, Screenshots und Chat-Meldungen in einem damaligen Sammelplan; der historische Plan liegt inzwischen unter [`docs/archive/20261027_documentation_cleanup/ui_trimmer_and_grid_enhancement_plan.md`](../archive/20261027_documentation_cleanup/ui_trimmer_and_grid_enhancement_plan.md).
  * Der damalige Fahrplan bündelte Stabilität, Audio/Playback, UI/Grid, Trimmer, Live-Anzeige und Teststrategie; er liegt inzwischen im Archiv. Aktuelle offene Punkte stehen in `TODO.md`.
* **Architektur-Analyse & Inspirationen:**
  * Erstellung einer nicht beschlossenen Feature- und Architektur-Analyse aus `gridplayer`; der Ideenkatalog liegt historisch unter [`docs/archive/20261027_documentation_cleanup/gridplayer_inspirations.md`](../archive/20261027_documentation_cleanup/gridplayer_inspirations.md).

---

## 2026-10-20

* **Codebasis-Modularisierungsplan:**
  * Neuer Entflechtungsplan [`docs/architecture/SRC_MODULARIZATION_PLAN.md`](../architecture/SRC_MODULARIZATION_PLAN.md) zur Zerlegung der beiden verbliebenen Monolithen `player_download_mixin.py` und `player_render_mixin.py`.
* **Dokumentations-Konsolidierung:**
  * Bereinigung und Verkleinerung der damaligen Kern-Spezifikationen ([`FUNKTIONALE_ANFORDERUNGEN.md`](FUNKTIONALE_ANFORDERUNGEN.md) sowie der inzwischen archivierten [`KRITISCHE_DATEIEN_UND_FUNKTIONEN.md`](../archive/20261027_documentation_cleanup/KRITISCHE_DATEIEN_UND_FUNKTIONEN.md)).
  * Anlage standardisierter Index-Dateien für alle Unterverzeichnisse (`docs/architecture/`, `docs/guides/`, `docs/mockups/`, `docs/reference/`).
  * Archivierung ungenutzter Skripte nach `alt/unused_src_20261020/`.

---

## 2026-10-17

* **UI-Modernisierung Desktop & Roomcards Web-UI Master:**
  * Kompaktes Spaltenmenü Option C (`[ ⊞ 2 Spalten ▾ ]`, spart ~120px Breite im Header).
  * Download-Panel im modernen Kachelstil (`#162032` / `#26354A`) mit integrierten Pill-Tabs `[Aktiv (X)]` und `[Behalten (Y)]` in der Kopfzeile; redundanter Reiter „Gelöscht“ entfernt.
  * PiP-Videotrimmer mit 3 Einstiegspunkten (`Datei`, Kachelmenü `⋮`, Schere `✂` im Downloadpanel), Mini-Controls und 1-Klick Buttons `[ ⏱ Als Start setzen ]` / `[ ⏱ Als Ende setzen ]`.
  * Strikte native 16:9-Geometrie (`child_aspect_ratio = 16 / 9`) gegen Bildverzerrungen.
  * Audio-Fokus Smaragd-Glow (`#10B981`) und weiche Kachel-Gradienten.
  * Roomcards Web-UI Gesamtreform: 180px-Kompaktraster, freie Vorschau, Stream-On Uptime-Badge (`⏱ 14m`) und aktive Tag-Filterleiste mit `[×]`.
* **Performance & Engine-Härtung (MPV & Edge-HLS):**
  * MPV-Hardwarebeschleunigung auf `hwdec="auto-safe"` (Direct3D 11 / DXVA2) für minimale CPU-Last bei Multi-Streams.
  * Demuxer-Puffer auf 4s / 8MiB verdoppelt (verhindert Mikroruckler bei 1080p60).
  * In-Memory Edge-HLS Cache (`_EDGE_HLS_CACHE`, 10s TTL) gegen redundante Playlist-Anfragen.
* **Stream-Health-Indikator & Push-Watchdog:**
  * Visueller Status-Punkt im Kachel-Header: 🟢 Stabil, 🟡 Pufferung (1–8s), 🔴 Stall/Offline ($\ge$ 8s mit 1-Klick Reload), ⚪ Pausiert.
  * Rein eventbasierte Synchronisation (`_sync_player_stream_health`) ohne separaten Polling-Thread; neue Testsuite `test_stream_health_indicator.py`.

---

## 2026-10-16

* **Ressourcen-Sparmodus bei Fensterminimierung:**
  * Automatisches Pausieren aller aktiven Videoplayer bei Fensterminimierung (`minimized_paused = True`) zur Schonung von CPU, GPU und Bandbreite.
  * Downloads & Aufnahmen laufen im Hintergrund ungedrosselt mit voller Geschwindigkeit weiter; automatische Fortsetzung beim Wiederherstellen.
  * **Nachträgliche Korrektur (27.10.):** Die weiterlaufende Statusüberwachung konnte minimierte Player fälschlich als unterbrochen behandeln. Reconnects werden bei aktivierter Pause-on-Minimize nun ebenfalls ausgesetzt; siehe Abschnitt 27.10.
* **Neue Testbereiche & Test-Härtung:**
  * Integrationstests für verlustfreien FFmpeg-Videoschnitt (`test_video_trim_integration.py`).
  * Multi-Stream Audio-Vertragstests (Mute-Integrität, synchrone Lautstärkeregelung, Audio Solo).
  * Reconnect-Chaos- und Netzwerkabbruch-Simulationen.
* **AV-Sync & EOF-Overlay-Entkopplung:**
  * FFmpeg HLS-Sync mit `-fflags +genpts+discardcorrupt` und `aresample`-Filter.
  * Wiedergabe läuft bei Stream-Offline im lokalen Puffer weiter bis zum echten Dateiende (EOF); kein blockierendes Overlay während Pufferwiedergabe.
* **Core-Mixin-Modularisierung (Pakete A bis E):**
  * Auslagerung von Monolithen in schlanke Spezialmodule: `download_panel_builder.py`, `growing_file_manager.py`, `hls_stream_resolver.py`, `download_process_launcher.py` und `stream_reconnect_manager.py`.
* **Kachel-Ergonomie & Feinschliff:**
  * Auslagerung des Kachelbaus in `player_card_builder.py` (Punkt 43).
  * Klick auf Videokachel für sofortiges Play/Pause.
  * Bidirektionale Temporegelung (`+`/`-`, Hotkeys `[`/`]`) und 1-Klick Presets (`0.5x` bis `2.0x`).
  * Explorer-Button mit nativer Dateiselektion (`explorer /select, <Pfad>`).
  * Beseitigung von Hover-Flackern durch 350ms Entprellung.
* **Roomcards Web-UI:**
  * Favoriten-Thumbnails werden gecacht (`roomcard_favorite_thumbnails`), sodass Offline-Streamer sichtbar bleiben.
  * Bereinigung redundanter HD-Sortierungen und Hype-Metadaten.
* **Resilienz-Audit & Architektur-Absicherung:**
  * Win32 Job Object Wrapper (`spawn_supervised_process`) für 100% aller Subprozesse.
  * Reentrantes Lock (`_download_state_lock`) und non-blocking Guard gegen Listen-Kollisionen.
  * Beseitigung von UI-Freezes durch asynchrone Dateilöschungen (`_unlink_path_with_retries_async`).

---

## 2026-10-15

* **Stream-Ende Lifecycle & Crash-Beseitigung:**
  * Einführung von `_safe_video_stop(video)` ohne natives `video.stop()`, um Flutter/media_kit Null-Assertion-Abstürze zu unterbinden.
  * FIFO-Queue `_pending_dialogs` verhindert Deadlocks bei mehreren modalen Dialogen.
* **Differenzierte Status-Klassifizierung & Fast-Exit:**
  * Präzise Erkennung: `offline`, `away`, `private`, `password`, `ended` und `interrupted`.
  * Sofortiger Abbruch bei endgültigen Fehlern statt sinnloser 35s-Retry-Zyklen.
* **HLS-Download mit UI-Drosselung:**
  * Asynchroner Worker `hls_download.py` mit UI-Throttling (reduziert CPU- und Render-Last).
  * Fragmentiertes MP4 (`+frag_keyframe+empty_moov`) und Erhalt verdächtiger Dateien als `.suspect.mp4`.
* **GUI-Freezeschutz & Code-Hygiene:**
  * Archivierung historischer und ungenutzter Stubs nach `alt/unused_src_20261015/`.
  * Entlastung der periodischen Refresh-Schleife.
