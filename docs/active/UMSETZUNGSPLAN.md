# Umsetzungsplan PlayerGrid

> **Wie benutzen:** Haken setzen, sobald ein Punkt erledigt **und** nachgewiesen ist. Jeder Schritt verweist auf seine Anforderungen in [FUNKTIONALE_ANFORDERUNGEN.md](FUNKTIONALE_ANFORDERUNGEN.md).

**Stand:** 2026-11-09 · **Historischer Arbeitsbranch:** `fix/grid-und-prozesse-20261008` (nicht mehr aktiv; aktueller Branch siehe Git-Status)

## Fortschritt

| Schritt | Thema | Problem | Aufwand | Anforderungen | Status |
| ------: | ----- | ------- | ------- | ------------- | :----: |
| [0](#schritt-0) | Vorbereitung | – | niedrig | – | ☑ Erledigt |
| [1](#schritt-1) | Grid-Karten & Schließverhalten | P2 | mittel | FA-PL-04/05/06/17/26, FA-DL-15 | ◐ Keep/Delete-Close-Async-Pfad automatisiert bestätigt; manuelle Fensterabnahme offen |
| [2](#schritt-2) | Doppelte Recorder | P4 | mittel | FA-DL-08 | ◐ Automatisch geprüft; Task-Manager-Abnahme offen |
| [3](#schritt-3) | Prozess-Ende & Metadaten | P1 | mittel | FA-DL-09, FA-DL-18b | ◐ Automatisch geprüft; Prozess-/Dateiabnahme offen |
| [4](#schritt-4) | Downloadpanel: Refresh & Soll-Layout | P3 | niedrig | FA-DL-07/25 | ◐ Refresh-Abnahme und FA-DL-25-Layoutlücke offen |
| [5](#schritt-5) | Warteschlange entfernen | P7 | niedrig | FA-DL-11, FA-DL-23 | ☑ Erledigt & verifiziert |
| [6](#schritt-6) | Web-UI | P5, P6 | niedrig | FA-RC-18/21/27 | ☑ Erledigt & verifiziert |
| [7](#schritt-7) | Testqualität & P10-Fix | T1–T9, P10 | mittel | FA-QS-11, FA-PL-27 | ◐ Fokus-Tests teilweise offen |
| [8](#schritt-8) | Abschluss & Manuelle Abnahme | – | mittel | FA-QS-08/12 | ◐ Headless grün; reale Fenster-/Systemabnahmen offen |
| [9](#schritt-9) | Tastenkürzel & Lautstärke | – | niedrig | FA-TK-03/04/05, FA-PL-25 | ☑ Erledigt & verifiziert |
| [10](#schritt-10) | Stream-Unterbrechung, Reconnect & Auflösung | P1 | mittel | FA-PL-24, FA-PL-12b/12c, FA-DL-24 | ◐ Freeze-/Reconnect-Fixes automatisch geprüft; echte Fensterabnahme offen |
| [11](#schritt-11) | Ereignisbasierte Web-UI Aktivität | – | mittel | FA-RC-25, FA-DL-12 (CLI) | ☑ Erledigt & verifiziert |
| [12](#schritt-12) | Packaging, Release & Clean-Windows | – | mittel | FA-QS-03/05/06/09 | ◐ Teilweise: FA-QS-03/09 offen |
| [RC/P](#offener-fehlerstrang-roomcards-web-ui-und-player-stabilität-2026-11-07) | Roomcards-Web-UI & Player-Stabilität | P1/P2 | hoch | FA-RC-33–38 | ◐ Automatisierte Befunde vorhanden; externe Kachelgrößen-/Live-Abnahme offen |
| [CR](#code-review-nacharbeiten-2026-11-06) | Code-Review-Nacharbeiten & Architektur | P1–P4 | gemischt | – | ◐ Nach Dringlichkeit geordnet; nicht umgesetzt |

**Reihenfolge:** Die Schrittnummern dokumentieren die Themenstruktur, nicht die aktuelle Dringlichkeit. Offene Arbeit ist im Abschnitt [Code-Review-Nacharbeiten](#code-review-nacharbeiten-2026-11-06) und in `docs/active/TODO.md` priorisiert. Bei Schritt 1 und 10 sowie beim Release-Schritt 12 sind reale Fenster-/Systemabnahmen offen; Headless-Ergebnisse gelten nicht als Ersatz.

## Spielregeln für jeden Schritt

- **Arbeitsmodus:** Direkte Bearbeitung ist Standard. Koordinator-Dispatches und
  Rollen-Handoffs werden nur verwendet, wenn der Nutzer oder eine
  aufgabenspezifische Regel koordinierte Arbeit verlangt. Dann gilt das
  Protokoll aus [`RUNBOOK_REVIEW_AND_TESTING.md`](RUNBOOK_REVIEW_AND_TESTING.md).
- **Verifikation:** Für Verhaltensänderungen passende Tests ergänzen oder
  ausführen; Red-before-Green ist bei reproduzierbaren Regressionen
  vorzuziehen. Mocks, Negativ- und Mutationsproben sowie manuelle UI-Prüfungen
  richten sich nach den betroffenen Grenzen und Risiken, nicht nach einer
  pauschalen Pflichtliste. Implementierung und noch offene Abnahme getrennt
  dokumentieren.
- **TODO-Abgleich:** Bei bearbeiteten offenen Punkten den relevanten Status
  gegen Soll-Anforderung, aktuellen Code und tatsächlich ausgeführte Tests
  bzw. Abnahmen prüfen. Nicht betroffene, bereits abgehakte Punkte werden
  nicht pauschal erneut auditiert.
- **Git und Archivierung:** Nicht direkt auf `main` committen. Funktionale
  Dateien nicht löschen; veralteten Produktivcode nach
  `alt/unused_src_<Datum>/` archivieren und Grund sowie Ersatz dokumentieren.

---

## Schritt 0

### Vorbereitung & Test-Audit-Basis

- [x] Branch `fix/grid-und-prozesse-20261008` anlegen (erledigt)
- [x] Test-Audit der Baseline durchführen (`verify_player_grid.py` & `pytest`)
- [x] `git diff` ansehen, Dateien den 6 Commits unten zuordnen

---

## Schritt 1

### P2 – Grid-Karten und Schließverhalten (mittel)

**Soll** (verbindlich, Nutzer 08.10.): Beim Klick auf das Schließen-X einer Karte rücken alle nachfolgenden Karten sequentiell nach links auf (Links-Shift), das Grid schrumpft dynamisch (`target_slots = max(1, current - 1)`), und die Karte verschwindet vollständig. Bei aktiver/beendeter Aufnahme erscheint verbindlich die Abfrage mit den Buttons **„Speichern“** und **„Löschen“**. Klick auf **„Löschen“** entfernt die `.mkv`-Videodatei und alle `.part*`-Segmente physisch von Datenträger.
**Anforderungen:** [FA-PL-04](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-04) · [FA-PL-05](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-05) · [FA-PL-06](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-06) · [FA-PL-17](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-17) · [FA-PL-26](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-26) · [FA-DL-15](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-15)

**Historische visuelle Beobachtungen:** Die früher referenzierten Screenshot-Dateien liegen nicht im Repository und sind daher kein reproduzierbarer Abnahmenachweis.

- Grid vor dem Schließen: 5 Karten sichtbar (2 Spalten), 6 geladen.
- Grid nach dem Schließen: fehlerhafte Zuordnung/Anzeige mit doppelten Videos trotz verbleibender Karten.
- Gleicher Stream in mehreren Playern: Overlay und sichtbarer Videoinhalt wichen voneinander ab.

**Hypothesen:**

- [x] (a) `_remove_entry_from_layout` ändert `entries` und `grid.controls` bei ungleicher Länge unterschiedlich
- [x] (b) Flet gleicht Karten mit festem `key` ohne `grid.update()` falsch ab
- [x] (c) Runtime-Restore (0,3 s) setzt die falsche Quelle
- [x] (d) `add_sources` lässt Duplikate zu

**Aufgaben:**

- [x] **Test-Audit:** Bestehende Tests in `verify_player_grid.py:5213-5275` (`_test_remove_source_swaps_last_card_into_gap`, `_test_remove_source_leaves_untouched_middle_entries_in_place`) auditieren: Sie fordern noch das veraltete Swap-Verhalten. Auf sequentiellen Links-Shift und Quellenzuordnung umstellen.
- [x] Red-Test: 6 Einträge, ungleiche Längen, Prüfung Karte → Quelle beim Schließen von Zwischenslots
- [x] Optional: kleines Flet-Skript (echtes Flet 0.85.3) zu Hypothese (b), nur manuell mit Fenster
- [x] Fix: Beim Schließen die konkrete Zielkarte aus `grid.controls` entfernen; `entries` behalten den sequentiellen Links-Shift und die Identität der übrigen Karten.
- [x] Fix: Duplikat-Schutz in `add_sources`
- [x] Fix: Dialog-Schaltflächen verbindlich auf „Speichern“ und „Löschen“ vereinheitlichen
- [x] Fix: „Löschen“ entfernt `.mkv` und alle `.part*` physisch von Datenträger
- [x] **DE-002 – Eintrag ohne Karte schließen:** `.\.venv\Scripts\python.exe -m pytest tests\test_phase1_resilience.py -k remove_source_entry_when_closing_none_card_entry -q` — **1 passed, 6 deselected**. Der erwartete Endzustand ist damit für den Regressionstest abgedeckt; kein zusätzlicher Fix nötig.

**Abnahme:**

- [x] Test rot → grün, Mutationsprobe bestanden
- [x] `verify_player_grid.py` ALL PASS, Remove-Tests (`:5213-5275`) grün
- [ ] **Manuell:** 6 Player laden, 2 schließen: Kartenzahl, Namen, Videos stimmen, Statuszeile = sichtbare Karten
- [ ] **Manuell:** „Löschen“ wählen, Datei ist im Ordner weg

**Nachtrag 2026-11-09 — Schließen nach „Speichern/Löschen“**

**Gemeldetes Symptom:** Nach der Speichern-/Löschen-Abfrage einer Kachel ließ sich der Player laut Nutzer nicht schließen, bis die Roomcards-Web-UI geschlossen wurde. Der konkrete Ablauf ist noch nicht im echten Flet-Fenster reproduziert.

Beim Schließen des Player-Fensters ruft `PlayerDialogsMixin._prompt_close_with_active_recordings()` für die Sammelaktionen `_keep_or_delete_pending_recording()` auf und plant unmittelbar danach `_schedule_close_continuation()`. Die Dateiaktion wird über `PlayerRecordingMixin._finish_recording_keep_action()` bei verfügbarem `page.run_task()` asynchron gestartet, aber nicht abgewartet. Der Einzelentscheidungs-Pfad in `_prompt_each_pending_recording()` startet ebenfalls die Aktion und zeigt sofort den nächsten Dialog bzw. plant nach der letzten Auswahl den Close-Fortschritt. Damit können Dateifreigabe/-löschung und Page-Teardown konkurrieren.

Die bisherigen grünen Tests belegen diesen Produktionspfad nicht:

- `tests/verify_player_grid.py::_make_instance()` setzt `page.run_task` auf einen `MagicMock`, der mit `Exception("no event loop in test")` fehlschlägt. Der Close-/Dialogtest läuft dadurch über den synchronen Fallback, nicht über das von Flet verwendete Scheduling.
- `tests/unit/test_recording_actions.py` prüft Dateiaktionen isoliert; `tests/unit/test_phase4_resilience.py` prüft die Dialogwarteschlange mit einer Mock-Page. `tests/player/test_reload_close_race.py` prüft eine separate Reload-Race, nicht den Keep/Delete-Close-Pfad oder das echte Flet-Fenster.

**Historischer Verifikationsstand 2026-11-06:**

- `.\.venv\Scripts\python.exe -m pytest tests\unit\test_recording_actions.py tests\unit\test_phase4_resilience.py tests\player\test_reload_close_race.py tests\test_duration_and_progress.py -q` → **50 passed**.
- `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py` → **RESULT ALL PASS**.

Diese Ergebnisse deckten den asynchronen Flet-Produktionspfad und den realen
Fensterabschluss nicht ab.

**Verifizierter Umsetzungsstand 2026-11-09:**

- Der Event-Loop-Red-Test reproduzierte die fehlerhafte Close-Reihenfolge und
  den Dispatcher-Status zunächst mit **4 failed, 37 passed**.
- Bestätigt ist jetzt: Laufende Aufnahmen finalisieren asynchron vor dem
  Teardown. Fehlt der Dispatcher oder schlägt er fehl, wird der Close sichtbar
  gestoppt; er darf nicht erfolgreich weiterlaufen.
- **Duplicate-Close-Nachweis:** Ein zweiter Close-Request während der
  asynchronen Finalisierung einer bereits bestätigten Aufnahme wird ignoriert.
  Es erfolgen genau **eine** Finalisierung und genau **ein** Teardown; weder
  Dateiaktion noch Fensterabschluss werden doppelt ausgelöst. Die sechs
  fokussierten Regressionfälle für diesen Ablauf bestanden.
- Die gezielten Nachläufe bestanden mit **41**, **30** und **3 passed**.
  Der kanonische Lauf
  `powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1`
  bestand am 09.11.2026 alle vier Checkpoints.
- **Direkter Negativnachweis:** Fehlt `output_file` oder die Aufnahmedatei,
  erscheint der bestehende deutsche Fehlertext. Der Fehlerpfad startet
  `_finish_closing_window` nicht und setzt den Shutdown-Zustand zurück.
  Bereits zuvor bestanden:
  `.\.venv\Scripts\python.exe -m pytest tests\player\test_active_recording_close_regression.py -q`
  (**5 passed**) sowie
  `.\.venv\Scripts\python.exe tests\verify_player_grid.py`
  (**ALL PASS**).
- Dies ist kein Ersatz für die reale Flet-/Fensterabnahme.
- **Unverändert offene externe Grenzen:** Der Nachweis ersetzt weder die
  Roomcards-Tab-Race-/Preview-Lifecycle-Abnahme noch die Prüfung echter
  Roomcard-Größe und Live-Media, Flet-/Live-Streams oder
  Clean-Windows-/DIST2-Abnahmen.

**Umsetzungsplan:**

- [x] Event-Loop-gestützten Red-Test mit tatsächlich geplantem `page.run_task`
  und verzögerter Dateiaktion ausführen; Fehler vor dem Fix reproduziert
  (**4 failed, 37 passed**).
- [x] Keep/Delete über einen nicht-blockierenden Async-Orchestrator
  sequenzieren: Finalisierung vor Folge-Dialog beziehungsweise Close.
- [x] Duplicate-Close während der asynchronen Finalisierung einer bestätigten
  Aufnahme abweisen; genau eine Finalisierung und einen Teardown in sechs
  fokussierten Regressionfällen belegen.
- [x] Fehlenden oder fehlschlagenden Dispatcher sichtbar melden und den
  Abschluss stoppen, statt einen erfolgreichen Close vorzutäuschen.
- [x] Gezielte Nachläufe (**41**, **30** und **3 passed**) sowie den
  kanonischen Vier-Checkpoint-Headless-Lauf ausführen.
- [ ] Im echten Flet-Fenster den Ablauf mit geschlossener Web-UI, geöffneter Web-UI ohne Aktion und geöffneter Web-UI nach einer Aktion prüfen; „Alle“/„Einzeln“ sowie „Speichern“/„Löschen“ getrennt abnehmen.
- [x] Dispatcher-Fehlerpfad mit fehlendem beziehungsweise fehlschlagendem
  `page.run_task` und verzögerter Dateiaktion prüfen: Der Fehler ist sichtbar
  und der Close wird gestoppt.

**Abgrenzung weiterer Symptome aus der Sitzung:**

- Der Flutter/Dart-Fehler „Null check operator used on a null value“ wurde nicht durch die Python-Tests reproduziert. Der Roomcards-Callback-Dispatcher in `src/ui/player_render_mixin.py` leitet Aktionen inzwischen über `page.run_task()` an den Flet-Loop weiter; ob das den konkreten Fehler beseitigt, ist im echten Fenster noch offen.
- `RuntimeError: Slider(...) Control must be added to the page first` entsteht beim Hinzufügen einer Quelle: `PlayerSourcesMixin._add_sources_sync()` ruft `_refresh_player_detail_entry()` vor `grid.controls.append(card)` auf. `_update_player_card_progress_ui()` versucht dabei `ctrl.update()`. Der Code fängt diese Ausnahme ab; ein Debugger mit Break-on-Raised kann trotzdem anhalten. Die Flet-0.85.3-Eigenschaft `ctrl.page` selbst wirft für ungemountete Controls denselben Fehler und ist deshalb kein sicherer Diagnose-Probe.
- `CancelledError` in `_download_refresh_loop()` bei `await asyncio.sleep(1)` ist bei Task-Abbruch während des Shutdowns erwartbar und allein kein Beleg für einen App-Fehler. Nur ein Abbruch außerhalb des Schließvorgangs ist weiter zu untersuchen.
- Die von Ollama generierten Logging-Injection-Änderungen wurden zurückgenommen; `inject_logs.py` und die Demo liegen in `alt/unused_src_20261106/`. Für die Reproduktion nur vorhandene strukturierte Logs und bei Bedarf gezielte Übergangslogs verwenden.
- Roomcards-Tab-Latenz, Filter bereits laufender Rooms, Live-Label, Vorschau-Wiedergabe und Download-Auflösung sind separate Fehlerstränge. Sie werden nicht als Ursache des Keep/Delete-Schließfehlers gewertet.

---

## Schritt 2

### P4 – Doppelte Recorder (mittel)

**Anforderung:** [FA-DL-08](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-08) – pro Raum genau ein Recorder.

**Visuelle Belege (Screenshots in `docs/img/`):**

- Historische Task-Manager-Beobachtung: 2 Hauptprozesse und 12 Recorder für nur 6 Räume.
- Historische Task-Manager-Beobachtung: 8 Vorschau- und 6 Aufnahme-Prozesse parallel.

**Hypothesen:**

- [x] (a) Auto-Aufnahme und manueller Start laufen unabhängig
- [x] (b) Nach dem Schließen wird dieselbe Quelle neu geladen und neu aufgenommen
- [x] (c) `_check_download_queue` startet Jobs doppelt

**Aufgaben:**

- [x] **Test-Audit:** Bestehende Recorder-Tests in `test_player_download_mixin.py` und `verify_player_grid.py` auf Duplikat-Erkennung und URL-Normalisierung prüfen.
- [x] `player_flow.log` pro Raum auf `download_job_registered` auswerten (Zeitachse)
- [x] Red-Test: derselbe Raum zweimal → nur ein Job
- [x] Fix: Duplikat-Schutz beim Start (`_find_active_download` mit normalisiertem Raum-Key)

**Abnahme:**

- [x] Test rot → grün, Mutationsprobe bestanden
- [ ] **Manuell:** 6 Räume aufnehmen, Task-Manager zeigt 6 Recorder und 6 ffmpeg

---

## Schritt 3

### P1 – Prozess-Ende und Metadaten (mittel)

**Anforderungen:** [FA-DL-09](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-09) · [FA-DL-18b](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-18b)

**Visuelle Belege (Screenshots in `docs/img/`):**

- Historische Task-Manager-Beobachtung: 7 ffmpeg-Aufnahmen liefen nach Beenden der App weiter (ca. 45 MBit/s Netzwerk).

**Aufgaben:**

- [x] **Test-Audit:** `tests/runtime/test_terminate_process_tree.py` auditieren: Windows-Encoding-Problem (`UnicodeDecodeError` in `tasklist`-Ausgabe unter Python 3.14) beheben und Robustheit stärken.
- [x] Beim App-Ende alle ffmpeg-, yt-dlp- und `--run-recorder`-Prozessbäume beenden (`_terminate_process_tree`)
- [x] Geordneter Ablauf: Erst sanftes Stoppen (`q` an ffmpeg / SIGTERM), nach 2–3 s Timeout harter Fallback (`taskkill /T /F`), um Dateiende und Puffer zu sichern
- [x] Vorher Warndialog bei aktiven Aufnahmen
- [x] Beim Beenden Metadaten festschreiben: `size_bytes`, Dauer (`ffprobe`), `ended_at`
- [x] Red-Test: Dummy-Prozessbaum wird vollständig beendet; Mutationsprobe

**Abnahme:**

- [x] `test_terminate_process_tree.py` grün (nur Windows, Dummy-Prozess, kein echtes ffmpeg)
- [ ] **Manuell:** App schließen, keine `ffmpeg.exe` und keine `--run-recorder`-Prozesse im Task-Manager
- [ ] **Manuell:** beendete Aufnahme lässt sich abspielen, Größe und Länge im Panel stimmen

---

## Schritt 4

### P3 – Downloadpanel: Refresh & Soll-Layout (niedrig)

**Anforderungen:** [FA-DL-07](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-07) · [FA-DL-25](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-25)

**Visuelle Belege (Screenshots in `docs/img/`):**

- Historische UI-Beobachtung: Statuszeile blieb bei „arabellaknight: Zu Live gesprungen“, Panel aktualisierte nicht mehr.

- [x] **Test-Audit:** UI-Refresh-Tests in `verify_player_grid.py` auf Loop-Stabilität und Exceptions auditieren.
- [x] Nach Schritt 1 und 2 neu prüfen, ohne zusätzlichen Code
- [x] Fehler im `_download_refresh_loop` sichtbar loggen, Aufrufe einzeln absichern, Test mit fehlerwerfendem Aufruf
- [ ] **Abnahme manuell:** Panel aktualisiert sich nach dem Schließen mehrerer Player weiter

#### Bestätigte Soll-Ist-Lücke zu FA-DL-25 (2026-11-25)

Der aktuelle Aufbau in `src/player/player_grid.py` setzt `download_tabs` in
die Kopfzeile; `download_tabs_row` ist leer und verborgen. Die aktive Auswahl
wird als umrandete Fläche statt als Unterstreichung dargestellt. Zudem blendet
`src/ui/download_panel_builder.py::DownloadPanelBuilder.build_download_rows()`
bei leeren Listen erklärende Platzhalter ein, obwohl FA-DL-25 sie ausschließt.
Die Aktivansicht entspricht nicht der spezifizierten Neun-Spalten-Struktur;
die Statusdarstellung ist keine grüne Statuspille mit Punkt; der Tab „Gelöscht“
ist verborgen. Die Höhenberechnung in
`src/ui/player_window_mixin.py::PlayerWindowMixin._update_download_panel_height()`
berücksichtigt keine separate Tab-Zeile. Die Referenzgrafik
`player_grid_final.png` ist im Repository nicht vorhanden; der Abgleich beruht
daher auf den textlichen Kriterien von FA-DL-25.

- [ ] Tabs in eine sichtbare, linksbündige Zeile unter der Kopfzeile setzen;
  aktive Auswahl unterstreichen.
- [ ] Aktivansicht und abgeschlossene Ansichten gemäß FA-DL-25 rendern;
  keine Leer-Platzhalter verwenden. Sichtbarkeit des Tabs „Gelöscht“ mit dem
  spezifizierten Verhalten abgleichen.
- [ ] Panelhöhe für Kopfzeile, Tab-Zeile, sichtbaren Fortschritt und
  Tabellenzeilen konsistent berechnen.
- [ ] Im echten Flet-Fenster bei leerer, aktiver und abgeschlossener Liste
  sowie schmalem Fenster abnehmen; `FA-DL-25` erst danach als erfüllt führen.

---

## Schritt 5

### P7 – Warteschlange entfernen (niedrig)

**Anforderungen:** [FA-DL-11](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-11) · [FA-DL-23](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-23)
**Entschieden (08.10.):** Downloads laufen unbegrenzt parallel.

- [x] **Test-Audit:** Alle Tests, die `MAX_CONCURRENT_DOWNLOADS = 3` oder Queue-Verzögerung annehmen, identifizieren und auf unbegrenztes paralleles Starten anpassen.
- [x] Restcode (`MAX_CONCURRENT_DOWNLOADS = 3`, `_check_download_queue`, Aufrufe) in `player_download_mixin.py` per Kommentar deaktivieren (gemäß Regel: nicht löschen)
- [x] Doku und Code synchronisieren (`RECENT_CHANGES.md` vom 26.09.)

---

## Schritt 6

### P5, P6 – Web-UI (niedrig)

**Anforderungen:** [FA-RC-18](FUNKTIONALE_ANFORDERUNGEN.md#fa-rc-18) · [FA-RC-21](FUNKTIONALE_ANFORDERUNGEN.md#fa-rc-21) · [FA-RC-27](FUNKTIONALE_ANFORDERUNGEN.md#fa-rc-27)

**Visuelle Belege (Screenshots in `docs/img/`):**

- Historische Web-UI-Beobachtung: 14 Aufrufe `POST /api/window-size` mit Status 400; rohes `<a href="/tag/asian/">` im Subject der Karte `succuba_`.

- [x] **Test-Audit:** `tests/roomcards/test_web_api.py`, `tests/roomcards/test_web_api_e2e.py` und `tests/verify_web_ui.py` prüfen.
- [x] P5: Debounce (300 ms) für `saveWindowSize` (`app.js:281, 295`), keine Anfrage unter 800 × 600 senden
- [x] P6: HTML im `subject` serverseitig bereinigen (`roomlist_client.py`)
- [x] Playwright-Test zählt Anfragen (keine 400) und prüft Text ohne `<a href`
- [x] Negativprobe: Breite 700 wird nicht gesendet

---

## Schritt 7

### Testqualität & Strukturelle Verifikationsmatrix (mittel)

**Anforderung:** [FA-QS-11](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-11)

### Strukturelle Fehlerklassen (aus `docs/archive/26_1510/VERIFICATION_MATRIX.md`)

| Klasse | Fehlerstruktur | Prüfung / Nachweis |
| --- | --- | --- |
| **A: Verdrahtung/Dispatch** | Element ruft keinen Handler oder falsche Argumente auf | Echtes Ereignis auslösen; Handler/Request/Callback mit Argumenten beobachten |
| **B: Zustandsübergang** | Handler läuft, aber lokaler Zustand/Anzeige schlägt fehl | Zustand vor/nach Erfolg und Fehler vergleichen; Endzustand prüfen |
| **C: Datenvertrag** | Daten werden falsch normalisiert oder vermischt | Kontrollierte Payloads; Ergebnisrelation und Typen exakt prüfen |
| **D: Asynchronität** | Veraltete/verzögerte Antworten überschreiben Nutzeraktion | Antworten vertauschen/verzögern; nur letzte gültige Aktion gewinnt |
| **E: Persistenz** | Einstellung/Löschung wird beim Neustart zurückgesetzt | Speichern → Neustart → Zustand erneut laden und vergleichen |
| **F: Darstellung** | Interne Funktion arbeitet, Anzeige ist falsch/unsicher | Text, Klassen, Tabs, Fehlermeldungen und HTML-Bereinigung prüfen |
| **G: Integration/Lifecycle** | Einzelteile isoliert ok, Prozess-/App-Ende scheitert | UI → API → Callback → Worker → Exitcode und Prozessbaum prüfen |

### Konkrete Testbefunde (T1–T9)

| ID | Befund | Aufgabe | Erledigt |
| -- | ------ | ------- | :------: |
| T1 | `refresh_downloads` wird gemockt und dann der Mock geprüft | echte Funktion prüfen oder Test archivieren | ☑ |
| T2 | `assert x is True or x == False` ist immer wahr | konkreten Sollwert prüfen | ☑ |
| T3 | Status 404 oder 400 gilt als bestanden | genauen Statuscode festlegen | ☑ |
| T4 | Remove-Tests nur mit gleich langen Listen | ungleiche Längen, Karte → Quelle | ☑ |
| T5 | Flet komplett gemockt | manuelle Gegenprobe einplanen | ☑ |
| T6 | `conftest.py` überspringt Tests still ohne Flask | nur nach echtem Import überspringen, Skips ausweisen | ☑ |
| T7 | Früher ohne Test: `show_controls`, Shortcuts, „Aufnahme behalten?“, Dauer-Retry | Shortcut-/Dialogtests sind teilweise vorhanden; fokussierter Dauer-Retry-Test und echte Flet-Abnahme für `show_controls` fehlen | ◐ |
| T8 | `RECENT_CHANGES.md` nennt 83 statt 105 Tests | Zahl aktualisieren | ☑ |
| T9 | Prozess-Test mit Dummy statt echtem ffmpeg | Mutationsprobe, echter Ablauf manuell | ☑ |

- [x] **DE-003 – Tautologische Tests:** Stichprobe der übrigen Testdateien auf Tautologien (`test_ui_improvements.py`, `verify_web_ui.py`); konkrete Zustandsübergänge und Endzustände statt bloßer Mock-Aufrufe prüfen, Flet nur an externen Grenzen mocken und sichtbares Verhalten bei Bedarf real verifizieren.

**Status:** Teilweise abgeschlossen. Die Tests für Shortcuts und Keep/Delete sind vorhanden; die vollständige T7-Abdeckung ist nicht belegt. Ein gezielter Dauer-Retry-Test fehlt, ebenso eine echte Fensterabnahme für die Player-Controls.

---

## Schritt 8

### Abschluss & Manuelle Abnahme-Checkliste

**Anforderungen:** [FA-QS-08](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-08) · [FA-QS-09](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-09) · [FA-QS-12](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-12)

- [x] **Headless Test-Suite:** Der aktuelle Lauf vom **07.11.2026, 05:48** über `powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1` meldet **546 passed** und alle vier Checkpoints bestanden. Die zusätzliche Source-Quality-Prüfung `.\.venv\Scripts\python.exe -m pytest tests\test_source_quality.py -q` meldet **4 passed**.
- [x] **Fokussierte Regressionstests:** FA-PL-12d begrenzt auf drei
  Dauer-Abfragen, zwei 1,5-s-Pausen und einen ffprobe-Fallback.
  FA-DL-28 prüft die 5-GiB-Grenze samt Warnung ohne Startabbruch; der
  fehlende-Datei- und Keep/Delete-Endzustand ist in den bestehenden
  Close-/Verifier-Regressionsfällen abgedeckt. Die sichtbare Flet-Abnahme
  bleibt davon getrennt offen.
- [ ] **Sichtbare UI-Abnahme:** Im echten Flet-Fenster Player-Hover-Controls inklusive `show_controls=False`, Fortschrittsbalken/Endzeit sowie Datei-/Aufnahme-Menüs und Verlaufseinträge prüfen (FA-PL-07/16/22).
- [x] **Testsuite-Modularisierung & Doku:** `tests/`-Ordner analog zu `src/` modularisiert, `tests/INDEX.md` + 4 Teilbereichs-READMEs erstellt, `src/README.md` um fehlende Runtime-Module ergänzt und `project_diagrams.svg` auf Stand 2026-10-08 aktualisiert.
- [ ] **Manuelle Gegenprobe auf der echten Maschine (~10–15 Min.):**
  - [ ] **1. P1 Prozess-Ende & keine Waisen (FA-DL-09):** 3 reale Aufnahmen starten → App schließen (X) → Im Windows Task-Manager prüfen: nach 5–10 s existieren keine verwaisten `ffmpeg.exe`-, `yt-dlp`- oder `--run-recorder`-Prozesse mehr → `ffprobe` auf erzeugte `.mkv`-Dateien ausführen (`duration`, `size_bytes > 0`, abspielbar).
  - [ ] **2. P2 Grid-Karten Aufrücken & Karten-Identität (FA-PL-04/05/26):** 6 unterschiedliche Streams ins Grid laden → 2 Player über X schließen → Sichtbares Grid enthält exakt 4 distinkte Player (keine Video-Duplikate, kein Video-Neustart der verbleibenden Karten) → Statuszeile stimmt exakt mit sichtbaren Karten überein → Bei Schließen mit Aufnahme „Löschen“ wählen: `.mkv` und `.part*` sind im Explorer physikalisch gelöscht.
  - [ ] **3. P4 Duplikat-Schutz für Recorder (FA-DL-08):** Recorder für Raum X starten → Erneut denselben Raum starten (manuell & auto) → Im Task-Manager existiert exakt ein Recorder- und ein ffmpeg-Prozess für Raum X.
  - [ ] **4. P10 Fortschrittsbalken-Initialisierung (FA-PL-27):** Player laden → Fortschrittsbalken beginnt initial bei 0% (nicht 100%) und folgt bei Dateiabspielung der relativen Zeit (`pos_ms / dur_ms`).
  - [ ] **5. P5 & P6 Web-UI & Fenstergröße (FA-RC-18/21/27):** Web-UI öffnen → Fenster schnell resizen → DevTools Network-Tab: keine Flut an POSTs (<5 pro Sekunde) und keine HTTP 400 Fehler → Streamer-Subjects und Beschreibungen enthalten keine rohen `<a href=` HTML-Tags.
  - [ ] **6. Ton & Mute:** Quelle mit Ton starten → Mute-Button auf Karte klicken (Ton stoppt) → Unmute (Ton kehrt zurück) → Lautstärkeregler ändern → Menü Datei „Alle stumm“.
  - [ ] **7. Playwright-Web-Test:** `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py` liefert `ALL PASS`.
- [x] Dokumentations- und Archivkonsolidierung im damaligen Umfang abgeschlossen (Stand 2026-10-08; diese historische Angabe beschreibt nicht die heutige Anzahl aktiver Dokumente).

---

## Schritt 9

### Tastenkürzel & Master-Lautstärke (niedrig)

**Anforderungen:** [FA-TK-03](FUNKTIONALE_ANFORDERUNGEN.md#fa-tk-03) · [FA-TK-04](FUNKTIONALE_ANFORDERUNGEN.md#fa-tk-04) · [FA-TK-05](FUNKTIONALE_ANFORDERUNGEN.md#fa-tk-05) · [FA-PL-25](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-25)

- [x] **FA-TK-03 (R-Shortcut):** Tastendruck `R` im Player öffnet nun standardmäßig die moderne Web-UI (`open_roomcards_web()`) anstelle des alten Flet-Dialogs.
- [x] **FA-TK-04 (Strg+W Schließen):** `Strg+W` schließt den aktuell gehoverten Player (`_hovered_entry`) bzw. den letzten Player bei keinem Hover über den regulären sicheren Schließpfad `remove_source(id)` inklusive Nachrücken und Speicher-/Löschabfrage.
- [x] **FA-TK-05 (Hover vs. Global Mute & Play/Pause):**
  - Taste `M`: Toggelt Stummschaltung des gehoverten Players; wenn kein Player gehovert ist, aller Player global.
  - `Umschalt+M`: Toggelt immer alle Player global stumm/laut.
  - Taste `Leertaste`: Toggelt Play/Pause des gehoverten Players; wenn kein Player gehovert ist, aller Player global.
  - `Umschalt+Leertaste`: Toggelt immer alle Player global.
- [x] **FA-PL-25 (Master-Lautstärke):** Master-Lautstärkeregler skaliert die Lautstärke aller Player proportional ($V_{\text{effective}} = \frac{V_{\text{player}} \cdot V_{\text{master}}}{100}$). Bei `master_volume = 0` werden alle Player stumm geschaltet; beim Wiederaufdrehen kehren alle Player zu ihrer skalierten Lautstärke zurück, ohne die individuellen Kartenslider zu überschreiben. `master_volume` ist persistent in `DEFAULT_APP_SETTINGS` und `normalize_app_settings()`.
- [x] **Verifikation:** `tests/player/test_keyboard_hover_controls.py` (5/5 PASS) und `tests/verify_player_grid.py` (ALL PASS).

---

## Schritt 10

### Stream-Unterbrechung, Reload/Reconnect & strikte Auflösungsprüfung (mittel)

**Anforderungen:** [FA-PL-24](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-24) · [FA-PL-12b](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-12b) · [FA-PL-12c](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-12c) · [FA-DL-24](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-24)
**Entschieden (08.10.):** Nur 2K (1440p) und 1080p werden unterstützt; kein Fallback auf sub-1080p.

- [x] **Strikte Prüfung in `src/runtime/dl_cb.py`:** Entfernen des `Min1080p`-Fallbacks; wenn weder 1440p noch 1080p verfügbar sind, schlägt der Start/Download mit der deutschen Fehlermeldung *„Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt.“* fehl.
- [ ] **Playback-Auflösungsprüfung:** Bei HLS-Mastern mit ausschließlich
  bekannten Unter-1080p-Varianten verhindert die Vorprüfung nun auch bei
  separatem Audio die Kachelerstellung. Roomcards zeigt bei erkanntem 720p
  eine Browser-Meldung und startet keinen Player. Bei gemischten Qualitätsstufen
  mit separatem Audio bleibt die adaptive Auswahl auf Nutzerentscheidung
  unverändert; unbekannte Auflösungen und Reload/Reconnect sind nicht
  vollständig abgesichert. `.\.venv\Scripts\python.exe -m pytest
  tests\player\test_hls_stream_resolver.py tests\ui\test_ui_improvements.py
  tests\player\test_reload_close_race.py`: **20 passed**;
  `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py`: **ALL PASS**.
  Reale Flet-/Live-Stream-Abnahme bleibt offen.
- [x] **DE-001 – Retry-Kaskaden:** Permanente Formatfehler beenden den Job ohne Retry; temporäre Fehler erhalten einen verzögerten, begrenzten Backoff (Start 5 s, maximal 5 Reconnects). Regressionen für permanente Fehler und verzögerten Retry stehen in `tests/test_phase1_resilience.py`.
- [x] **Reconnect ohne UI-Blockade:** Statusüberwachung nutzt Countdown und begrenzte asynchrone Tasks; permanente Zustände lösen keine erneute Retry-Schleife aus.
- [x] **DE-004 – Reload/Schließen-Race (27.10.):** Laufende manuelle Reloads und Stream-Reconnects werden beim Entfernen einer Playerkachel abgebrochen. Doppelte manuelle Reloads je Entry werden verhindert; nach der Quellenauflösung wird geprüft, ob Entry und Video-Control noch dieselben aktiven Objekte sind. Umsetzung in `src/ui/player_render_mixin.py`, `src/player/stream_reconnect_manager.py` und `src/player/player_sources_mixin.py`.
- [x] **Minimieren/Reconnect-Race (27.10.):** Bei aktivierter Pause-on-Minimize wird die Stream-Statusprüfung pausiert, laufende Reload-/Reconnect-Tasks werden abgebrochen und aktive Player werden markiert. Beim Wiederherstellen werden markierte Player fortgesetzt; ein abgebrochener, zuvor fälliger Reconnect kann danach erneut anlaufen. Umsetzung in `src/ui/player_window_mixin.py` und `src/player/player_state_mixin.py`.
- [x] **Restore-Fallback und Grid-Diagnose (09.11.):** Ein Fokusereignis
  nach Minimierung führt den Restore für markierte Player aus; manuell
  pausierte bleiben pausiert. Der Gegenbeispieltest simuliert ein fehlendes
  Restore-Ereignis, belegt aber nicht den Auslöser des realen Vorfalls.
  Fenster- und Player-Logs enthalten prozesslokale Grid-/Page-Kennungen,
  Refresh-Loops eine eigene ID und Start-/Endeereignisse; beobachtete
  Entry-Änderungen und Teilzeiten langsamer Zyklen sind korrelierbar.
  Pause-Bridge-Fehler werden mit Entry-Kontext protokolliert.
  Gezielte Regression: **31 passed**; kanonischer Lauf
  `powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1`:
  vier Checkpoints bestanden, **611 pytest passed**. Echte Flet-/Live-
  Abnahme und Grid-Ausfallursache bleiben offen.
- [x] **Regressionstest:** `tests/player/test_reload_close_race.py` prüft verzögerte Auflösung → doppelten Reload → Kachel schließen → Video bleibt gestoppt.
- [x] **Persistenter Regressionstest für Minimieren/Wiederherstellen:** `tests/player/test_window_minimize_throttle.py` prüft, dass Minimieren einen laufenden Reconnect abbricht, den Status-Refresh während der Minimierung unterdrückt und der Player-Wiedergabezustand korrekt pausiert wird. Die Wiederaufnahme zuvor pausierter Player wird ebenfalls dauerhaft geprüft.
- [x] **Gezielte Verifikation am 07.11.2026:** `.\.venv\Scripts\python.exe -m pytest tests\player\test_window_minimize_throttle.py -q` (4 passed).
- [x] **Systematische Freeze-Diagnose (07.11.):** Snapshot-/Seek-Race und Stall-Erkennung wurden reproduziert und behoben. Zusätzlich wurden zwei weitere Ursachen isoliert: Der Reconnect markierte einen Player nach fehlgeschlagenem `play()` fälschlich als `playing`; der synchrone Reload-Fallback setzte die Playlist ohne `play()`. Echte Flet-/Live-Stream-Abnahme bleibt offen.
- [x] **Überlappende Slider-Seeks (09.11.):** Red/Green-Regression reproduzierte, dass ein älterer Seek-Abschluss den Token des neuesten Auftrags löschen konnte. `_do_video_seek()` setzt den Zustand jetzt nur zurück, wenn sein Auftrags-Token noch aktuell ist; der Slider-Handler übergibt diesen Token explizit. Der gezielte Regressionstest bestand (**1 passed**), die vollständige Dauer-/Progress-Testdatei (**11 passed**), der kombinierte Seek-/Reconnect-/Source-Quality-Lauf (**28 passed**), und `tests\verify_player_grid.py` meldete **ALL PASS**. Echte Flet-/Live-Stream-Abnahme bleibt offen.
- [x] **Player-Laufzeitlogging (07.11.):** `logs/player.log` erfasst strukturiert `stall_started`, `stall_detected`, `stall_recovered`, `snapshot_skipped_during_seek`, `video_play_failed`, Reconnect-Auflösung sowie den synchronen Reload-Fallback. URLs werden nicht vollständig protokolliert.
- [x] **Unbeabsichtigtes gleichzeitiges Verschwinden von Playern (07.11.):** In der untersuchten Instanz lief PID 11428 weiter; für die beiden betroffenen Entries wurden wiederholte `snapshot_skipped_during_seek`-Ereignisse, aber kein `close_window_started`, `finish_closing` oder `stop_all` gefunden. Der Vorfall ist deshalb nicht als regulärer Grid-/Fensterabschluss belegt. Der Seek-Pfad besitzt nun einen 5-Sekunden-Watchdog, der einen nicht zurückkehrenden Flet-Seek sicher aus `is_seeking` löst und `seek_watchdog_reset` protokolliert. `stop_all`, `remove_source` und `_remove_source_after_snapshot` protokollieren zusätzlich die tatsächliche Auslösung mit Entry-Anzahl bzw. Entry-ID. Automatische Nachweise: `.\.venv\Scripts\python.exe -m pytest tests\player -q` (143 passed), `.\.venv\Scripts\python.exe -m pytest tests\test_duration_and_progress.py -q` (10 passed), `.\.venv\Scripts\python.exe tests\verify_player_grid.py` (ALL PASS), `.\.venv\Scripts\python.exe -m py_compile src\ui\player_render_mixin.py src\player\player_sources_mixin.py` und `git diff --check`.
- [ ] **Erneuter Grid-Ausfall (09.11., ca. 12:31, PID 65428):** Der Nutzer
  meldete ein leeres Grid mit anschließender Reload-Schleife und beendete den
  Prozess im Task-Manager. Die damalige Loganalyse dokumentierte 67
  `video_play_failed`-Ereignisse (TimeoutError), 1.361 `stall_started` und 14
  `snapshot_skipped_during_seek`; diese per-Player-Rohzeilen für PID 65428
  sind in den aktuell erhaltenen `player*.log`-/`player_flow*.log`-Dateien
  nicht mehr auffindbar und daher nicht erneut prüfbar. Die Nutzerhypothese,
  dass die Ausfälle mit dem Ende eines Streams und einer danach
  weiterlaufenden Live-Position/-Dauer zusammenhängen, ist mit den berichteten
  Timeouts/Stalls plausibel, aber nicht belegt.
  Erhaltene Gegenbelege/Confounder: `system_resilience.log` protokolliert
  zwischen 11:57 und 12:19 vier permanente Fehler „Requested format is not
  available“ für 1440p/1080p; die jeweiligen `dl_cb`-Logs belegen
  Formatverfügbarkeit, nicht einen Transportabbruch. `window_event.log`
  protokolliert eine Minimierung um 12:31:07 und keinen späteren Restore für
  diesen Prozess. Die ältere Growing-Playlist-Analyse zeigte außerdem, dass
  `_confirm_growing_playback()` bei fehlgeschlagenem `play()` `playing=False`
  setzt, aber nicht selbst das Grid leert.
  **Zusätzlicher vorhandener Logbeleg (24.11., anderer Lauf):** `logs/player.log`
  protokolliert für PID 8152 / Entry 6 (`rousse_elodie`) von 14:27:07 bis
  14:28:39 wiederholt `stall_started` mit unveränderter Position
  `875183 ms`, `delta_ms: 0`; `video_reports_playing` ist dabei wiederholt
  `true`. Ab 14:47:32 melden acht Entries gleichzeitig `delta_ms: 0`.
  `download_refresh_slow_cycle` dauert um 14:45:45 und 14:48:05 jeweils rund
  108–110 Sekunden, davon rund 93–94 Sekunden im Player-Snapshot. Um 14:49:03
  folgen `Session closed`-Fehler und das Ende des Refresh-Loops. Das belegt
  reale eingefrorene Positionswerte bei teils optimistischem Playerstatus und
  einen stark verzögerten Refresh, aber nicht, dass der Remote-Stream genau
  dort regulär endete. Die Logs erfassen außerdem nicht den sichtbaren
  Gesamtdauerwert des Sliders.
  **Nutzer-Reproduktion zu den Screenshots:** Nach 30–60 Sekunden Wiedergabe
  wurde die Netzwerkverbindung 1–2 Minuten getrennt. Bei einem Player im
  Fenster lief das Video ohne sichtbaren Freeze weiter, bis der Nutzer den
  Player manuell beendete. Das ist konsistent damit, dass dieser Einzelplayer
  die temporäre Unterbrechung über bereits empfangene/gepufferte Mediendaten
  überbrückte; es belegt weder ein reguläres Streamende noch das Verhalten nach
  Erschöpfung des Puffers oder bei mehreren gleichzeitigen Playern. Laut
  Nutzer entstanden die Screenshots während dieser Netzwerkunterbrechung;
  sie sind daher kein Freeze-nach-Streamende-Nachweis.
  **Konkrete Nutzerbeobachtung:** Bei Freezes betrifft es meist ein oder zwei
  Player mit besonders langer angezeigter Streamdauer. Nach Abriss und
  Reconnect springt die Positionsmarkierung auf 0, während die Gesamtdauer
  weiterläuft. Das passt zu einem konkreten Zustandsfehler: Im erfolgreichen
  Remote-Reconnect (`StreamReconnectManager`) sowie in den Reload-Pfaden
  (`PlayerRenderMixin`) wird `position_ms` auf 0 gesetzt, `duration_ms` aber
  nicht zurückgesetzt. `_snapshot_player_runtime_states()` behält bei
  Nicht-Growing-Quellen eine bereits bekannte positive Dauer bei, statt sie
  neu abzufragen. Damit können Position und Dauer aus verschiedenen
  Playlist-Zeitachsen stammen; die Fortschrittsanzeige wird inkonsistent.
  Das ist ein starker Codebefund, aber noch keine per-Entry-Korrelation:
  `player.log` protokolliert derzeit nicht den Dauerwert vor/nach dem Wechsel.
  Die Screenshots `docs/active/image*.png` zeigen wechselnde Live-Zeitangaben
  bis `12:35 / 13:10` während der vom Nutzer beschriebenen gepufferten
  Wiedergabe; sie zeigen nicht selbst den Reconnect-Zustandswechsel.
  **Umsetzung am 25.11.:** Remote-Reconnect und beide Player-Reload-Pfade
  setzen jetzt `position_ms` und `duration_ms` gemeinsam zurück; der
  StreamReconnectManager stößt außerdem das Playlist-Update vor `play()` an.
  Der Folgeaudit hat außerdem den doppelten Player-Detail-Refresh im
  Downloadzyklus beseitigt, automatische und manuelle Reconnect-Tasks pro
  Player gegenseitig gesperrt; ein fehlgeschlagener Dispatch gibt die Sperre
  frei und wird protokolliert. Der alternative Remove-Snapshot-Pfad bleibt
  vorerst erhalten: Der vorhandene Verifier prüft seine Snapshot-/Restore-
  Semantik, obwohl keine Produktiv-Aufrufstelle existiert. Gezielte Tests für
  Zeitachse, Task-Rennen, Refresh-Auslassung und Dispatch-Fehler sind ergänzt.
  Ausführung ist blockiert, weil
  `.venv/Scripts/python.exe` in dieser Arbeitsumgebung fehlt; daher sind die
  Änderungen noch nicht verifiziert.
  **Nächster Schritt:** Keine erneute Einzelplayer-Netztrennung. Die gezielten
  Regressionstests ausführen und nach erfolgreichem Lauf `position_ms` und
  `duration_ms` im neuen Medienzeitraum bestätigen. Die Mehrplayer-Stalls und
  100-s-Refreshzyklen vom 24.11. separat korrelieren; sie können den sichtbaren
  Grid-Ausfall verstärken, sind aber nicht derselbe nachgewiesene
  Zustandsfehler.
  Reguläres Remote-Ende (`offline`/`ENDLIST`) und Minimierung bleiben getrennte
  Faktoren.
- [x] **Diagnose-Logging erweitert (09.11.):** `video_play_failed` wird einem
  passenden Entry zugeordnet. `growing_playback_start_failed` erfasst
  Dateinamen (ohne vollständigen Pfad), Dateigröße und Playback-/Download-
  Zustand. `download_refresh_failed` und `download_refresh_session_destroyed`
  protokollieren Stage und Entry-IDs; Zyklen ab 2 s werden höchstens alle 30 s
  als `download_refresh_slow_cycle` gemeldet. „Letzte Aufnahmen laden“
  protokolliert Grid-Ersatzstart und -abschluss. Die neuen Ereignisse helfen
  beim nächsten Lauf, ändern aber keine Wiedergabelogik und belegen keine
  Ursache des bisherigen Ausfalls. Sechs gezielte Tests; der kombinierte Lauf
  `.\.venv\Scripts\python.exe -m pytest tests\player\test_player_diagnostic_logging.py tests\player\test_stream_lifecycle.py tests\player\test_growing_monitor.py -q` bestand mit **18 passed**.
- [ ] **Logging-Abnahme:** Einen echten Freeze mit Uhrzeit/Player-ID reproduzieren und `logs\player.log` zeitlich gegen sichtbaren Stillstand, Reconnect, Seek und Roomcards-Vorschau korrelieren. Danach die direkte Ursache von indirekter Vorschau-Ressourcenlast trennen.
- [x] **Gezielte Verifikation am 27.10.2026:** `.\.venv\Scripts\python.exe -m pytest tests\player\test_reload_close_race.py tests\player\test_stream_reconnect_manager.py tests\player\test_reconnect_resilience.py tests\player\test_stream_reconnect_nonblocking.py tests\player\test_window_minimize_throttle.py tests\test_phase1_resilience.py tests\test_source_quality.py -q` (35 passed); `.\.venv\Scripts\python.exe tests\verify_player_grid.py` (ALL PASS). Ergänzende Laufzeit-Selbstprüfung für Minimieren/Wiederherstellen: 3 Fälle bestanden. Der persistente Regressionstest wurde am 07.11.2026 nachgetragen; manuelle Flet-/Live-Stream-Abnahmen bleiben offen.
- [ ] **Manuell:** Reconnect eines echten Streams, Minimieren während eines Reconnects, Wiederherstellen sowie wiederholte Reload-Aktion und Kachelschließen während Quellenauflösung im echten Flet-Fenster prüfen; danach bestätigen, dass keine entfernte Kachel neu startet und das Grid/Statusfeld konsistent bleibt.
- [x] **Log-Befund (27.10.):** `logs/dl_cb_20261027_044031.log` zeigt wiederholte HLS-`403`-Antworten, danach „Room is currently offline“ und die Finalisierung einer Aufnahme bis 02:52. Das belegt den Remote-Ausfall, nicht allein den sichtbaren Flet-Playerzustand. Der Reconnect-Pfad wurde ergänzt, damit eine verfügbare Aufnahme lokal weiterläuft statt auf der alten Remote-Playlist stehenzubleiben; ein expliziter Player-Laufzeitlog zum Screenshot liegt nicht vor.
- [ ] **Manuelle Live-Abnahme:** Mit einer aktiven Auto-Aufnahme den Stream offline gehen lassen und prüfen, dass der Player auf die vorhandene lokale Aufnahme wechselt und bis EOF läuft; zusätzlich den Fall ohne lokale Datei prüfen.

---

## Schritt 11

### Ereignisbasierte Web-UI Aktivitäts-Synchronisation (mittel)

**Anforderungen:** [FA-RC-25](FUNKTIONALE_ANFORDERUNGEN.md#fa-rc-25)
**Entschieden (08.10.):** Ereignisbasiertes Dateischreiben nur bei Karten-Start/Ende mit App-PID statt permanenter 1s-Heartbeat-Schleife (`touch_main_app_heartbeat`).

- [x] **1. Ereignisbasiertes Schreiben in `src/player/player_sources_mixin.py` & `src/player/player_render_mixin.py`:**
  - Beim Hinzufügen einer Karte (`add_sources` / Slot geladen) wird der Raum-Key in `data/.active_players.json` (zusammen mit `os.getpid()`) atomar registriert (`_sync_active_players_file()`).
  - Beim Schließen einer Karte (`remove_source` / `_remove_entry_from_layout`) und beim Beenden (`stop_all`) wird der Raum-Key sofort atomar aus `data/.active_players.json` entfernt.
- [x] **2. Heartbeat-Schleife ablösen:**
  - Die 1-Sekunden-Pumpschleife `touch_main_app_heartbeat` in `src/player/player_download_mixin.py` (`_download_refresh_loop`) wurde vollständig stillgelegt.
- [x] **3. Web-API Lese-Logik in `src/roomcards/web_api.py`:**
  - `read_active_players()` liest `data/.active_players.json`.
  - Enthält die Datei eine `app_pid`, prüft die API via `psutil.pid_exists(app_pid)`, ob die Haupt-App noch läuft. Ist der Prozess beendet/abgestürzt, wird eine leere Liste aktiver Räume zurückgegeben.
  - Der Tab „Aktivität / Derzeit im Player“ und die Kartensuch-Filter synchronisieren sich direkt mit diesem Zustand; ein Badge `LIVE IM PLAYER` signalisiert den Status und verhindert Doppelstarts.
- [x] **4. Frühere Implementierungsverifikation:** `pytest tests/roomcards/test_active_players_event_sync.py` (2/2 PASS), `pytest tests/roomcards/` (39/39 PASS) und `tests/verify_web_ui.py` (13/13 PASS). Diese historischen Läufe belegen Schritt 11; die separate FA-RC-38-Abnahme ist unter Punkt 5 dokumentiert.
- [x] **5. Sichtbare Aktualisierung (FA-RC-38, 09.11.2026):** Der „Im Grid“-Watcher startet nach dem initialen Room-Load und verwendet dessen gerenderte Schlüssel als Vergleichsbasis; danach pollt er während der Tab-Auswahl alle 1,5 s. Eine Tab-Generationsnummer verhindert, dass ein überholter Load den Watcher aktiviert. Playwright prüft sichtbaren Start/Ende-Zustand innerhalb von 3 s, keinen Reload ohne Statusänderung und einen Player-Start während die initiale Room-Antwort aussteht. Beide Regressionen waren vor ihren jeweiligen Fixes rot. `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py` (23 Checks bestanden); Diff-Review: keine weiteren Befunde.

**Abgrenzung:** Schritt 11 und FA-RC-25 decken die ereignisbasierte
Aktivitätsdatenquelle und ihren App-PID-Crashschutz ab. FA-RC-38 ist durch den
separaten Browser-Test für den sichtbaren Tab-Endzustand automatisiert
abgenommen. Der Test ersetzt den PlayerGrid-Aktivitätszustand kontrolliert;
der gekoppelte Live-Lauf mit einer echten PlayerGrid-Instanz bleibt offen.

---

## Schritt 12

### Packaging, UI-Thread-Sicherheit & Clean-Windows Release (mittel)

**Anforderungen:** [FA-QS-05](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-05) · [FA-QS-06](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-06) · [FA-QS-09](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-09)

- [x] **1. UI-Thread Audit (`FA-QS-05`):**
  - Statische Code-Analyse aller UI-Event-Handler in `src/ui/` und `src/player/` auf synchrone blockierende Aufrufe (`.wait()`, `time.sleep()`, synchrone Subprozesse, synchrone HTTP-Requests).
  - Automatisierter Verifikationstest `tests/ui/test_nonblocking_ui_handlers.py`, der sicherstellt, dass keine blockierenden Primitiven im Flet-UI-Eventloop ausgeführt werden.
- [x] **2. Windows-Verpackung & Tool-Bündelung (`FA-QS-06`):**
  - PyInstaller-Build-Spezifikation (`PlayerGrid.spec`) und Asset-Pfade (`app_path`, `resource_path`) verifizieren und portabel gestalten.
  - Bündelung aller Laufzeit-Module (`flask`, `curl_cffi`, `pystray`, `PIL`, `flet`, `flet_video`) in `PlayerGrid.spec` und `build_player_exe.ps1` verankert.
  - Testabdeckung via `tests/runtime/test_bundled_tools.py`.
- [ ] **3. Release-Validierung DIST2 / DIST2B (`FA-QS-09`):**
  - **Immer ganz zum Schluss nach allen Features:**
  - Bereitstellung und Testen des isolierten `--run-dist2-selftest` Modus auf einer sauberen Windows-Umgebung ohne vorinstalliertes Python/Git.
  - Kriterien: EXE startet eigenständig, Web-UI öffnet im privaten Browserfenster, Stream lädt ins Grid, Download startet und beendet sauber ohne Waisen.

---

## Offener Fehlerstrang: Roomcards-Web-UI und Player-Stabilität (2026-11-07)

Dieser Fehlerstrang fasst die neuen Nutzerbeobachtungen und die anschließende
lesende Analyse zusammen. Die Player-Freeze-Diagnose ist in Schritt 10
separat dokumentiert; die echte Flet-/Live-Stream-Abnahme bleibt dort offen.
Für die Roomcards-Punkte wurden Produktions- und Testdateien geändert; der
automatisierte Nachweis ist abgeschlossen, die echte Kachelgrößen-/Live-Media-Abnahme
bleibt als Grenze offen.
Ein manueller Wechsel zwischen den vier Roomcards-Tabs war unauffällig; die
gezielte Browser-Reproduktion mit absichtlich verzögerten und vertauschten
Antworten ist inzwischen bestanden. Echte externe Abnahmen bleiben separat offen.

### Befundübersicht

| Bereich | Beobachtung / technische Eingrenzung | Status |
| --- | --- | :---: |
| Roomcards-Tabs | Die vier Tabs konnten durch verspätete Antworten einen älteren Zustand rendern; der manuelle Tab-Wechsel war unauffällig. | 🟡 Automatisierter Sequenzschutz/Abbruch verifiziert; externe Abnahme offen |
| Hover-Vorschau | Schnelles Überfahren konnte unnötige Streamer-/Prozesswechsel erzeugen. | 🟡 Automatisierter Cleanup/Single-Preview-Guard verifiziert; externe Abnahme offen |
| Vorschau im neuen Tab | Der native Tab hatte keinen sichtbaren Retry-/Ready-Fallback. | 🟡 Automatisierter `load()`/`play()`/Retry-/Fehlerpfad verifiziert; Live-Media-/Flet-Abnahme offen |
| Weitere Filter | Das Popup konnte aus dem Viewport ragen; Escape-/Outside-Click war nicht vollständig abgesichert. | ✅ Clamping und Schließverhalten verifiziert |
| Responsive Kacheln | Schmale Kacheln konnten den Aufnahmebutton abschneiden. | 🟡 Mindestbreite 286px/Umbruch automatisiert geprüft; echte Kachelgrößen-/Live-Media-/Fensterabnahme offen |
| Favoriten-Tab-Latenz | Cache-Miss und fehlende Favoriten lösten erneut externe Roomlist-/Einzelraum-Aufrufe aus; der Tab-Wechsel konnte dadurch etwa 14 Sekunden dauern. | ✅ lokale Projektion ohne externe Fetches; 54 Roomcards-Tests und Web-UI-Verifier bestanden |
| Filtersemantik | „Region/Ethnie“ ist eine heuristische Suche über mehrere Textfelder einschließlich Tags, kein kanonisches Ethnie-Datenfeld. | 🧭 Benennung und erwartete Trefferpräzision offen |
| Aufnahme-Aktion | **„Aufnahme“** öffnet den Room und startet den Playerpfad mit Auto-Aufnahme; es ist keine reine Vorschau-/Abspielen-Aktion. Ein separater, eindeutig beschrifteter Öffnen-/Abspielen-Pfad ist nicht sichtbar. | 🧭 Entscheidung offen |
| Aktivitäts-Tab | Die Anzeige blieb vom nächsten Laden/Refresh abhängig. | ✅ Activity-State-Watch und schneller Refresh verifiziert |
| Suche nach Live-Start | Der Start eines Rooms löste mehrere verzögerte Roomlist-Refreshes aus und entfernte die Karte sofort aus der aktuellen Suche. | ✅ Refresh-Burst entfernt; Aktualisierung bleibt bei Tabwechsel, Reload oder regulärem Auto-Refresh |
| Schließen bei aktiven Aufnahmen | Ein vorhandener Dialog konnte den Close-Entscheidungsdialog für laufende Aufnahmen in die Warteschlange verdrängen; dadurch wirkte das Fenster unbedienbar. | ✅ Close-Dialog priorisiert und Close-/Pending-Logging ergänzt; zentrale Verifikation bestanden |
| Player-Freezes | Reconnect und Spulen wurden headless nicht als sichtbarer Fehler reproduziert. Ein Logbefund zeigte jedoch dauerhaft verworfene Snapshots durch festhängendes `is_seeking`; der Cleanup ist jetzt abgesichert. Die echte Flet-/Live-Stream-Situation mit Reconnect, Seek, laufender Aufnahme und Kachel-Lifecycle ist weiterhin nicht abgenommen. | 🟡 Seek-Cleanup verifiziert; echte Abnahme offen |

### Geordnete Analyse- und Verifikationsaufgaben

- [ ] **RC/P-1 – Schnellen Tabwechsel extern abnehmen:** Antworten für die vier
  Tabs absichtlich unterschiedlich verzögern; aktiven Tab vor und nach jeder
  Antwort sowie die tatsächlich gerenderten Rooms protokollieren. Nur die
  letzte gültige Auswahl darf den sichtbaren Zustand verändern. Verifiziert
  mit absichtlich vertauschten Antworten und sichtbarem DOM-Endzustand.
- [ ] **RC/P-2 – Preview-Lifecycle extern abnehmen:** Hover-Churn, Cleanup,
  Preview-Start nach stabilem Hover, `mouseleave`-Abbruch und erneuter
  Vorschau-Start ohne Reload sind im echten Browser geprüft. Eine echte
  Live-Media-/Flet-Abnahme ist damit nicht ersetzt.
- [ ] **RC/P-3 – Server-/Browser-Race abgrenzen:** Für den neuen Tab den
  `PreviewStreamerGuard`, Stream-Start, HTTP-Status/Range-Header,
  fMP4-Initialisierung und erstes dekodierbares Frame getrennt nachweisen.
  Erst danach Client-Retry, serverseitige Koordination oder getrennte
  Preview-Streamer als Ursache/Maßnahme bewerten.
- [ ] **RC/P-4 – Filterpanel/Kachelgröße extern abnehmen:** Der Browserfall prüft den
  800px-Viewport, die 286px-Kachelmindestbreite, den sichtbaren
  Aufnahmebutton und das vollständig im Viewport liegende Filterpanel. Eine
  echte Fenster-/Desktop-Abnahme bleibt offen.
- [x] **RC/P-5 – Kachel-/Button-Soll festlegen:** Mindestbreite **286px**
  (130 % der bisherigen 220px-Basis), Spaltenverhalten und sichtbare
  Buttonbeschriftung festgelegt. „Aufnahme“
  fachlich gegen „Öffnen & aufnehmen“ bzw. einen getrennten Abspielpfad
  abgleichen; keine UI-Änderung ohne diese Entscheidung.
- [x] **RC/P-6 – Red-Tests erst nach bestätigter Ursache:** Für die
  reproduzierten Fehler einen fokussierten Test ergänzen: veraltete
  Tab-Antwort und Preview-Start ohne Reload. Filter-Viewport und responsive
  Buttondarstellung bleiben separat dokumentiert; die Player-Freeze-Abnahme
  bleibt mit Schritt 10 verbunden.
- [x] **RC/P-7 – Verifikation nach Umsetzung:** Gezielter Browserlauf,
  JavaScript-Syntaxprüfung, Python-Syntaxprüfung und `git diff --check`
  bestanden. Browser- und echte Flet-/Live-Stream-Grenzen sind getrennt
  dokumentiert.
- [ ] **RC/P-8 – Region-/Ethnie-Filter semantisch festlegen:** Entscheiden,
  ob die heuristische Suche über Textfelder und Tags als „Region/Ethnie“
  beschriftet bleibt oder enger/anders definiert werden soll. Bis dahin weder
  eine exakte Ethnie-Klassifikation noch präzise Treffer versprechen.

### Nachtrag 2026-11-07 — Umsetzung und Ursachen-Audit

- [ ] Roomcards-Web-UI extern abnehmen: Tab-Race, Hover-Churn, Vorschau-Tab,
  Activity-State, Filter-Clamping und responsive Kachel-/Button-Regeln sind
  automatisiert geprüft, aber nicht extern abgeschlossen.
- [x] Player-Stabilität: Seek-/Snapshot-Race, Stall-Erkennung,
  Reconnect-/Reload-Play-Vertrag, Minimierungs-Restore, Growing-File-EOF-
  Resume, lokale Aufnahme- und Playlist-Handoffs sowie UI-Thread-Fallback
  abgesichert.
- [x] Verifikation: `pytest tests\roomcards -q` (50 passed),
  `pytest tests\player -q` (143 passed), `tests\verify_web_ui.py`,
  `tests\verify_player_grid.py`, JavaScript-Syntaxprüfung und
  `tests\run_headless_checks.ps1` mit allen vier Checkpoints bestanden.
- [x] Tab-Latenz-Nachbesserung: Favoriten-Tabs laden bei Cache-Miss keine
  externen Feeds oder Einzelraum-Lookups mehr; der fokussierte Regressionstest
  deckt Cache vorhanden/leer sowie Live-/Offline-Favoriten ab.
- [x] Nachprüfung: `pytest tests\roomcards -q` (54 passed),
  `tests\verify_web_ui.py` (ALL PASS), `node --check
  src\roomcards\web\static\app.js`, Python-Syntaxprüfung und
  `git diff --check`. Der Browserlauf enthält jetzt gezielte Tab-Race- und
  Hover-Lifecycle-Gegenproben.
- [ ] Offen: echte Flet-/MPV-/Live-Stream-Abnahme und manuelle Abnahme der
  286px-Kachelgröße in relevanten Browserfensterbreiten; die automatisierte
  800px-Browserprüfung ist davon getrennt bestanden.

**Abschlusskriterium:** Jeder Nutzerbefund ist entweder mit einem
reproduzierbaren Gegenbeispiel, einem bestandenen Regressionstest und einer
sichtbaren Endzustandsprüfung behoben oder als nicht reproduzierbar mit den
konkreten getesteten Randbedingungen dokumentiert. Bis dahin bleiben die
Punkte offen.

## Code-Review-Nacharbeiten (2026-11-06)

Die folgenden offenen Punkte stammen aus einem lesenden Review von `src/`.
Sie sind Befunde, keine bereits umgesetzten Fixes; vor diesem Nacharbeitsblock
wurden dafür keine Produktions- oder Testdateien geändert.

### Empfohlene Umsetzungsreihenfolge

Die Lanes sind nach Risiko und Abhängigkeiten geordnet, nicht nach der
Nummerierung der Schritte. Tests gehören jeweils zum Arbeitspaket (Red vor
Änderung, danach gezielte Regression); die vollständige lokale Verifikation und
manuelle Abnahme werden nach den Code-Lanes gebündelt. **Gesamtaufwand: hoch**;
die automatisierten Änderungen sind in kleine Pakete teilbar, während die
Flet-/Live-Stream- und Clean-Windows-Abnahmen externe manuelle Zeit benötigen.

| Reihenfolge | Arbeitspaket | Abhängigkeit / Abschluss |
| --- | --- | --- |
| **0 — Verifikations-Blocker** | `invoke_callback`-Docstring ergänzt und `tests\test_source_quality.py` wieder grün hergestellt. | Erledigt; im kanonischen Lauf vom 07.11.2026 bestätigt. |
| **1 — Keep/Delete-Lifecycle (Schritt 1 / FA-DL-16)** | Automatisiert bestätigt: Event-Loop-Red-Test zuerst rot; Sammelaktionen und Einzelentscheidungen finalisieren asynchron vor Folge-Dialog beziehungsweise Fensterabschluss. Fehler/fehlender Dispatcher stoppt den Close sichtbar. Ein Duplicate-Close während einer asynchron finalisierten bestätigten Aufnahme wird ignoriert; genau eine Finalisierung und ein Teardown sind belegt. | Gezielte Nachläufe: **41**, **30**, **3** sowie **6 fokussierte Duplicate-Close-Fälle passed**; kanonischer Headless-Lauf am 09.11.2026 mit vier Checkpoints bestanden. Reale Flet-/Fensterabnahme bleibt offen. |
| **1A — Roomcards-Races und Preview-Lifecycle (RC/P)** | Schnelle Tabwechsel, Hover-Churn und Preview-Tab-Start mit Browser-/Server-Ereignissen reproduzieren; erst danach Request-Abbruch/Stale-Response-Schutz, Preview-Koordination oder Retry planen. Filter-Viewport und 286px-Kachelgröße getrennt abnehmen. | Nutzerrelevanter UI-/Performance-Blocker. Keine Umsetzung ohne Red-Nachweis; `verify_web_ui.py` allein reicht nicht. |
| **1B — Player-Freeze-Abnahme (Schritt 10)** | Reconnect, Seek, lokale wachsende Aufnahme und Kachel-Lifecycle im echten Flet-/Live-Stream-Fenster instrumentiert prüfen. Bestehende Reconnect-Tests bleiben gültig, sind aber kein Nachweis für das sichtbare Freeze-Symptom. | Mit der bestehenden Freeze-Diagnose aus Schritt 10 integrieren; echte Fenster-/Live-Abnahme bleibt erforderlich. |
| **2 — Unabhängige Runtime-Verträge (CR-01/02/03)** | Settings-Bools für alle vier Schlüssel normalisieren (CR-01); beide SIDX-Requests begrenzen und Timeoutpfade prüfen (CR-02); Call-Sites inventarisieren und den Fehlervertrag von `download_chunks_parallel()` vor dem Fix dokumentieren (CR-03). Empfehlung für CR-03: den dokumentierten Bool-Vertrag nur beibehalten, wenn Fehler dabei sichtbar gemeldet werden und alle Aufrufer ihn korrekt behandeln; sonst konsistent Exceptions propagieren. | Fachlich unabhängig, daher getrennte kleine Änderungen statt eines gemeinsamen Runtime-Refactors. Settings-Tests sowie neue fokussierte Erfolgs-/Fehler-/Timeouttests jeweils direkt mitführen. |
| **2A — A/V-Mux-Sync (FA-DL-26)** | Den yt-dlp-/FFmpeg-Muxpfad in `src/runtime/dl_cb.py` nachverfolgen. `src/runtime/hls_download.py` setzt den A/V-Filter beim separaten Audio-Input, `dl_cb.py` enthält keinen entsprechenden Filter. Entscheidung und Test mit getrennten A/V-Eingaben festlegen, bevor die Anforderung als erfüllt geführt wird. | Verifikationslücke, kein pauschales Einfügen eines Filters: zuerst tatsächliche Muxgrenze und Zeitstempelverhalten belegen. |
| **3 — Aufnahme-Aktion und Grenzfälle (CR-07 / FA-DL-28)** | „Am Ende behalten“ nur bei unterstützter Auto-Aufnahme anbieten, Wirkung auf der Karte sichtbar rückmelden und den Keep-Endzustand testen. Dazu 5-GB-Grenze, Warnung ohne Abbruch, Dialog ohne Datei sowie Keep/Delete-Endzustände konkret prüfen. Gemeinsame Finalisierung nur dann vereinheitlichen, wenn sie nicht-blockierend bleibt. | Nach Lane 1, da beide die Aufnahme-Finalisierung berühren. Gezielte Tests in `tests\unit\test_recording_actions.py`, `tests\player\test_player_card_builder.py` und die passenden FA-DL-28-Tests; sichtbare Wirkung später im echten Fenster abnehmen. |
| **4 — Verifikationslücken schließen (Schritt 7/8/10)** | Dauer-Retry der Videodauer (FA-PL-12d: höchstens 3 Versuche, 1,5 s Pause, danach einmal ffprobe), persistente Minimieren-/Reconnect-Race-Regression sowie fehlende Controls-/Fortschritt-/Endzeit-/Menü-Nachweise (FA-PL-07/16/22) ergänzen. | Regressionstests direkt an bestehende Tests anlagern; bestehende Implementierung nicht ändern, sofern ein Soll-Verstoß nicht reproduziert wird. |
| **5 — Roomcards API Trust Boundary (CR-08, nachrangig)** | Lokalen Bind-/Origin-/Host-Vertrag festlegen, Request-Schemata und Pfad-/Größenbereiche validieren, `api_base` aus der laufenden Serverkonfiguration ableiten. Mutierende Requests mit gültigen, fehlenden, falschen und fremden Origin-/Host-Werten testen. | Automatisiert abgeschlossen: 31 API-Tests und PlayerGrid-Verifier bestanden; optionale Helper-Extraktion bleibt offen. |
| **6 — Diagnose und Verträge (CR-04/05)** | Erwartbare Prozess-Shutdown-Rennen von unerwarteten Fehlern trennen; Fehler mit Kontext protokollieren. TypedDict-Felder mit real erzeugten Einträgen abgleichen, dann nur stabile Grenzen annotieren. | CR-04 automatisiert abgeschlossen; CR-05 bleibt ohne belegten stabilen Grenzfall offen. Keine großflächige Typmigration. |
| **7 — Integrierte Abnahme** | Ein gebündelter echter Desktop-Lauf deckt die offenen manuellen Punkte aus Schritten 1–4, 8 und 10 ab: Keep/Delete und Web-UI-Zustände, Recorder-/ffmpeg-Anzahl und Prozessende, Downloadpanel-Refresh, sichtbare Controls/Menüs/Fortschritt, Minimieren/Wiederherstellen und Reconnect. | Erst nach den Code-Lanes; Ergebnisse pro Anforderung getrennt als automatisch/manuell festhalten. Externe Live-Stream- und Hardware-/Desktop-Grenzen ausdrücklich ausweisen. |
| **8 — Abschluss und Release** | `tests\run_headless_checks.ps1` vollständig bis zu allen vier `CHECKPOINT PASS`-Markern laufen lassen; danach DIST2/DIST2B auf einem sauberen Windows-Zielsystem ohne Python. | DIST2 bleibt strikt letzter Schritt. Vor Build/Ausführung der EXE die erforderliche Nutzerfreigabe einholen; FA-QS-03/09 erst nach konkretem Clean-Windows-Nachweis schließen. |

### Zurückgestellte Produkt- und Wartungsentscheidungen

- **CR-06:** Erst nach den Fehler- und Abnahme-Lanes den Modularisierungsplan
  gegen aktuelle Dateien, Mixin-MRO und Aufrufstellen aktualisieren. Danach
  höchstens eine verhaltensneutrale Extraktion pro Änderung; kein Sammel-Refactor.
- **CR-08:** Wegen der weitgehend lokalen Nutzung nach den Funktions- und
  Verifikationsblockern einplanen; vor dem Release dennoch die Trust-Grenze
  und Eingabevalidierung schließen.
- **FA-PL-31 Drag & Drop:** Nur Machbarkeit und Produktentscheidung klären;
  keine Plugin-Installation oder Implementierung ohne Freigabe.
- **Trim-Heuristiken (Roadmap Schritt 13):** Nicht releasekritisch. Nur mit
  repräsentativen, freigegebenen Beispieldateien und messbaren Schnittkriterien
  planen; bis dahin kein zusätzlicher Verifikations-/Umfangsblocker.

Die Reihenfolge behauptet nicht, dass ein noch nicht reproduzierter Review-
Befund bereits einen Produktionsfehler beweist. Bestehende produktive
Anforderungen bleiben offen, bis ihr konkreter Test- oder Abnahmenachweis
vorliegt.

### CR-01 — Textuelle Bool-Werte in Settings

**Befund:** `normalize_app_settings()` verwendet für die vier Schlüssel
`download_panel_collapsed`, `default_player_muted`, `single_audio_mode` und
`pause_on_minimize` eine Wahrheitswert-Konvertierung, bei der der String
`"false"` zu `True` wird. Die bisherigen Tests decken den negativen Stringfall
nicht ab.

- [x] `download_panel_collapsed` normalisiert Bool-Strings, insbesondere
  `"false"`, explizit statt über die String-Wahrheit.
- [x] Für die übrigen drei Schlüssel decken gezielte Regressionstests
  `"false"` ab.
- [x] Textuelle Bool-Werte normalisieren anhand der bestehenden
  Settings-Konvention explizit; unbekannte Werte werden nicht stillschweigend
  als `True` behandelt.
- [x] Regressionstests decken `"true"`, `"false"` und die bisher
  unterstützten booleschen Eingabetypen ab.
- [x] Bestehende Defaults und unterstützte Eingaben bleiben durch die
  Regressionstests erhalten; neue Settings bleiben in Defaults und
  Normalisierung registriert.

**Abnahme:** `"false"` bleibt für alle vier Schlüssel `False`; vorhandene
Standardwerte und unterstützte Eingabetypen bleiben unverändert.

### CR-02 — Timeouts für SIDX-Range-Requests

**Befund:** Die beiden SIDX-Range-Requests in
`src/runtime/video_dl/extractor.py` setzen keinen Request-Timeout. Hängt ein
Request, kann der konfigurierte Retry-Pfad nicht fortgesetzt werden.

- [x] Beide Range-Requests verwenden den begrenzten
  `SIDX_REQUEST_TIMEOUT`.
- [x] Regressionstests prüfen Request-Argumente, erfolgreichen Index-Parse,
  Worker-Fehler und Timeout des Index-Requests.
- [x] Ein Index-Timeout wird geloggt und liefert `None`; der darüberliegende
  SIDX-Download endet dadurch mit `False` statt unbeschränkt zu warten.

**Abnahme:** Beide Requests haben einen begrenzten Timeout; das Timeout führt
zum vorgesehenen begrenzten Retry-/Fehlerpfad und wird nicht verschluckt.

### CR-03 — Fehlervertrag von `download_chunks_parallel()`

**Befund:** `download_chunks_parallel()` dokumentiert `False` bei Fehlern,
`future.result()` kann jedoch eine Worker-Ausnahme weiterreichen. Der CLI-Pfad
fängt diese Ausnahme ab; direkte Aufrufer erhalten damit ein anderes Verhalten
als der dokumentierte Vertrag.

- [x] Direkter Aufrufer ist `download_stream_using_sidx()`; die CLI behandelt
  zusätzlich unerwartete Ausnahmen sichtbar.
- [x] Der Bool-Vertrag bleibt: ungültige Chunkdaten und Worker-Ausnahmen
  liefern `False`.
- [x] Docstring und Regressionstest stimmen für Worker-Fehler mit diesem
  Vertrag überein.

**Abnahme:** Direkte Aufrufer erhalten bei Erfolg und Fehlern das dokumentierte
Verhalten; der CLI-Pfad meldet Fehler weiterhin eindeutig.

### CR-04 — Fehlerbeobachtbarkeit beim Prozessstopp

**Befund:** `src/player/player_state_mixin.py` verwirft bei
`_wait_for_process_exit()` und beim Beenden des Prozessbaums mehrere Ausnahmen;
der Prozess-Watcher in `src/player/player_download_mixin.py` ignoriert außerdem
Fehler von `wait()` und der anschließenden Aktualisierung. Erwartbare Fälle wie
Timeout oder bereits beendete Prozesse sollen weiterhin tolerant behandelt
werden, unerwartete Fehler sind derzeit aber schwer von einem erfolgreichen
Stopp zu unterscheiden.

- [x] Erwartete Beendigungs-/Timeout-Fälle von unerwarteten Fehlern abgrenzen.
- [x] Unerwartete `wait()`-Fehler mit Prozess-ID, Aktion und Fehlertyp in den
  bestehenden Runtime-Logs erfassen, ohne den Shutdown durch Loggingfehler zu
  unterbrechen.
- [x] Gezielte Tests für erwarteten Timeout und unerwarteten Fehler ergänzen;
  ein bereits beendeter Prozess bleibt durch den bestehenden `poll()`-Guard
  tolerant.

**Abnahme:** Erwartete Shutdown-Rennen bleiben ruhig; unerwartete Fehler sind
diagnostizierbar und werden nicht als erfolgreicher Prozessstopp ausgegeben.
Eine großflächige TypedDict-Migration wurde bewusst nicht durchgeführt.

### CR-05 — Vorhandene TypedDict-Verträge nutzen

**Befund:** `src/runtime/types.py` definiert unter anderem
`PlayerEntryDict` und `DownloadJobDict`; derzeit importiert kein anderes Modul
unter `src/` diese Typen. Zentrale Mixin-Grenzen annotieren die Einträge
weiterhin als `dict[str, Any]`, wodurch die vorhandenen Verträge keine
Inkonsistenzen verhindern.

- [ ] Vor einer Nutzung die TypedDict-Felder mit den tatsächlich erzeugten
  Player- und Download-Einträgen abgleichen; veraltete oder uneinheitliche
  Feldnamen korrigieren.
- [ ] Stabile Eintragsgrenzen schrittweise mit den passenden TypedDicts
  annotieren; optionale Felder und dynamische Flet-Controls ausdrücklich
  berücksichtigen.
- [ ] Betroffene Tests und den bestehenden Syntax-/Qualitätscheck ausführen.

**Abnahme:** Die tatsächlich verwendeten Feldnamen stimmen mit den Typverträgen
überein; das Laufzeitverhalten und bestehende Tests bleiben unverändert.

### CR-06 — Große Mixins schrittweise entflechten

**Befund:** `player_download_mixin.py`, `player_render_mixin.py` und
`player_state_mixin.py` vereinen jeweils mehrere Verantwortlichkeiten.
Beispiele sind Menü-/Roomcards-Integration im Render-Mixin sowie
Prozessbeendigung und Download-Start-Guards im State-Mixin. Die ausführliche
Entflechtung für Download- und Render-Logik steht bereits in
[`SRC_MODULARIZATION_PLAN.md`](../architecture/SRC_MODULARIZATION_PLAN.md);
dieser Befund erweitert sie um die übrigen Verantwortlichkeitsgrenzen.

**Weitere vom Nutzer benannte Kandidaten (vor Umsetzung am aktuellen Code
abgleichen):** `player_render_mixin.py` mischt Rendering, UI-Callbacks,
Roomcards-Integration, Status und Aktionen; `player_download_mixin.py` mischt
Downloadsteuerung, Prozess-Watcher, UI-Aktionen und State-Handling.
`web_server.py`/`web_launcher.py` verteilen Embedded-/Standalone-Start,
Port-/Health-Check und Browser-zu-UI-Handoff; `player/__main__.py` bündelt die
CLI-Spezialmodi. Das sind zunächst Entflechtungs-Hypothesen, keine bestätigten
Laufzeitfehler. Settings-Normalisierung, API-POST-Verträge und die
Aufnahme-Button-Semantik bleiben den gezielten Arbeitspaketen CR-01, CR-08
und CR-07 zugeordnet, damit diese Bereiche nicht doppelt oder vorzeitig
refaktoriert werden.

**Zusätzlicher konkret bestätigter Befund und Bereinigung (2026-11-09):**
`PlayerGridFlet` setzt `PlayerStateMixin` vor `PlayerRenderMixin` zusammen
(`src/player/player_grid.py`), wodurch gleichnamige Render-Methoden stets
überschattet wurden. Die redundanten Definitionen
`PlayerRenderMixin._cancel_growing_monitor()` und
`PlayerRenderMixin._get_reconnect_semaphore()` wurden aus
`src/ui/player_render_mixin.py` entfernt. Die aktiven Implementierungen bleiben
in `PlayerStateMixin`; die Semaphore-Implementierung delegiert weiterhin an
`StreamReconnectManager.get_reconnect_semaphore()`. Für diese verhaltensneutrale
Bereinigung liefen die betroffenen Monitor-/Reconnect-Tests (**28 passed**) und
`py_compile` für die drei betroffenen Player-/UI-Dateien erfolgreich.

Die Baseline-Prüfung vor der Bereinigung bestand `pytest tests\ -q`
(**593 passed**), `compileall -q src`, den Flet-API-Check (**59 Namen**) und
`tests\verify_player_grid.py` (**ALL PASS**). Die übrige modulare Entflechtung
aus CR-06 bleibt offen.

- [ ] Vor Beginn den Architekturplan mit dem aktuellen Modulbestand,
  Mixin-MRO und realen Aufrufstellen abgleichen; Größenangaben neu erheben.
- [ ] Eine Verantwortlichkeit pro Änderung extrahieren: im Render-Mixin
  beispielsweise Roomcards-/Callback-Integration getrennt von Darstellung und
  Status; im Download-Mixin Prozess-Watcher getrennt von UI-Aktionen und
  Downloadsteuerung. Tatsächliche Call-Sites bestimmen Reihenfolge und
  Modulgrenzen, nicht allein Dateigröße.
- [ ] Server/Launcher und CLI separat untersuchen: Portauswahl,
  Health-Check und Start-/Stop-Lifecycle nur bei belegter Duplizierung
  zusammenführen; CLI-Modus-Handler nur bei erkennbarem Test- oder
  Wartungsgewinn aus dem Multiplexer lösen. Embedded-/Standalone-Verhalten,
  Kommandozeilenargumente und Frozen-App-Aufrufe erhalten.
- [ ] Pro Extraktion öffentliche und interne Mixin-Aufrufe erhalten, gezielte
  Regressionstests ausführen und MRO-/UI-Thread-Verhalten prüfen.

**Abnahme:** Jede Extraktion ändert kein beobachtbares Verhalten; die
zuständigen Mixins bleiben eindeutig, Regressionstests bestehen und der
Architekturplan wird mit dem umgesetzten Stand synchronisiert.

### CR-07 — Player-Kartenaktion „Aufnahme am Ende behalten“

**Befund:** Der Button wird in `src/ui/player_render_mixin.py` sichtbar, wenn
`auto_record` aktiv **oder irgendein Download-Job** mit der Karte verknüpft
ist. Der Handler `keep_auto_recording_now()` in
`src/player/player_recording_mixin.py` akzeptiert dagegen nur einen
automatischen Recorder. Bei einem normalen Download ist der Button daher
sichtbar, der Klick setzt aber keinen Keep-Status und meldet „Keine laufende
Aufnahme für diesen Stream.“ Ein isolierter Laufzeit-Stub reproduzierte diesen
Mismatch.

Bei einer Auto-Aufnahme setzt der Klick `auto_keep_confirmed = True`; die
Aufnahme läuft absichtlich weiter und wird erst bei ihrem Ende behalten. Das
ist kein sofortiges Stoppen oder Speichern. Der Player-Button erhält danach
ein Check-Icon und einen bestätigenden Tooltip. Der Button „Behalten“ im
Downloadpanel markiert dagegen einen
abgeschlossenen Download und ist eine andere Aktion. Die ähnliche Benennung
verschleiert diese unterschiedlichen Wirkungen.

Der bestehende Verifier prüft das verzögerte Behalten und den Fall ohne
Auto-Aufnahme. Der fokussierte Test prüft zusätzlich echte Flet-Buttonattribute
für Sichtbarkeit, Check-Icon und Tooltip. Ein echter Flet-Fenstertest wurde
hierfür nicht ausgeführt.

- [x] Sichtbarkeit und Klickverhalten für Auto-Aufnahme, normalen Download und
  keinen aktiven Job sind durch Regressionstests abgedeckt.
- [x] Der Button wird nur bei Auto-Aufnahme angeboten; nach Bestätigung
  synchronisiert er Check-Icon und Tooltip „Aufnahme wird am Ende behalten“.
- [x] Die Player-Kartenaktion bleibt sprachlich vom „Behalten“-Tab getrennt.
- [x] Der bestehende Verifier prüft, dass ein bestätigter Keep-Status ohne
  vorzeitigen Stopp erhalten bleibt und beim Schließen keinen Dialog auslöst.
- [ ] Die synchronen und asynchronen Keep-Finalisierungspfade auf doppelte
  Ablauflogik prüfen; eine Vereinheitlichung darf keine Datei-/FFmpeg-Arbeit
  auf den Flet-UI-Thread verlagern.
- [ ] Sichtbarkeit und sichtbare Rückmeldung anschließend in einem echten
  Player-Fenster abnehmen.

**Abnahme:** Ein normaler Download zeigt keine wirkungslose
Auto-Aufnahme-Aktion. Bei einer laufenden Auto-Aufnahme ist nach dem Klick
sichtbar, dass sie am Ende behalten wird; Wiedergabe/Aufnahme läuft weiter und
das Ergebnis wird beim Ende ohne unerwarteten Dialog behalten.

### CR-08 — Roomcards API Trust Boundary

**Befund:** Die Flask-API in `src/roomcards/web_api.py` stellt verschiedene
zustandsändernde Endpunkte bereit (`/api/open-room`, `/api/favorites`,
`/api/settings`, `/api/download-dir`, `/api/window-size`), aber es gibt keine
klare Authentifizierung, kein Origin- oder Host-Guard und keine Schema-
Validierung für die wichtigsten Request-Felder. Selbst wenn die Web-UI lokal
liegt, ist das API-Contract nicht robust gegen ungewollte lokale Akteure bzw.
missbräuchliche Requests aus fremden lokalen Kontexten.

Zusätzlich wird in `get_config()` ein hart kodierter `api_base` mit
`http://localhost:8765` ausgeliefert. Das ist ein Ärgernis bei anderen Ports,
bei eingebetteter Nutzung oder bei unterschiedlichen Web-Server-Instanzen.
Die wiederholten POST-Muster (JSON lesen, normalisieren, Settings laden und
speichern, antworten) sind ein möglicher gemeinsamer Fehlerpunkt; ein Helper
ist aber erst nach Festlegung der jeweiligen Endpunktverträge sinnvoll.

- [x] Für zustandsändernde Endpunkte eine explizite Trust-Grenze definieren:
  nur lokaler Loopback, optionale Origin/Host-Validierung und klare
  Fehlerantworten bei unzulässigen Clients.
- [x] JSON-Schema/Typ-Prüfung für `room`, `username`, `path`, `width`, `height`
  und ähnliche Request-Parameter ergänzen; unverwartete Typen sauber als 400
  behandeln.
- [x] `api_base` aus konfigurierten Server-Parametern statt hart codiertem
  localhost-Wert ableiten; die Web-UI muss den tatsächlichen laufenden Port
  zuverlässig nutzen.
- [ ] Gemeinsame JSON-/Antwort-Helpers nur für tatsächlich identische
  Validierungs- und Fehlerverträge extrahieren; unterschiedliche Endpunkt-
  Semantik nicht in eine generische Abstraktion zwingen.
- [x] Download-Verzeichnis- und Fenstergrößen-Änderungen mit klaren
  Pfad-/Range-Grenzen absichern; absolute nicht-root Pfade und Standardpfade
  bleiben möglich. 400-/403-Negativfälle sind mit Flask-Requests verifiziert.
- [x] Gezielte Regressionstests für 400-/403-Fehlerpfade und für den API-Base-
  Wert ergänzen.

**Abnahme:** Zustandsänderungen über die Web-API sind nur noch über die
zulässige lokale Trust-Boundary zulässig; ungültige Eingaben schlagen sauber
mit 400/403 fehl; der aufgerufene API-Base-Wert stimmt mit dem tatsächlichen
Server-Setup überein.

---

## Folgeschritte & Feature-Roadmap (Übersicht)

| Schritt | Thema | Anforderungen | Aufwand | Kurzbeschreibung | Status |
| ------: | ----- | ------------- | :-----: | ---------------- | :----: |
| **9** | **Tastenkürzel & Lautstärke** | [FA-TK-03](FUNKTIONALE_ANFORDERUNGEN.md#fa-tk-03), [FA-TK-04](FUNKTIONALE_ANFORDERUNGEN.md#fa-tk-04), [FA-TK-05](FUNKTIONALE_ANFORDERUNGEN.md#fa-tk-05), [FA-PL-25](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-25), [FA-PL-09](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-09) | niedrig | • `R` öffnet Web-UI<br>• `Strg+W` nutzt sicheren Schließpfad mit Speichern/Löschen-Dialog<br>• `M` / `Leertaste` Hover- vs. Global-Modus (`Umschalt`)<br>• Master-Lautstärke ($V_{eff} = V_{p} \cdot V_{m}/100$) & Persistenz<br>• Kein störendes Wiederherstellungs-Popup beim Start | Erledigt ☑ |
| **10** | **Strikte 2K/1080p Auflösungsprüfung** | [FA-PL-12c](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-12c), [FA-DL-24](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-24) | niedrig | • Strikte 2K (1440p) / 1080p Prüfung bei Start & Download (kein sub-1080p Fallback)<br>• Deutsche Fehlermeldung bei Nichtverfügbarkeit in Player & Web-UI | Teilweise: Download und bekannte Varianten geprüft; Playback-Randfälle offen |
| **11** | **Ereignisbasierte Web-UI Aktivität** | [FA-RC-25](FUNKTIONALE_ANFORDERUNGEN.md#fa-rc-25) | mittel | • Ereignisbasierte Aktiv-Markierung (Schreiben nur bei Start/Ende der Karte mit App-PID statt 1s-Heartbeat)<br>• *(Hinweis: FA-DL-12 Trim-UI ist aktuell als Reserve zurückgestellt)* | Erledigt ☑ |
| **12** | **Packaging, Release & Clean-Windows** | [FA-QS-05](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-05), [FA-QS-06](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-06), [FA-QS-09](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-09) | mittel | • Non-blocking UI Thread Verifikation (kein `.wait()` auf Flet Main-Thread)<br>• PyInstaller Windows-Bundle (`ffmpeg`, `yt-dlp`, `flask`, `curl_cffi`)<br>• **DIST2 / DIST2B** Clean-Windows-Validierung (**immer zuletzt**) | Teilweise erledigt; FA-QS-09 offen |
| **13** | **Video-Trim & Schnitt-Heuristiken** | [FA-DL-12](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-12), [FA-DL-21](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-21) | niedrig | • Kalibrierung von Schnittregeln anhand realer Video-Beispiele (Start-Countdowns, Standbilder/Standby-Screens, Pausen)<br>• Feinschliff für `freezedetect`/`silencedetect` und verlustfreie CLI-Schnittführung | Geplant ⏳ |
| **14** | **Drag-&-Drop-Machbarkeit** | [FA-PL-31](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-31) | niedrig | • Flet-Desktop-Grenzen und native Drop-Optionen prüfen<br>• Entscheidung dokumentieren: umsetzen, zurückstellen oder verwerfen; keine Implementierung ohne Freigabe | Analyse offen 🔍 |

---

## Commit-Aufteilung

Branch `fix/grid-und-prozesse-20261008`, nichts auf `main`.

- [x] 1. `Fix Grid-Karten nach dem Schließen` (Schritt 1, Commit `b72f53c`)
- [x] 2. `Fix doppelte Recorder` (Schritt 2, Commit `e1504a8`)
- [x] 3. `Fix ffmpeg-Prozesse beim Beenden` (Schritt 3, Commit `c3252d7`)
- [x] 4. `Fix Downloadpanel & Warteschlange` (Schritt 4 & 5)
- [x] 5. `Fix Web-UI window-size und subject` (Schritt 6)
- [x] 6. `Korrigiere Tests & Test-Audit` (Schritt 7)
- [x] 7. `Aktualisiere Dokumentation & P10 Fix` (Schritt 8, Commits `3ecf55d`, `ba6ed32`, `2aaf732`, `b7914e1`, `f0e2d74`)
- [x] 8. `Modularisiere Testsuite & erstelle Test-Indizes` (Schritt 8)
- [x] 9. `Tastenkürzel (Hover/Global), proportionale Master-Lautstärke & sauberer App-Start` (Schritt 9)
- [x] 10. `Strikte 2K (1440p) und 1080p Prüfung ohne sub-1080p Fallback` (Schritt 10)
- [x] 11. `Ereignisbasierte Web-UI Aktivitäts-Markierung mit App-PID` (Schritt 11)
- [x] 12. `UI-Thread Non-blocking Audit und Clean-Windows Release Vorbereitung` (Schritt 12)

## Offene Grenzen

Nicht verifiziert: echtes Flet-Fenster-Rendering, echte Chaturbate-Streams, die gebaute EXE, DIST2. Headless-Tests belegen das echte Verhalten im Fenster nicht.

---

## Red-test stubs (P1, P2, P4)

Diese Tests sind als "Red-before-Green"-Stubs gedacht: sie dokumentieren das gewünschte Verhalten und sollen auf dem aktuellen `main`-Stand fehlschlagen. Keine Produktionscode-Änderungen werden vorgenommen.

1) `tests/runtime/test_p1_terminate_red.py`

```python
from subprocess import Popen
import time
import psutil
import pytest
from src.runtime.core import _terminate_process_tree

def test_terminate_process_tree_ends_child_processes(tmp_path):
    # Start a short-lived child process (platform-neutral sleep)
    p = Popen(["python", "-c", "import time; time.sleep(30)"])
    pid = p.pid
    assert psutil.pid_exists(pid)
    # Call the termination helper (expected to kill the tree)
    _terminate_process_tree(pid, timeout=2)
    time.sleep(1)
    assert not psutil.pid_exists(pid), "Process still alive — P1 not fixed"
```

1) `tests/player/test_p2_grid_shift_red.py`

```python
import pytest
from src.player.player_grid import _build_dist2_selftest_instance

def test_grid_remove_shift_keeps_card_identity(tmp_path):
    inst = _build_dist2_selftest_instance(download_dir=tmp_path)
    # create 6 dummy sources
    sources = [f"http://example.com/s{i}.m3u8" for i in range(6)]
    inst.add_sources(sources)
    assert len(inst.entries) == 6
    # record keys before remove
    keys_before = [c.key for c in inst.grid.controls]
    inst._remove_entry_from_layout(2)
    assert len(inst.entries) == 5
    keys_after = [c.key for c in inst.grid.controls]
    # No duplicate media and card identity preserved
    assert len(set(k for k in keys_after)) == len(keys_after)
    # Ensure remaining keys preserve relative order
    assert keys_after == keys_before[:2] + keys_before[3:], "Grid shift failed — P2 not fixed"
```

1) `tests/player/test_p4_recorder_red.py`

```python
import pytest
from concurrent.futures import ThreadPoolExecutor
# register_download_if_absent is expected to be implemented as an atomic registration API
from src.player.player_download_mixin import register_download_if_absent

def start_download_simultaneous(key):
    # simulate concurrent start attempts
    return register_download_if_absent(key)

def test_single_recorder_per_room():
    key = "chaturbate:room:abc"
    with ThreadPoolExecutor(max_workers=2) as ex:
        futures = [ex.submit(start_download_simultaneous, key) for _ in range(2)]
        results = [f.result() for f in futures]
    # Expect only one registration succeeds (True) and others see existing (False)
    assert sum(1 for r in results if r) == 1, "Multiple recorders started — P4 not fixed"
```

Run locally:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/runtime/test_p1_terminate_red.py tests/player/test_p2_grid_shift_red.py tests/player/test_p4_recorder_red.py -q
```

Hinweis: Die Stubs sind minimal; passe Pfade/Helper-Aufrufe an, falls projektinterne APIs unterschiedliche Namen haben.

---

## Blindtest Workspace — Kernbefunde (PlayerGrid-blindtest)

Kurz: Die Blindtest‑Workspace (E:\Projekte\PlayerGrid\PlayerGrid-blindtest) enthält reproduzierbare Start‑ und Testartefakte, nützliche Logs und Run‑Notizen. Keine Dateien wurden verändert; nur gelesen.

Wichtigste Inhalte:

- BLINDTEST_MANIFEST.txt: Liste der enthaltenen Artefakte (.venv, start_player_app.ps1, PlayerGrid.spec, tests/e2e).
- TEST_RUN_REPORT.md: Zusammenfassung früherer Testläufe, Fix‑Hinweise (lint/mypy Befunde) und empfohlene nächste Schritte.
- app_run.log: Laufprotokoll mit Fehlerhinweisen; hilfreich für Reproduktion von GUI‑Fehlern.
- start_player_app.ps1 & .venv: Explizite Start‑Anweisungen; benutze immer das Projekt‑venv (.\.venv\Scripts\python.exe).
- tests/e2e, Playwright‑Fixtures und smoke‑Tests: nützliche Integrations‑Beispiele für manuelle Blindtests.

Empfohlene, nicht‑destruktive Aktionen:

1. Vor einem Blindtest: .venv aktivieren und requirements prüfen: `.\.venv\Scripts\python.exe -m pip install -r PlayerGrid-blindtest\requirements.txt`.
2. Lokaler Playwright/Blindtest‑Start (nur nach Zustimmung): `powershell -ExecutionPolicy Bypass -File PlayerGrid-blindtest\start_player_app.ps1` (verwendet die Projekt‑venv).
3. Reproduktions‑Check: `.\.venv\Scripts\python.exe -m pytest PlayerGrid-blindtest\tests -k playwright -q` oder gezielt `verify_web_ui.py`.

Hinweis: Diese Zusammenfassung ist als Referenz gedacht; nichts in PlayerGrid-blindtest wurde verändert oder committed.
