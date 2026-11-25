# Umsetzungsplan PlayerGrid

> **Wie benutzen:** Haken setzen, sobald ein Punkt erledigt **und** nachgewiesen ist. Jeder Schritt verweist auf seine Anforderungen in [FUNKTIONALE_ANFORDERUNGEN.md](FUNKTIONALE_ANFORDERUNGEN.md).

**Stand:** 2026-10-08 · **Branch:** `fix/grid-und-prozesse-20261008` (noch nicht angelegt)

## Fortschritt

| Schritt | Thema | Problem | Aufwand | Anforderungen | Erledigt |
| ------: | ----- | ------- | ------- | ------------- | :------: |
| [0](#schritt-0) | Vorbereitung | – | niedrig | – | ☐ |
| [1](#schritt-1) | Grid-Karten & Schließverhalten | P2 | mittel | FA-PL-04/05/06/17/26, FA-DL-15 | ☐ |
| [2](#schritt-2) | Doppelte Recorder | P4 | mittel | FA-DL-08 | ☐ |
| [3](#schritt-3) | Prozess-Ende & Metadaten | P1 | mittel | FA-DL-09, FA-DL-18b | ☐ |
| [4](#schritt-4) | Downloadpanel | P3 | niedrig | FA-DL-07 | ☐ |
| [5](#schritt-5) | Warteschlange entfernen | P7 | niedrig | FA-DL-11, FA-DL-23 | ☐ |
| [6](#schritt-6) | Web-UI | P5, P6 | niedrig | FA-RC-18/21/27 | ☐ |
| [7](#schritt-7) | Testqualität | T1–T9 | mittel | FA-QS-11 | ☐ |
| [8](#schritt-8) | Abschluss | – | mittel | FA-QS-09/12 | ☐ |

**Reihenfolge:** 0 → 1 → 2 → 3 → (4 nur bei Fortbestehen) → 5 → 6 → 7 → 8. Schritt 4 hängt von 1 und 2 ab, 8 von allen.

## Spielregeln für jeden Schritt

- [ ] **Red vor Green:** erst ein Test, der fehlschlägt, dann der Fix.
- [ ] **Mutationsprobe:** Fix kurz zurücknehmen, Test muss rot werden.
- [ ] **Negativprobe:** falscher Eingabewert wird abgelehnt.
- [ ] **Erwartung aus der Anforderung ableiten**, nicht aus dem aktuellen Code.
- [ ] **Zwei Nachweise:** automatischer Test **und** manuelle Gegenprobe im echten Fenster (Kartenzahl, Task-Manager).
- [ ] **Bericht trennt** „automatisch geprüft“ und „manuell geprüft“.
- [ ] Nichts auf `main` committen; Dateien nie löschen, nur per `git mv` nach `alt/unused_src_<Datum>/` archivieren.

---

## Schritt 0

### Vorbereitung

- [ ] Branch `fix/grid-und-prozesse-20261008` anlegen
- [ ] `git diff` ansehen, Dateien den 6 Commits unten zuordnen
- [ ] Basislauf: `powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1` (Vergleichsstand sichern)

---

## Schritt 1

### P2 – Grid-Karten und Schließverhalten (mittel)

**Soll** (verbindlich, Nutzer 08.10.): Beim Klick auf das Schließen-X einer Karte rücken alle nachfolgenden Karten sequentiell nach links auf (Links-Shift), das Grid schrumpft dynamisch (`target_slots = max(1, current - 1)`), und die Karte verschwindet vollständig. Bei aktiver/beendeter Aufnahme erscheint verbindlich die Abfrage mit den Buttons **„Speichern“** und **„Löschen“**. Klick auf **„Löschen“** entfernt die `.mkv`-Videodatei und alle `.part*`-Segmente physisch von Datenträger.
**Anforderungen:** [FA-PL-04](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-04) · [FA-PL-05](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-05) · [FA-PL-06](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-06) · [FA-PL-17](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-17) · [FA-PL-26](FUNKTIONALE_ANFORDERUNGEN.md#fa-pl-26) · [FA-DL-15](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-15)

**Visuelle Belege (Screenshots in `docs/img/`):**
- [Grid vor dem Schließen](../img/20261008_grid_6_geladen_5_sichtbar.png): 5 Karten sichtbar (2 Spalten), 6 geladen.
- [Grid nach Schließen (a)](../img/20261008_grid_nach_schliessen_a.png): 3 Karten zeigen dasselbe Video (`fansly: namine_doll`), nur 4 Karten sichtbar (3 Spalten).
- [Grid nach Schließen (b)](../img/20261008_grid_nach_schliessen_b.png): Karten wechseln ihren Videoinhalt bei Menüöffnung.
- [Gleicher Stream in 3 Playern](../img/20261008_grid_gleicher_stream_downloadpanel.png): Overlay zeigt `namine_vanitas`, Video zeigt `fansly: namine_doll`.

**Hypothesen**

- [ ] (a) `_remove_entry_from_layout` ändert `entries` und `grid.controls` bei ungleicher Länge unterschiedlich
- [ ] (b) Flet gleicht Karten mit festem `key` ohne `grid.update()` falsch ab
- [ ] (c) Runtime-Restore (0,3 s) setzt die falsche Quelle
- [ ] (d) `add_sources` lässt Duplikate zu

**Aufgaben**

- [ ] Red-Test: 6 Einträge, ungleiche Längen, Prüfung Karte → Quelle beim Schließen von Zwischenslots
- [ ] Optional: kleines Flet-Skript (echtes Flet 0.85.3) zu Hypothese (b), nur manuell mit Fenster
- [ ] Fix: `grid.controls` aus `entries` sequentiell neu aufbauen (gleiche Kartenobjekte erhalten), `grid.update()`
- [ ] Fix: Duplikat-Schutz in `add_sources`
- [ ] Fix: Dialog-Schaltflächen verbindlich auf „Speichern“ und „Löschen“ vereinheitlichen
- [ ] Fix: „Löschen“ entfernt `.mkv` und alle `.part*` physisch von Datenträger

**Abnahme**

- [ ] Test rot → grün, Mutationsprobe bestanden
- [ ] `verify_player_grid.py` ALL PASS, Remove-Tests (`:5213-5275`) grün
- [ ] **Manuell:** 6 Player laden, 2 schließen: Kartenzahl, Namen, Videos stimmen, Statuszeile = sichtbare Karten
- [ ] **Manuell:** „Löschen“ wählen, Datei ist im Ordner weg

---

## Schritt 2

### P4 – Doppelte Recorder (mittel)

**Anforderung:** [FA-DL-08](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-08) – pro Raum genau ein Recorder.

**Visuelle Belege (Screenshots in `docs/img/`):**
- [Task-Manager: Python-Prozesse](../img/20261008_taskmanager_python_recorder.png): 2 Hauptprozesse und 12 Recorder für nur 6 Räume.
- [Task-Manager: ffmpeg-Prozesse](../img/20261008_taskmanager_ffmpeg_vorschau_aufnahme.png): 8 Vorschau- und 6 Aufnahme-Prozesse parallel.

**Hypothesen**

- [ ] (a) Auto-Aufnahme und manueller Start laufen unabhängig
- [ ] (b) Nach dem Schließen wird dieselbe Quelle neu geladen und neu aufgenommen
- [ ] (c) `_check_download_queue` startet Jobs doppelt

**Aufgaben**

- [ ] `player_flow.log` pro Raum auf `download_job_registered` auswerten (Zeitachse)
- [ ] Red-Test: derselbe Raum zweimal → nur ein Job
- [ ] Fix: Duplikat-Schutz beim Start (`_find_active_download` mit normalisiertem Raum-Key)

**Abnahme**

- [ ] Test rot → grün, Mutationsprobe bestanden
- [ ] **Manuell:** 6 Räume aufnehmen, Task-Manager zeigt 6 Recorder und 6 ffmpeg

---

## Schritt 3

### P1 – Prozess-Ende und Metadaten (mittel)

**Anforderungen:** [FA-DL-09](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-09) · [FA-DL-18b](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-18b)

**Visuelle Belege (Screenshots in `docs/img/`):**
- [Task-Manager: ffmpeg-Waisen nach Schließen](../img/20261008_taskmanager_ffmpeg_waisen_nach_schliessen.png): 7 ffmpeg-Aufnahmen laufen nach Beenden der App weiter (ca. 45 MBit/s Netzwerk).

**Aufgaben**

- [ ] Beim App-Ende alle ffmpeg-, yt-dlp- und `--run-recorder`-Prozessbäume beenden (`_terminate_process_tree`)
- [ ] Geordneter Ablauf: Erst sanftes Stoppen (`q` an ffmpeg / SIGTERM), nach 2–3 s Timeout harter Fallback (`taskkill /T /F`), um Dateiende und Puffer zu sichern
- [ ] Vorher Warndialog bei aktiven Aufnahmen
- [ ] Beim Beenden Metadaten festschreiben: `size_bytes`, Dauer (`ffprobe`), `ended_at`
- [ ] Red-Test: Dummy-Prozessbaum wird vollständig beendet; Mutationsprobe

**Abnahme**

- [ ] `test_terminate_process_tree.py` grün (nur Windows, Dummy-Prozess, kein echtes ffmpeg)
- [ ] **Manuell:** App schließen, keine `ffmpeg.exe` und keine `--run-recorder`-Prozesse im Task-Manager
- [ ] **Manuell:** beendete Aufnahme lässt sich abspielen, Größe und Länge im Panel stimmen

---

## Schritt 4

### P3 – Downloadpanel hängt (niedrig)

**Anforderung:** [FA-DL-07](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-07)

**Visuelle Belege (Screenshots in `docs/img/`):**
- [Downloadpanel steht](../img/20261008_grid_gleicher_stream_downloadpanel.png): Statuszeile bleibt bei „arabellaknight: Zu Live gesprungen“, Panel aktualisiert nicht mehr.

- [ ] Nach Schritt 1 und 2 neu prüfen, ohne zusätzlichen Code
- [ ] Nur bei Fortbestehen: Fehler im `_download_refresh_loop` sichtbar loggen, Aufrufe einzeln absichern, Test mit fehlerwerfendem Aufruf
- [ ] **Abnahme manuell:** Panel aktualisiert sich nach dem Schließen mehrerer Player weiter

---

## Schritt 5

### P7 – Warteschlange entfernen (niedrig)

**Anforderungen:** [FA-DL-11](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-11) · [FA-DL-23](FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-23)
**Entschieden (08.10.):** Downloads laufen unbegrenzt parallel.

- [ ] Restcode (`MAX_CONCURRENT_DOWNLOADS = 3`, `_check_download_queue`, Aufrufe) in `player_download_mixin.py` per Kommentar deaktivieren (gemäß Regel: nicht löschen)
- [ ] Doku und Code synchronisieren (`RECENT_CHANGES.md` vom 26.09.)

---

## Schritt 6

### P5, P6 – Web-UI (niedrig)

**Anforderungen:** [FA-RC-18](FUNKTIONALE_ANFORDERUNGEN.md#fa-rc-18) · [FA-RC-21](FUNKTIONALE_ANFORDERUNGEN.md#fa-rc-21) · [FA-RC-27](FUNKTIONALE_ANFORDERUNGEN.md#fa-rc-27)

**Visuelle Belege (Screenshots in `docs/img/`):**
- [Web-UI: HTTP 400 & Rohes HTML](../img/20261008_webui_window_size_400.png): 14 Aufrufe `POST /api/window-size` mit Status 400; rohes `<a href="/tag/asian/">` im Subject der Karte `succuba_`.

- [ ] P5: Debounce (300 ms) für `saveWindowSize` (`app.js:281, 295`), keine Anfrage unter 800 × 600 senden
- [ ] P6: HTML im `subject` serverseitig bereinigen (`roomlist_client.py`)
- [ ] Playwright-Test zählt Anfragen (keine 400) und prüft Text ohne `<a href`
- [ ] Negativprobe: Breite 700 wird nicht gesendet

---

## Schritt 7

### Testqualität & Strukturelle Verifikationsmatrix (mittel)

**Anforderung:** [FA-QS-11](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-11)

### Strukturelle Fehlerklassen (aus `VERIFICATION_MATRIX.md`)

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
| T1 | `refresh_downloads` wird gemockt und dann der Mock geprüft | echte Funktion prüfen oder Test archivieren | ☐ |
| T2 | `assert x is True or x == False` ist immer wahr | konkreten Sollwert prüfen | ☐ |
| T3 | Status 404 oder 400 gilt als bestanden | genauen Statuscode festlegen | ☐ |
| T4 | Remove-Tests nur mit gleich langen Listen | ungleiche Längen, Karte → Quelle | ☐ |
| T5 | Flet komplett gemockt | manuelle Gegenprobe einplanen | ☐ |
| T6 | `conftest.py` überspringt Tests still ohne Flask | nur nach echtem Import überspringen, Skips ausweisen | ☐ |
| T7 | ohne Test: `show_controls`, Shortcuts, „Aufnahme behalten?“, Dauer-Retry | Tests nachziehen | ☐ |
| T8 | `RECENT_CHANGES.md` nennt 83 statt 105 Tests | Zahl aktualisieren | ☐ |
| T9 | Prozess-Test mit Dummy statt echtem ffmpeg | Mutationsprobe, echter Ablauf manuell | ☐ |

- [ ] Stichprobe der übrigen Testdateien auf Tautologien (`test_ui_improvements.py`, `verify_web_ui.py`)

---

## Schritt 8

### Abschluss & Manuelle Abnahme-Checkliste

**Anforderungen:** [FA-QS-08](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-08) · [FA-QS-09](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-09) · [FA-QS-12](FUNKTIONALE_ANFORDERUNGEN.md#fa-qs-12)

- [ ] `tests\run_headless_checks.ps1`: 4 × `CHECKPOINT PASS` in `tests\last_headless_run.log`
- [ ] **Manuelle Gegenprobe auf der echten Maschine (~10–15 Min.):**
  - [ ] **1. Ton & Mute:** Quelle mit Ton starten → Mute-Button auf Karte klicken (Ton stoppt) → Unmute (Ton kehrt zurück) → Lautstärkeregler ändern → Menü Datei „Alle stumm“.
  - [ ] **2. Echte Aufnahme:** Chaturbate-Live-Room starten → Status oben kein Fehler → Datei in `data/Downloads` wächst (Dateigröße > 0, wächst weiter) → Menü Downloads „Ordner öffnen“.
  - [ ] **3. Schließen mit aktiver Aufnahme (`close_window`):** Während Aufnahme läuft: Fenster schließen (X) → Dialog „Aktive Aufnahmen“ erscheint → „Alle behalten“ wählen → Fenster schließt sauber, Datei bleibt erhalten.
  - [ ] **4. „Aufnahme jetzt behalten“:** Neue Aufnahme starten → Kartenmenü (⋮) „Aufnahme jetzt behalten“ → Aufnahme läuft weiter → Fenster schließen → kein Dialog mehr für diesen Eintrag.
  - [ ] **5. Roomcards-Web-UI:** Web-UI öffnen → Thumbnails laden → Tag-Chips filtern → Stichwortsuche anwenden → Tab „Derzeit abgespielt“ zeigt aktive Rooms → Play auf laufenden Room zeigt „Läuft bereits“.
  - [ ] **6. Playwright-Web-Test:** `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py` liefert `ALL PASS`.
- [ ] Doku-Reste: Runbook-Zeile „Nach Punkt 17“, `RECENT_CHANGES.md`, 2 fehlende `alt/`-READMEs, 10 fehlende Docstrings
- [ ] Bericht mit Trennung automatisch / manuell
- [ ] DIST2/DIST2B (Clean-Windows-Validierung) **immer zuletzt**

---

## Commit-Aufteilung

Branch `fix/grid-und-prozesse-20261008`, nichts auf `main`.

- [ ] 1. `Fix ffmpeg-Prozesse beim Beenden` (Schritt 3)
- [ ] 2. `Fix Grid-Karten nach dem Schließen` (Schritt 1)
- [ ] 3. `Fix doppelte Recorder` (Schritt 2, ggf. 4)
- [ ] 4. `Fix Web-UI window-size und subject` (Schritt 6)
- [ ] 5. `Korrigiere Tests` (Schritt 7)
- [ ] 6. `Aktualisiere Dokumentation` (Schritt 5 Doku, 8)

## Offene Grenzen

Nicht verifiziert: echtes Flet-Fenster-Rendering, echte Chaturbate-Streams, die gebaute EXE, DIST2. Headless-Tests belegen das echte Verhalten im Fenster nicht.
