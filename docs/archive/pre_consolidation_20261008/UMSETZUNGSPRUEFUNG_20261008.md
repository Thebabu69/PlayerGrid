# Umsetzungsprüfung vom 08.10.2026

Grundlage: `BUG_FIXES_AND_CHANGES_SUMMARY.md`, `TODO.md` und der Codestand.
Testlauf (08.10.): `pytest tests` 105 passed, `verify_player_grid.py` ALL PASS,
`check_flet_api.py` OK, `verify_web_ui.py` ALL PASS.
Diese Tests laufen headless; das echte Verhalten der App im Fenster ist damit nicht belegt.

## 1. Abgleich der Zusagen mit dem Code

| Zusage | Befund | Beleg |
| --- | --- | --- |
| `volume`/`muted` im Video-Konstruktor korrigiert | umgesetzt, getestet | `player_render_mixin.py:961`, Verifier |
| `default_player_muted=True` | umgesetzt | Settings |
| `show_controls=False` | umgesetzt, **ohne Test** | `player_render_mixin.py:952` |
| Chaturbate-Ton über Edge-HLS-API | umgesetzt | `room_playback.py:101` |
| HLS-Master-Playlist bleibt erhalten | umgesetzt | `_resolve_hls_master_playlist` |
| `/preview/<room_id>` | umgesetzt, getestet | `web_api.py:540` |
| Hover-Delay in den Roomcards (Web-UI) | umgesetzt | `app.js:678-686` |
| Hover-Vorschau in der Flet-GUI | Hover-Handler vorhanden (`browser_render.py:290`) | Test fehlt |
| `cross_alignment`-Fehler im History-Dialog | nicht mehr im Code | grep ohne Treffer |
| `clean_tag()` für Tags | umgesetzt, aber nicht für das `subject` | `roomlist_client.py:294` |
| Videodauer ab erstem Byte / `get_duration` | umgesetzt | `player_render_mixin.py:275-309` |
| Retry der Videodauer für wachsende Dateien | umgesetzt (korrigiert 08.10., vorher fälschlich „nicht belegt“) | `player_render_mixin.py:275-333` (3 Versuche, 1,5 s Pause, dann ffprobe) |
| Snapshot-Polling entfernt | Das periodische Polling ist weg, ein Snapshot läuft nur noch beim Entfernen | `player_sources_mixin.py:509` |
| Eindeutige Karten-Keys | umgesetzt, **führt aber zu Fehlern (siehe 2)** | `player-card-{id}` |
| Download-Warteschlange entfernt | **Widerspruch**: `MAX_CONCURRENT_DOWNLOADS = 3`, `_check_download_queue` | `player_download_mixin.py:23, 1743` |
| Hover-Thumbnail auf der Playerkarte | bewusst verworfen (Nutzerentscheidung) | Doku angepasst |
| Tag-Pills, Reconnect-Badge, Mindestauflösungsfilter | nicht vorhanden, in der Doku als „nicht belegt“ markiert | `src/roomcards/web/` |
| Tastatur-Shortcuts | vorhanden, **ohne Test** | `_on_keyboard_event` |
| Dialog „Aufnahme behalten?“ | vorhanden, **ohne Test** | |
| NVENC-Konverter | vorhanden, nicht getestet | `video_converter.py` |

## 2. Gefundene Probleme

| # | Problem | Status |
| --- | --- | --- |
| P1 | Beim Beenden bleiben ffmpeg-Aufnahmen als Waisen übrig (7 Prozesse, ca. 45 MBit/s). | **behoben**: `_terminate_process_tree` beendet jetzt den Prozessbaum (`taskkill /T /F`). Test `tests/test_terminate_process_tree.py` war rot, jetzt grün. Der Ablauf in der echten App ist ungeprüft. |
| P2 | Nach dem Schließen von Playern zeigen Karten den falschen Stream (Name stimmt, Video nicht), 6 geladen und nur 4 sichtbar. | offen. Ursache nicht bewiesen. Verdacht: `_remove_entry_from_layout` verändert `entries` und `grid.controls` bei ungleicher Länge unterschiedlich, kein `grid.update()` (`player_sources_mixin.py:~598`). |
| P3 | Downloadpanel aktualisiert sich nicht mehr, keine neuen Streams. | offen. Im Log keine Exception, vermutlich Folge von P2 oder P4. |
| P4 | Doppelte Recorder pro Raum (12 Recorder für 6 Räume). | offen. Ursache unklar. |
| P5 | Web-UI: `POST /api/window-size` liefert 400 (kein Debounce, Breite unter 800 wird abgelehnt). | offen (`app.js:281, 295`, `web_api.py`) |
| P6 | Web-UI: roher HTML-Text `<a href=…>` im `subject`. Kein XSS (`textContent`, `app.js:627`). | offen |
| P7 | Doku „Warteschlange entfernt“ widerspricht dem Code. | offen, Entscheidung nötig |
| P8 | Doku-Reste: Runbook-Zeile „Nach Punkt 17“, `RECENT_CHANGES.md` ohne 29.09. und 08.10., `IMPROVEMENT_GUIDE.md` (Fremdinhalt), 2 fehlende `alt/`-READMEs, 10 fehlende Docstrings. | offen |
| P9 | Doku-Änderungen und der Prozess-Fix sind nicht committet. | offen |

### Belege (Screenshots vom 08.10.2026)

Die Bilder liegen in `docs/img/`. Der Ordner steht in `.gitignore` (Zeile 26), die Bilder sind also nur lokal vorhanden und nicht im Repository.

**P2 – Grid vor dem Schließen:** 5 Karten sichtbar (Spalten: 2), Statuszeile „Player gestartet: arabellaknight“, im Downloadpanel „Aktiv (5)“ mit 5 laufenden Downloads. Die Zahl der geladenen Player steht hier nicht in der Statuszeile.

![Grid mit 6 geladenen und 5 sichtbaren Playern](../img/20261008_grid_6_geladen_5_sichtbar.png)

**P2 – nach dem Schließen (a):** Statuszeile „6 Player geladen.“, aber nur 4 Karten sichtbar (3 Spalten). Drei Karten zeigen dasselbe Video (`fansly: namine_doll`). Im Downloadpanel steht „Aktiv (6)“, der geöffnete Reiter „Behalten (10)“ zeigt keine Zeilen.

![Grid nach dem Schließen, drei gleiche Karten](../img/20261008_grid_nach_schliessen_a.png)

**P2 – nach dem Schließen (b):** Dieselbe Lage mit geöffnetem Downloads-Menü, Statuszeile „Player gestartet: sassynova“. Die Karten wechseln zwischen den Bildern (a) und (b) ihren Inhalt, ohne dass ein Player geschlossen wurde.

![Grid nach dem Schließen, Downloads-Menü offen](../img/20261008_grid_nach_schliessen_b.png)

**P2/P3 – gleicher Stream in drei Playern:** Oben links steht der Name `namine_vanitas` im Overlay, das Video zeigt aber `fansly: namine_doll`. Das Downloadpanel ist unverändert, die Statuszeile bleibt bei „arabellaknight: Zu Live gesprungen“.

![Gleicher Stream in drei Playern, Downloadpanel steht](../img/20261008_grid_gleicher_stream_downloadpanel.png)

**P5/P6 – Web-UI:** DevTools zeigen 14 Aufrufe `POST /api/window-size` mit Status 400 (`app.js:285`). In der Karte `succuba_` steht `<a href="/tag/asian/">` als Text in der Beschreibung.

![Web-UI mit window-size-400-Fehlern und rohem HTML](../img/20261008_webui_window_size_400.png)

**P4 – Python-Prozesse:** 2 Hauptprozesse `-m src.player` (PID 15804 aktiv, 16216 mit 2 MB) und 12 Recorder für nur 6 Räume.

![Task-Manager: Python-Prozesse und Recorder](../img/20261008_taskmanager_python_recorder.png)

**P4 – ffmpeg-Prozesse:** 8 Vorschau-Prozesse (`low_delay`) und 6 Aufnahme-Prozesse.

![Task-Manager: ffmpeg-Vorschau und Aufnahme](../img/20261008_taskmanager_ffmpeg_vorschau_aufnahme.png)

**P1 – nach dem Schließen:** 7 ffmpeg-Aufnahmen laufen ohne App weiter (ca. 45 MBit/s Netzwerk).

![Task-Manager: ffmpeg-Waisen nach dem Schließen](../img/20261008_taskmanager_ffmpeg_waisen_nach_schliessen.png)

## 3. Abgleich mit den Todos

- Die Sitzungs-Todos (4 Stück: Suiten laufen lassen, Behauptungen prüfen, Screenshots analysieren, Bericht) sind erledigt.
- Die offenen Punkte aus `TODO.md` gehören nicht in diese Liste.
- Aus dieser Prüfung kommen P2 bis P9 neu dazu.

## 4. Testqualität: Regeln gegen falsche Tests

Grüne Tests beweisen nur, was sie wirklich prüfen. Für jede Korrektur gilt:

1. **Red-before-Green:** Der Test muss vor dem Fix fehlschlagen. Beim Prozess-Fix war er rot.
2. **Mutationsprobe:** Den Fix kurz absichtlich zurücknehmen, der Test muss dann rot werden.
3. **Negativprobe:** Ein falscher Eingabewert muss abgelehnt werden.
4. **Sichtbarer Endzustand:** Web-UI mit echtem Browser (Playwright). Flet lässt sich headless nicht abbilden, dort bleibt eine manuelle Gegenprobe (Karten und Prozesse im Task-Manager zählen).
5. **Erwartung aus der Anforderung ableiten**, nicht aus dem aktuellen Code kopieren.
6. Im Bericht trennen: automatisch geprüft und manuell geprüft.

## 5. Prüfung der vorhandenen Tests (08.10.2026)

Alle 105 pytest-Tests und der Verifier laufen grün. Folgende Schwächen sind aber belegt:

| # | Befund | Beleg | Korrektur |
| --- | --- | --- | --- |
| T1 | **Tautologie:** Der Test ersetzt `refresh_downloads` per `monkeypatch` durch eine eigene Funktion und prüft danach deren Ergebnis. Er testet nur sich selbst, nicht das Downloadpanel. | `test_player_grid_multi_stream.py:93-114` | Echte `refresh_downloads` aufrufen und die Panel-Werte prüfen, oder den Test entfernen (nach `alt/`-Regel archivieren) |
| T2 | **Tautologie:** `assert x is True or x == False` ist für jeden Wert wahr (bool). | `test_player_grid_multi_stream.py:85` | Konkreten Sollwert prüfen |
| T3 | **Zu schwache Prüfung:** Status 404 oder 400 gilt als bestanden. | `test_rcw4_web_api_preview.py:16` | Genauen Statuscode aus der Anforderung festlegen |
| T4 | **Lücke bei P2:** Die Remove-Tests nutzen nur gleich lange `entries` und `grid.controls` und prüfen nicht, welches Video auf welcher Karte liegt. Der Fehler aus dem Screenshot ist damit nicht abgedeckt. | `verify_player_grid.py:5213-5275` | Neuer Test mit ungleichen Längen und Prüfung von Karte → Quelle |
| T5 | **Flet komplett gemockt:** Der Verifier kann Key-Abgleich, Rendering und echte Video-Widgets nicht prüfen. | `verify_player_grid.py` | Manuelle Gegenprobe im echten Fenster einplanen |
| T6 | **Stilles Überspringen:** `conftest.py` überspringt Tests, deren Name `web`, `roomcards`, `headless` oder `dev_server` enthält, wenn Flask fehlt. Das kann auch Tests treffen, die kein Flask brauchen. Aktuell ist Flask installiert, die Gefahr betrifft andere Umgebungen (CI). | `conftest.py:19-24` | Nur nach tatsächlichem Flask-Import überspringen oder die Zahl der Skips im Lauf ausweisen |
| T7 | **Ohne Test:** `show_controls=False`, Tastatur-Shortcuts, Dialog „Aufnahme behalten?“, Retry der Videodauer, Hover-Vorschau der Roomcards in Flet. | siehe Abschnitt 1 | Tests nachziehen (Plan Schritt 8) |
| T8 | **Veraltete Zahl:** `RECENT_CHANGES.md:106` nennt „pytest (83 Tests)“, aktuell sind es 105 Tests. Eine Coverage-Messung gibt es nicht (die Zusage „100 % Abdeckung“ ist bereits aus `BUG_FIXES_AND_CHANGES_SUMMARY.md` entfernt). | `RECENT_CHANGES.md:106` | Zahl aktualisieren |
| T9 | **Mein neuer Test** (`test_terminate_process_tree.py`) nutzt einen Dummy-Prozess und kein echtes ffmpeg und ist nur unter Windows aktiv. | `tests/test_terminate_process_tree.py` | Mutationsprobe (Fix zurücknehmen → rot) und echter Ablauf manuell |

Nicht geprüft habe ich die übrigen Testdateien im Detail (z. B. `test_ui_improvements.py`, `verify_web_ui.py`). Eine Stichprobe auf Tautologien steht noch aus.

## 6. Plan (jeweils Red-Test, dann Fix, dann Verifier)

Alle Schritte folgen den Regeln aus Abschnitt 4. Jeder Schritt hat Hypothese, Abnahmekriterium und manuelle Gegenprobe. Offene Entscheidung des Nutzers: Schritt 5 (P7).

### Rollen und Modelle

| Rolle | Aufgabe | Empfehlung |
| --- | --- | --- |
| Reproduktion und Tests | Red-Tests schreiben, Logs und den 6300-Zeilen-Verifier lesen | Gemini Pro eignet sich wegen des großen Kontexts |
| Implementierung | Fixes in `src/` | Das Modell, das auch den Test geschrieben hat |
| Unabhängige Prüfung | Diff, Testqualität (T1–T9), Mutationsprobe | Ein anderes Modell als bei der Implementierung (Gemini Pro prüft, wenn Copilot implementiert, und umgekehrt) |
| Abnahme | Manuelle Gegenprobe im echten Fenster | Nutzer |

Die Zustimmung eines Modells gilt nie als Testbeleg, nur ausgeführte Tests und die manuelle Gegenprobe. Ich kann Gemini Pro nicht selbst aufrufen: Die Prüfung durch Gemini läuft in deinem eigenen Werkzeug, mit dem Diff und dieser Datei als Eingabe.

### Schritt 0 – Vorbereitung

- Der Arbeitsstand liegt auf `main` (ungestagte Doku-Änderungen, `player_state_mixin.py`, neuer Test, 2 gestagte Renames). Vor jedem Commit den Branch `fix/grid-und-prozesse-20261008` anlegen, nichts auf `main` committen.
- `git diff` ansehen und die Dateien den 6 Commits unten zuordnen.
- Basislauf vor weiteren Änderungen: `tests\run_headless_checks.ps1` (kein Fehlerstand, gegen den spätere Läufe verglichen werden).

### Schritte

**1. P2 – Grid zeigt falsche Karten & Schließverhalten** (Aufwand mittel)

- **Geklärtes Wunschergebnis (Interview 08.10.):**
  - **Grid-Schrumpfen:** Beim Schließen eines Players schrumpft das Grid und die Karte wird komplett entfernt (Option 2).
  - **Bestätigungs-Dialog:** Es erscheint der Dialog zur Abfrage („Speichern“ vs. „Löschen“).
  - **Physikalisches Löschen:** Bei Auswahl von „Löschen“ muss die temporäre/aufgezeichnete Videodatei unwiderruflich physikalisch vom Dateisystem entfernt werden (Bugfix: physikalisches Löschen funktionierte bisher nicht verlässlich).
  - **Speichern:** Bei Auswahl von „Speichern“ bleibt die Datei im Aufnahmeordner erhalten.
- Hypothesen: (a) `_remove_entry_from_layout` verändert `entries` und `grid.controls` bei ungleicher Länge unterschiedlich. (b) Flet gleicht Karten mit festem `key` nach dem Austausch ohne `grid.update()` falsch ab. (c) Der Runtime-Restore (0,3 s Verzögerung) setzt die falsche Quelle. (d) `add_sources` lässt Duplikate zu.
- Reproduktion zuerst: Test mit 6 Einträgen und ungleichen Längen, Prüfung Karte → Quelle (Red). Zusätzlich ein kleines Flet-Skript mit echtem Flet 0.85.3, das Karten mit Keys tauscht, um (b) zu belegen oder auszuschließen. Das braucht ein sichtbares Fenster und läuft nur manuell auf deinem Rechner.
- Fix: `grid.controls` nach dem Entfernen aus `entries` neu aufbauen (gleiche Kartenobjekte, keine Neustarts), `grid.update()`, Duplikat-Schutz in `add_sources` sowie physikalisches Löschen bei Klick auf „Löschen“ sicherstellen.
- Abnahme: Test rot → grün, Mutationsprobe, `verify_player_grid.py` ALL PASS, die Remove-Tests (`:5213-5275`) bleiben grün.
- Manuelle Gegenprobe: 6 Player laden, 2 schließen, Kartenzahl, Namen und Videos stimmen, Statuszeile = sichtbare Karten. Zusätzlich P1: App schließen, im Task-Manager dürfen keine `ffmpeg.exe` und keine `--run-recorder`-Prozesse übrig sein.

**2. P4 – Doppelte Recorder** (Aufwand mittel)

- Hypothesen: (a) Auto-Aufnahme und manueller Start laufen unabhängig. (b) Nach dem Schließen wird dieselbe Quelle neu geladen und neu aufgenommen. (c) `_check_download_queue` startet wartende Jobs doppelt.
- Reproduktion: `player_flow.log` pro Raum auf `download_job_registered` auswerten und Zeitachse erstellen. Test: zweimal derselbe Raum → nur ein Job.
- Fix: Duplikat-Schutz pro Raum beim Start (`_find_active_download` verwenden).
- Abnahme: Test rot → grün, pro Raum genau ein Recorder und ein ffmpeg.
- Manuelle Gegenprobe: 6 Räume aufnehmen, Task-Manager zählt 6 Recorder und 6 ffmpeg.

**3. P3 – Downloadpanel hängt** (Aufwand niedrig)

- Hypothese: Folge von P2 oder P4. Falls nicht, wirft `refresh_downloads` still eine Exception, die `_download_refresh_loop` mit `append_runtime_log` verschluckt.
- Vorgehen: Nach Schritt 1 und 2 neu prüfen, ohne zusätzlichen Code. Nur bei Fortbestehen: Fehler sichtbar loggen, einzelne Aufrufe im Loop absichern, Test mit einem fehlerwerfenden Aufruf.
- Abnahme: Panel aktualisiert sich nach dem Schließen mehrerer Player weiter.

**4. P5, P6 – Web-UI** (Aufwand niedrig)

- P5: Debounce für `saveWindowSize` (`app.js:281, 295`) und keine Anfrage unter 800 × 600. P6: HTML im `subject` bereinigen (serverseitig in `roomlist_client.py`, beim Rendern bleibt `textContent`).
- Abnahme: Playwright-Test zählt die Anfragen (keine 400) und prüft den sichtbaren Text ohne `<a href`. Negativprobe: Breite 700 wird nicht gesendet.

**5. P7 – Warteschlange** (Entscheidung getroffen)

- **Geklärte Entscheidung (Interview 08.10.):** Option B – Warteschlange im Code komplett entfernen (`MAX_CONCURRENT_DOWNLOADS = 3` und `_check_download_queue` auflösen), sodass unbegrenzt parallele Downloads/Aufnahmen ohne künstliches Limit starten. Code wird an Doku angepasst.

**6. P8 – Doku** (Aufwand niedrig)

- Runbook-Zeile 128, `RECENT_CHANGES.md` (29.09., 08.10.), `IMPROVEMENT_GUIDE.md` per `git mv` nach `alt/unused_src_20261008/docs/active/` mit README-Eintrag, 2 fehlende `alt/`-READMEs, 10 Docstrings, Testzahlen (T8).
- Abnahme: Link-Check ohne tote Links, Docstring-Scan ohne Lücken.

**7. Testkorrekturen** (Aufwand niedrig)

- T1, T2, T3 und T6 beheben, Stichprobe der übrigen Testdateien auf Tautologien, Mutationsprobe für T9.
- Abnahme: Jede geänderte Prüfung schlägt bei absichtlich falschem Verhalten fehl.

**8. Tests nachziehen (T7)** (Aufwand mittel)

- `show_controls=False`, Tastatur-Shortcuts, Dialog „Aufnahme behalten?“, Retry der Videodauer (nur falls gewünscht).

**9. Abschluss**

- `tests\run_headless_checks.ps1` mit 4 × `CHECKPOINT PASS` in `tests\last_headless_run.log`, manuelle Gegenprobe, Bericht mit der Trennung automatisch/manuell.

### Commit-Aufteilung (Branch `fix/grid-und-prozesse-20261008`, nicht auf `main`)

1. `Fix ffmpeg-Prozesse beim Beenden` (P1 mit Test)
2. `Fix Grid-Karten nach dem Schließen` (P2)
3. `Fix doppelte Recorder` (P4, ggf. P3)
4. `Fix Web-UI window-size und subject` (P5, P6)
5. `Korrigiere Tests` (T1–T3, T6, T9)
6. `Aktualisiere Dokumentation` (P7, P8, diese Datei, Bilder)

## 7. Offene Grenzen

Nicht verifiziert sind das echte Fenster-Rendering von Flet, echte Chaturbate-Streams, die gebaute EXE und DIST2.
