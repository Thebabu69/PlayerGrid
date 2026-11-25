# TODO Copilot Runbook

Dieses Dokument ist die **einzige ausfuehrliche TODO-Quelle** fuer die weitere Arbeit.

- `TODO.md` ist nur die kompakte Kurzfassung.
- `alt\TODO_PLAN.md` und `alt\TODO_EVALUATION.md` bleiben archivierte Referenz-/Entscheidungsdokumente und werden **nicht** mehr als laufende TODO-Boards gepflegt.
- **Erledigte Punkte sind ausgelagert** (2026-08-19, auf Nutzerwunsch: nur aktive
  Punkte bleiben hier): Punkte 1-15 und 20-27 der ehemaligen Rest-Roadmap sowie
  alle abgeschlossenen Lanes (RCW1-4, PX3, DL1, DL3) stehen jetzt in
  `docs/archive/snapshots/todo_runbook_erledigte_20260819.md`
  (bzw. bereits vorher in `docs/archive/snapshots/todo_runbook_details_archive_20260718.md`).

## Ziel

Das Endziel bleibt eine standalone `dist\PlayerGrid.exe`, in der:

1. der Player startbar ist,
2. die Roomcard-Liste startbar ist,
3. aktive Rooms suchbar sind,
4. Streams live in den Player geoeffnet werden koennen,
5. und der Download-Flow aus der gepackten App heraus funktioniert.

## Aktueller Stand

### Bereits erledigt

Punkte 1-15 und 20-27 sowie die Lanes RCW1-4, PX3, DL1, DL3, interaktive Soll-Spezifikation (`FUNKTIONALE_ANFORDERUNGEN.md`), Entwicklungsplan (`UMSETZUNGSPLAN.md`) — siehe
`docs/archive/snapshots/todo_runbook_erledigte_20260819.md` und
`docs/archive/snapshots/todo_runbook_details_archive_20260718.md`.

### Aktive Rest-Roadmap (Prioritätsreihenfolge gemäß UMSETZUNGSPLAN.md)

 1. **P2 – Grid-Karten & Schließverhalten:** Grid-Schrumpfen, Bestätigungsdialog „Speichern vs. Löschen“, physikalisches Löschen der Videodatei (`FA-PL-04`, `FA-PL-26`).
 2. **P4 – Doppelte Recorder auflösen:** Duplikat-Schutz pro Raum (`FA-DL-08`).
 3. **P1 & FA-DL-18b – Prozess-Shutdown & Metadaten:** Lückenloses Beenden aller Prozessbäume (`taskkill /T /F`) und Metadaten-Finalisierung (Dateigröße, Spieldauer, Zeitstempel).
 4. **P3 – Downloadpanel-Refresh:** Stabilisierung der Panel-Aktualisierung nach Player-Schließen.
 5. **P7 – Warteschlange auflösen:** Deaktivierung von `MAX_CONCURRENT_DOWNLOADS = 3` für unbegrenzte Downloads (`FA-DL-11`).
 6. **P5, P6 – Web-UI Fixes:** Window-Size Debounce & Subject-HTML-Bereinigung (`FA-RC-18`, `FA-RC-21`).
 7. **Testsuite-Bereinigung & Release-Garantie:** Headless-Suite (`tests/run_headless_checks.ps1`) 100% grün.

**Kontext:** Punkt 15 (silence-detection) und Punkt 20 (freeze-detection) wurden mit Abort-Logik implementiert, aber der Nutzer-Use-Case erfordert ein anderes Modell: Downloads sollen NICHT abbrechen, wenn die Person das Zimmer kurz verlässt (führt zu Stille/Freeze). Stattdessen: Logging der Events, dann nachträgliches Schneiden.

**Abort wurde deaktiviert:** `src/runtime/settings.py` — beide `*_detection_enabled` auf `False` gesetzt (2026-08-17). Logging der `silence_detected` und `freeze_detected` Events nach `data/download_errors.log` funktioniert trotzdem (nur `error_type: "silence_abort"` und `"freeze_abort"` würden nie geschrieben).

**Umgesetzt:** `src/runtime/video_trim.py` bietet:

1. **Log-Parser** — Liest `data/download_errors.log` (JSON, zeilenweise), extrahiert `silence_detected` und `freeze_detected` Events für ein gegebenes Video
2. **Timeline-Generator** — Konvertiert Events in Schnitt-Punkte:
   - Input: `[{silence_start: 1234.5, silence_end: 1264.8, duration: 30.3}, ...]`
   - Output: Liste von Sequenzen, die **entfernt** werden sollen (z.B. `[(1234.5, 1264.8), ...]`)
   - Logik: Wenn `duration >= silence_threshold` (default 30s) oder `duration >= freeze_threshold` (default 120s), in die Schnitt-Liste
   - Edge Cases: Überlappende Events zusammenmergen, Sequenzen < 1s Länge verwerfen
3. **FFmpeg concat-Wrapper** — Schneidet die Sequenzen mittels `-c copy` (verlustfrei, schnell):
   - Für jede Sequenz, die **behalten** wird: `ffmpeg -i input.mkv -ss START -to END -c copy segment.mkv`
   - Concat-Demuxer: Alle Segmente in eine `filelist.txt` schreiben, dann `ffmpeg -f concat -i filelist.txt -c copy output.mkv`
   - Performance: ~30–60s pro 2h Video (wegen `-c copy`, kein Re-Encode nötig)
4. **CLI-Interface** (`argparse`):

   ```bash
   python -m src.runtime.video_trim \
     --input <video.mkv> \
     --log <error_log.json> \
     --silence-threshold <30> \
     --freeze-threshold <120> \
     --output <trimmed.mkv> \
     [--dry-run]  # optional: zeige nur, was geschnitten würde
   ```

5. **Optionale Features** (Nutzer-Entscheidung):
   - `--aggressive` (alle Events mit duration > 5s entfernen, auch wenn unter Schwelle)
   - `--conservative` (nur Events > 2x Schwelle)
   - `--preview` (zeige Schnitt-Punkte in Sekunden ohne ffmpeg auszuführen)

**Zieldateien:**

- `src/runtime/video_trim.py` — Parser, Intervall-Generator, Dry-Run/Preview und FFmpeg-Wrapper
- `tests/test_video_trim.py` — Schwellen-, Merge-, Filter- und Fehlerfalltests
- Optional: `src/player/player_video_trim_dialog.py` — Flet-Dialog für UI-Integration (später)

**Verifikationskommandos:**

```bash
# Syntax
python -m py_compile src/runtime/video_trim.py

# Tests
python tests/test_video_trim.py

# CLI-Test mit Mock-Log
python -m src.runtime.video_trim \
  --input /tmp/test_video.mkv \
  --log /tmp/test_errors.log \
  --dry-run
```

**Test-Szenarien (mindestens):**

1. Video mit 1 Stille-Block > Schwelle → 2 Segmente ausgeben
2. Video mit 3 Stille-Blöcken (1 über, 2 unter Schwelle) → 4 Segmente ausgeben
3. Überlappende Events (z.B. Stille 10–30s, Freeze 25–35s) → zusammenmergen auf 10–35s
4. Leer-Log oder fehlende Log-Datei → Fehlerbehandlung, kein Crash
5. Video kürzer als erste Schnitt-Stelle → Edge Case, kein Crash
6. `--dry-run` zeigt nur Punkte, führt ffmpeg nicht aus

**Abhängigkeiten:**

- `ffmpeg` muss verfügbar sein (wie in Download-Flow)
- `data/download_errors.log` muss existieren und lesbar sein
- JSON-Format in Log muss der Struktur von Punkt 15/20 entsprechen

**Nicht in Scope (vorerst):**

- Audio-Normalisierung nach dem Schnitt (braucht Re-Encode, zu komplex)
- Real-time UI während des Schneidens (CLI first, UI später)
- Support für andere Video-Container als .mkv (später verallgemernbar)

**Verbleibende Integration:** Events müssen einen Pfad zur konkreten Aufnahme enthalten
(`source`, `input`, `video`, `file`, `path` oder `output_file`). Der HLS-/Video-Downloader
schreibt diesen Pfad bereits. Für generische URL-Aufnahmen darf der Trim-Aufruf daher
nicht anhand einer URL geraten. Der generische Recorder schreibt den Ausgabepfad
für Silence-/Freeze-Events inzwischen explizit; separate Bildintervalle werden
zusätzlich als `media_image_detected` mit relativen Playerpositionen protokolliert,
wenn diese Position beim Medienwechsel verfügbar ist.

**Geplanter Ablauf (Nutzer):**

1. Download lädt Video (jetzt ohne Abort) → `.mkv` + Events in `error_log.json`
2. Nutzer startet: `python -m src.runtime.video_trim --input video.mkv --log error_log.json --output trimmed.mkv`
3. Tool schneidet automatisch → `trimmed.mkv` ohne tote Sequenzen
4. (Optional später) Dialog in Player-UI zum Starten des Tools

**Priorität:** Nach Punkt 17 (favorite-markieren-player), aber vor DIST2.

 1. **DIST2 (Abschließend — immer letzter Punkt, siehe Sonderstatus)**

### Sonderstatus

- RL2 bleibt vorerst **deferred**.
- DIST2B ist **external/manual** und findet per Nutzer-Entscheidung **erst nach Abschluss aller Feature-Lanes** statt. DIST2 darf in keiner Liste vor den Feature-Lanes geführt oder vorgeschlagen werden.
- RCW1–RCW3 sind abgeschlossen; aktive Arbeit ist die Post-Gate-Serie (oben).

## Arbeitsregeln

1. Immer nur **eine** aktive Implementierungs-Lane gleichzeitig.
2. Keine Refactorings ausserhalb des aktuellen Scopes.
3. Deutsche UI-Texte beibehalten.
4. Bestehende Helper wiederverwenden statt neue Parallel-Logik einzufuehren.
5. Nach jeder Lane: technische Checks, funktionaler Check, mindestens ein Fehlerfall.
6. Plan-/Status-Sync bei **jedem Lane-Wechsel**, nicht nur am Tagesende.
7. Eine Lane darf erst auf **Done** gehen, wenn der Chat-Agent die Umsetzung explizit pruefen konnte oder die Lane klar als external/manual blockiert dokumentiert ist.
8. DIST2 bleibt ein harter Release-Gate und ist kein normaler "nice to have"-Punkt — er kommt aber per Nutzer-Entscheidung **immer zuletzt** und wird nicht vorzeitig vorgeschlagen.
9. **Zieldateien-Pflicht:** Jeder neue Task/Prompt muss die exakten Zieldateien mit aktuellem `src/`-Pfad nennen. Vor Ausfuehrung eines Prompts sind die genannten Pfade gegen den aktuellen Code-Stand zu pruefen (Refactorings machen alte Pfadangaben ungueltig). Referenzen auf `player_grid.py` ohne Verzeichnis stammen aus der Zeit vor dem Refactoring und meinen heute die Mixins unter `src/player/`.
10. **Task-Template (Pflichtfelder):** Kontext (was existiert) / Ziel (was soll anders sein) / Constraints (was darf sich nicht aendern) / exakte Zieldateien / Verifikationskommandos. Tasks ohne diese Felder werden nicht gestartet, sondern erst nachgeschaerft.
11. **Prompt-Template-Pflicht:** Jeder Prompt in `docs/prompts/` (Ordner existiert nicht mehr; Prompts liegen in `docs/archive/prompts_responses/prompts/`) folgt `docs/prompts/_TEMPLATE.md` (Bloecke A–E). Start-Prozedur (A), Abschluss-Prozedur (D) und Abbruchregel (E) werden woertlich uebernommen und duerfen nicht gekuerzt werden. Prompts ohne Zieldateien-Block sind ungueltig und werden vor Ausfuehrung nachgeschaerft.
12. **Offene-Rueckfragen-Pflicht:** Wenn eine Antwort in `docs/archive/prompts_responses/claude_responses/*.txt` eine Rueckfrage an den Nutzer enthaelt (z.B. "Soll ich X oder Y?"), muss diese Rueckfrage noch am selben Tag als expliziter Blocker in den zugehoerigen Lane-/Task-Eintrag dieses Runbooks uebernommen werden (Format: "Offene Rueckfrage aus `<response-datei>`: ..."). Die Lane bleibt `Pending`/`Blocked`, bis die Rueckfrage beantwortet ist — sie darf nicht stillschweigend liegen bleiben, bis sie zufaellig bei einer spaeteren, unabhaengigen Untersuchung wieder auftaucht (siehe G3_video_del_integration: Rueckfrage vom 2026-07-10 blieb bis 2026-07-16 unbeantwortet liegen).

## Feste Produktentscheidungen

Diese Entscheidungen sind bereits getroffen und gelten fuer die naechsten Lanes:

1. **PX3 Scope:** Quelltyp plus kurzer Status, zusaetzlich Host und aktiver Download-Status, aber kompakt.
2. **PX3 Layout:** Mini-Details immer sichtbar, nicht hinter Toggle/Menu verstecken.
3. **DL1 v1:** Minimaler Dialog zuerst: Strategie, Zielpfad, optionaler Dateiname.
4. **DL1 Fehlerverhalten:** Hart blockieren nur wenn kein nutzbarer Runner existiert; sonst klare Warnung bei gueltigem Fallback.
5. **DL3 v1 UI:** Erst einfache "Log-Datei oeffnen"-Aktion.
6. **DL3 Prioritaet:** Downloader-Run-Logs zuerst anbinden.
7. **Gate-Strenge:** Ein negativer Testfall pro Slice ist Pflicht.
8. **Sync-Cadence:** Sync bei jedem Lane-Wechsel.
9. **Player-Scope:** Der Player bleibt in Flet.
10. **Roomcards-Scope:** Die Roomcards duerfen als separate Web-/HTML-UI umgesetzt werden.
11. **Preview-Rooms-Modell:** Roomcard-Preview bleibt bildbasiert ueber JPEG-Frames, kein echter Video-Container in den Cards.
12. **Hybrid-v1:** Erst getrennte Roomcards-UI mit klarer Handoff-Schnittstelle; keine Vollmigration der Gesamt-App.
13. **Roomcards-Web-Wechsel (offen):** Ziel ist, die Flet-`RoomcardsBrowser`-Variante (`src/roomcards/browser.py` + Mixins) zugunsten der Web-UI (`src/roomcards/web/`, `web_server.py`, `web_api.py`) abzuloesen, sobald die Web-App feature-vollstaendig ist. Der interaktive Menue-Weg wurde bereits 2026-08-18 auf Web-UI umgestellt (siehe archivierter Punkt 22). **Nachtrag 2026-08-19 (Nutzer-Entscheidung):** `--open-roomcards`-CLI-Flag oeffnet jetzt ebenfalls per Default die Web-UI (`--roomcards-web` ist fuer diesen Pfad seither ein no-op) — `main()` in `src/player/__main__.py` setzt `embedded_roomcards_web=True` sobald `--open-roomcards` gesetzt ist. `open_roomcards_dialog()` (Flet) bleibt vollstaendig im Code als bewusster Fallback erhalten, wird aber nur noch ueber den DIST2-Selbsttest ausgeloest — dort jetzt zusaetzlich (nicht ersatzweise) ein Web-UI-Check (`roomcards_web_ui`-Evidenz). Der Flet-Pfad ganz entfernen ist weiterhin **nicht vollzogen** und bewusst nicht geplant, solange er als Fallback dienen soll.

## Feature-Luecken Web-UI vs. Flet (Statusprüfung 2026-09-07)

Die alte Audit-Liste darunter war teilweise überholt. Vor einer weiteren
Umsetzung wurde der produktive Pfad `src/roomcards/web/index.html` +
`web/static/app.js` erneut gegen die Flet-Funktionen geprüft. Bereits
vorhanden und damit **nicht mehr offen** sind:

- Favoritenverwaltung und Favoriten-Live/Offline-Tabs
- ähnliche Rooms
- Hover-Preview mit MJPEG-Verbindungsabbau
- alle konfigurierten Tag-Chips mit aktivem Zustand
- persistierte Web-Filter und automatischer Refresh
- Feed-Overrides, Startfilter und eingebetteter Handoff über den Main-App-
  Inbox
- Fehler-/Leertreffer-Anzeige mit Beibehaltung des letzten Stands bei echten
  Abruffehlern

Bewusst nicht erneut eingebaut wird die Downloadordner-Auswahl in der
Roomcards-Webseite: Downloads verwenden den gemeinsamen Settings-Store und
werden über das Downloads-Menü der Haupt-App konfiguriert. Der API-Endpunkt
bleibt für eigenständige Nutzung vorhanden. Die verbleibenden echten
Paritätsaufgaben sind daher vor allem die Übersetzung einzelner Web-API-
Fehlermeldungen und ein externer Frozen-/Clean-Windows-Nachweis, nicht die
grundlegenden Roomcards-Funktionen.

Die ursprüngliche Detail-Liste bleibt darunter als historische Auditspur
erhalten; ihre Nachaudit-Markierungen sind nicht mehr der aktuelle Status.

Grep-Vergleich `src/roomcards/web*` gegen `src/roomcards/browser*.py`. Komplett fehlend:

1. ~~Preview/JPEG-Streamer bei Hover~~ **(Korrektur 2026-08-19: Audit war veraltet — `/preview/<room>` (web_api.py) + Hover-Listener in app.js existieren bereits.** War aber praktisch unbenutzbar: `preview.src` wurde beim Karten-Bau sofort gesetzt statt erst bei `mouseenter` (laedt fuer jede sichtbare Karte, nicht nur bei Hover), und `app.run()` lief ohne `threaded=True` — eine einzige offene MJPEG-Verbindung (jeder Favorit im sichtbaren Grid) blockierte dann jeden weiteren Request der Seite (leere schwarze Seite, keine Buttons reagieren, kein Reload moeglich). Beides gefixt: `web_server.py::app.run(..., threaded=True)`, `app.js` setzt/entfernt `preview.src` jetzt bei mouseenter/mouseleave.)\*\*
2. Favoriten-Management (`browser_actions.py:220-302` — Toggle/Filter/Offline-Lookup) — in Web nicht vorhanden. **(Nachaudit: weiterhin offen.)**
3. Vier Tabs all/activity/favorites_live/favorites_offline (`browser.py:51-56`) — Web hat nur eine View. **(Nachaudit: weiterhin offen.)**
4. "Ähnliche Rooms" (`browser_actions.py:451-571`, Tag/Keyword-Ähnlichkeit) — fehlt komplett. **(Nachaudit: weiterhin offen.)**
5. Download-Verzeichnis-Wahl per UI — `web_api.py`-Endpoint nur lesend, kein FolderPicker/Speichern. **(Nachaudit: weiterhin offen, `/api/download-dir` nur GET.)**
6. 30 vordefinierte Tag-Chips mit visuellem An/Aus-State (`browser.py:19-50, 199-214`) — Web hat nur 3 Tags/Karte ohne State-Feedback. **(Nachaudit: Luecke groesser als urspruenglich dokumentiert — nicht 12, sondern nur 3 Tags/Karte.)**
7. Embedded-Einbindung im Main-Flow — Flet ueber `--open-roomcards`/`--roomcards-only` mit Callbacks in `src/player/__main__.py:159-187` verdrahtet; Web laeuft bislang nur als eigenstaendiger `--roomcards-web`-Standalone-Launcher. **(Nachaudit: weiterhin offen.)**

Vorhanden, aber unvollstaendig:

1. Settings-Persistenz — Flet speichert in `.app_settings.json`; das produktiv ausgelieferte `web/index.html` + `web/static/app.js` (siehe `docs/archive/rcw_architecture/RCW2_IMPLEMENTATION.md`, ✅ Completed 2026-07-10, Commit `241cfbe`) hat 0 Persistenz. **(Korrektur 2026-07-18: die urspruengliche Formulierung "nutzt nur `localStorage`" bezog sich vermutlich auf `web_ui/roomcards_ui.html` — siehe "Offene Klaerungsfrage" unten, dort ist die Bewertung unklar. Fuer die tatsaechlich von `web_server.py` ausgelieferte Variante gilt: keine Persistenz.)**
2. Extra-Tags-Parsing — Flet dedupliziert (`browser_fetch.py:55-71`), Web macht nur einfaches `split(',')`. **(Nachaudit: weiterhin offen, unveraendert.)**
3. Auto-Refresh — kein periodischer Voll-Reload der Datenliste wie in Flet. **(Nachaudit: weiterhin offen.)**
4. Room-Link oeffnen — Web-Prototyp oeffnet ohne Status-Feedback wie in Flet. **(Nachaudit: weiterhin offen.)**
5. Feed-Overrides (`room_url`/`playback_source`/`download_source`) — Logik existiert in `web/static/app.js:135-144` und funktioniert dort. **(Entschieden 2026-07-18: `web/index.html`+`app.js` ist kanonisch, siehe Entscheidung unten — Punkt gilt damit als erledigt. `rcw4_prompts/phase1_3_...md` ist entsprechend umzuschreiben, da dort noch faelschlich `roomcards_ui.html` als Merge-Ziel genannt wird.)**
6. Fehler-/Leertreffer-Handling — Flet hat differenzierte Statusmeldungen inkl. "letzter Stand wird angezeigt"; Web zeigt nur generisches "Keine Roomcards gefunden" (`app.js:60-71`). **(Nachaudit: weiterhin offen.)**
7. Deutsche UI-Texte — in den HTML-Views vorhanden, aber `web_api.py`-Fehlermeldungen sind auf Englisch, z.B. Z.106, 114, 124 (Verstoss gegen CLAUDE.md-Konvention). **(Nachaudit: weiterhin offen, mit Zeilenreferenzen bestaetigt.)**
8. Fenstergroessen-Anpassung — `_roomcards_dialog_size()` (Flet, dynamisch 640×480–1600×920) hat kein Web-Aequivalent (Browser-Standardgroesse). **(Nachaudit: unveraendert, gilt als Browser-Kontext-Limitation, nicht als Muss-Fix.)**

Bereits vorhandene Planung — vor dem Nachaudit übersehen, jetzt nachgetragen:

`docs/active/rcw4_prompts/` enthaelt bereits eine detaillierte, phasenweise Prompt-Planung fuer genau diese Lane (Phase 0 Grundlage: Embedded-Einbindung, Settings-Persistenz, Tests; Phase 1 Kernfunktionen; Phase 2 Sekundaer; Phase 3 Preview-Streamer; Phase 4 Politur), siehe `docs/active/rcw4_prompts/INDEX.md`. Diese Planung deckt die meisten der 15 Luecken bereits mit priorisierten Einzel-Prompts ab und sollte als Ausgangspunkt fuer die Lane dienen statt einer neuen Reihenfolge. Neue Nachaudit-Funde unten ergaenzen diese Planung, ersetzen sie nicht.

Neu im Nachaudit 2026-07-18 gefunden (nicht in den 15 urspruenglichen Luecken und nicht in `rcw4_prompts/` enthalten):

- **A. Packaging bindet Web-Assets nicht ein:** `build_player_exe.ps1:51-62` bündelt `src/roomcards/web/` nicht — PyInstaller erfasst per `--collect-all` nur Python-Pakete, keine statischen Assets. **Einordnung korrigiert 2026-07-18:** Das ist kein Blocker fuer den Start der Feature-Lane, sondern ein DIST2/Packaging-Thema (Punkt 19 "DIST2 (Abschließend)", Clean-Windows-Validation) — der Build laeuft laut Runbook ohnehin erst am Ende. Muss vor DIST2/DIST2B behoben sein, nicht vor Beginn dieser Lane.
- **B. `tag_match_mode` verloren:** ~~`web_api.py` `/api/rooms` ignoriert den Parameter~~ — **behoben, siehe archivierter Punkt 21.**
- **C. Start-Filter gehen verloren:** ~~`web_launcher.py:15-29`...~~ — **behoben, siehe archivierter Punkt 21.**
- **D. Keine Testabdeckung im Haupt-Testlauf:** `tests/test_web_api.py` und `tests/e2e/test_web_api_e2e.py` existieren, aber `tests/verify_player_grid.py` (der laut `CLAUDE.md` massgebliche Regressionslauf) hat null Web-API-Tests. Deckt sich mit `rcw4_prompts` Phase 0, Punkt 0.3 — dort bereits als Task erfasst.
- **E. Asset-Pfadaufloesung im gefrorenen Zustand ungeprueft:** `web_server.py:13` nutzt `RESOURCE_DIR/"src"/"roomcards"/"web"` — im PyInstaller-Kontext bisher nicht verifiziert; haengt an Punkt A und ist damit ebenfalls ein DIST2-Thema, kein Lane-Start-Blocker.

**Entscheidung (Nutzer, 2026-07-18): `src/roomcards/web/index.html` + `web/static/app.js` ist die kanonische Web-Variante.** Begruendung: einzige Variante, die von `web_server.py` (Route `/`, genutzt ueber `--roomcards-web`/`web_launcher.py`) tatsaechlich production-maessig ausgeliefert wird, und als abgeschlossenes RCW2-Ergebnis dokumentiert (`docs/archive/rcw_architecture/RCW2_IMPLEMENTATION.md`, ✅ Completed 2026-07-10, Commit `241cfbe`).

Damit verbundene Folgeaufgaben (Teil der Lane, vor der eigentlichen Feature-Arbeit):

- ~~`src/roomcards/web_ui/roomcards_ui.html` + `src/roomcards/dev_server.py`...~~ — **erledigt (2026-08-19):** beide archiviert nach `alt/unused_src_20260819/roomcards/` (Nutzer nutzte den Hot-Reload-Workflow für den abgelösten Prototyp nicht). Details: `alt/unused_src_20260819/README.md`. Falls spaeter Hot-Reload fuer die kanonische `web/`-Variante gebraucht wird, muesste `dev_server.py` neu auf `web/` statt `web_ui/` ausgerichtet werden.
- `docs/active/rcw4_prompts/phase1_3_...md` (Feed-Overrides) referenziert noch `roomcards_ui.html` als Merge-Ziel und muss auf `app.js`/`index.html` umgeschrieben werden.
- Punkt 8 (Settings-Persistenz) und Punkt 12 (Feed-Overrides) der Feature-Luecken-Liste oben gelten damit eindeutig fuer `web/index.html`+`app.js`: Punkt 8 bleibt offen (0 Persistenz), Punkt 12 gilt als erledigt (Feed-Overrides funktionieren dort bereits).

**Stand `roomcards_state.py` und Geschwister-Dateien (zusammengefasst, Details in `docs/archive/snapshots/todo_runbook_erledigte_20260819.md` bei Punkt 14/23 sowie in `docs/archive/reviews/REVIEW_RESULTS_20260819.md`):** `roomcards_bridge.py`, `roomcards_fetch.py`, `roomcards_render.py`, `roomcards_browser.py` liegen seit 2026-08-18 in `alt/unused_src_20260818/roomcards/` (waren defekter Flet-Stub mit AttributeError-Risiko). `roomcards_state.py` bleibt in `src/roomcards/` — wird von `web_api.py`, `browser.py`, `browser_fetch.py`, `browser_settings.py` importiert. **Nachtrag Review 2026-08-19:** die Klasse `RoomcardsState` selbst wird aber nirgends instanziiert (nur Modul-Konstanten daraus werden importiert) — im Code jetzt mit `# Wird aktuell nicht genutzt.` markiert, siehe `docs/archive/reviews/REVIEW_RESULTS_20260819.md`.

Fazit (aktualisiert 2026-08-19): Web-UI ist weiterhin kein Feature-paritaetischer Ersatz. Von den 15 urspruenglichen Luecken bestehen 12 weiterhin offen (B/C oben inzwischen behoben, 12/Feed-Overrides gilt als erledigt, 8/Settings-Persistenz bleibt offen). Fuer die Lane-Planung gilt `docs/active/rcw4_prompts/` als bestehende Grundlage; A und E betreffen DIST2 und sind kein Start-Blocker fuer die Feature-Lane. Kanonische HTML-Variante ist entschieden (`web/index.html`+`app.js`).

## Bekannte Testgrenzen (strukturell, nicht durch mehr Tests behebbar)

Festgehalten am 2026-08-19, damit das nicht wieder vergessen und muehsam neu
entdeckt wird (Nutzer-Anlass: "der Ton hat lange nicht funktioniert" — die
Frage war, warum Tests das nicht gefunden haben).

`tests/verify_player_grid.py` (240 Faelle) mockt `flet`/`flet_video`
komplett weg (`sys.modules["flet_video"] = ...` beim Import). `tests/
verify_web_ui.py` (neu, 2026-08-19) rendert zwar echtes HTML/JS der
Roomcards-Web-UI in einem echten Browser, aber das deckt nur diese eine
Oberflaeche ab. Zwei Kategorien bleiben dadurch in beiden Suiten strukturell
ungetestet — nicht aus Nachlaessigkeit, sondern weil eine Verifikation echte
Hardware/echte externe Prozesse braeuchte, die in einer Sandbox/CI-Umgebung
nicht existieren:

1. **Tatsaechliche Audiowiedergabe.** 7 Tests pruefen die Lautstaerke-/Stumm-
   _Logik_ (`_test_toggle_player_mute_updates_entry_state` etc. — wird der
   richtige Wert auf dem Mock-Video-Control gesetzt). Keiner prueft, ob Flet/
   flet_video diesen Wert tatsaechlich an ein echtes Audio-Backend
   durchreicht und Ton aus den Lautsprechern kommt — das ist mit keinem
   Python- oder Browser-Test automatisierbar, nur durch manuelles Hoeren auf
   einer echten Maschine mit echter Wiedergabe.
2. **Echte Download-/Aufnahme-Prozesse.** 68 Download-bezogene Tests decken
   Zustandsuebergaenge, CLI-Argumente, Panel-UI ab — alle mit gemocktem
   `subprocess.Popen`. Keiner startet echtes yt-dlp/ffmpeg und prueft, ob am
   Ende eine valide Datei entsteht. Braucht echtes Netzwerk + installierte
   Tools; in der Sandbox, in der `verify_player_grid.py`/`verify_web_ui.py`
   laufen, ist beides nicht vorhanden.

Für beide Kategorien: beim naechsten manuellen Testlauf auf der echten
Windows-Maschine (nicht nur `verify_player_grid.py`/`verify_web_ui.py`
laufen lassen) gezielt gegenpruefen, nicht als "durch Tests abgedeckt"
annehmen, nur weil die Logik drumherum getestet ist.

## Standard-Gates pro Lane

### 1. Technisch

- Keine neuen Errors.
- Syntaxcheck fuer betroffene Python-Dateien erfolgreich.
- Vorhandene Headless-Checks fuer die betroffenen Flows bleiben gruen.

### 2. Funktional

- Hauptfluss getestet.
- Mindestens ein Fehlerfall getestet.
- Bestehende benachbarte UI-Flaechen bleiben benutzbar.

### 3. Abschluss

- Scope eingehalten.
- Chat-Agent-Pruefung dokumentiert oder externer Blocker klar benannt.
- Lane-Status auf Done oder Blocked.
- `TODO.md` aktualisiert.

## Lane-Uebersicht

Alle Lanes ausser DIST2 sind **Done** — Details:
`docs/archive/snapshots/todo_runbook_details_archive_20260718.md`
(RCW1-4, PX3, DL1, DL3).

| Lane  | Status                                                | Scope                                               |
| ----- | ----------------------------------------------------- | --------------------------------------------------- |
| DIST2 | Pending (external/manual, **erst nach Feature-Ende**) | Clean-Windows Smoke-Test fuer `dist\PlayerGrid.exe` |

## DIST2 - Clean Windows Validation

### Release-Blocking-Kriterien

Folgende Punkte sind auf sauberem Windows **Pflicht**:

1. `dist\PlayerGrid.exe` startet ohne manuelle Python-/Tool-Installation.
2. Roomcard-Liste oeffnet sich und aktive Rooms sind suchbar.
3. Ein Live-Stream laesst sich in den Player uebergeben.
4. Ein Download-Flow startet erfolgreich aus der gepackten App.
5. Mindestens ein gebundelter Tool-Pfad funktioniert in der Praxis.
6. Player-Handoff / separates Player-Fenster funktioniert in der gepackten Runtime weiter.

Aktueller Evidenzstand:

- Startup der `.exe` wurde im aktuellen Rebuild erneut lokal erfolgreich bestaetigt.
- Ein gebundelter Tool-Pfad ist lokal bestaetigt: `dist\PlayerGrid.exe --run-hls-download` hat gegen einen lokalen HLS-Teststream erfolgreich eine MP4-Datei erzeugt.
- Der player-only / separates Player-Fenster-Pfad ist lokal als Runtime-Smoke-Test bestaetigt.
- Ein versteckter packaged DIST2-Selbsttest (`--run-dist2-selftest`) ist im aktuellen Rebuild erneut lokal gruen und schreibt Evidenzdateien: Roomlist-Fetch mit Treffern, Roomcards-Dialog-Start, Roomcard->Player-Handoff und Download-Dialog-Startpfad laufen in der gepackten Runtime erfolgreich durch.
- Die Roomcards-UI bietet jetzt sowohl standalone als auch eingebettet sichtbare Aktionen fuer Live-Start, Download und Room-Link; der standalone Download startet den Player mit vorgeoeffnetem Download-Dialog.
- Der Sprung von standalone Roomcards in die Haupt-App uebergibt jetzt auch die aktiven Filter (Keywords, Tags, Tag-Modus), damit der Suchkontext erhalten bleibt.
- Fuer DIST2B gibt es jetzt `start_dist2_manual_smoke.ps1`: das Skript baut eine lokale Roomcards-Fixture und startet `dist\PlayerGrid.exe` direkt mit geoeffneten Roomcards, sodass der visuelle EXE-Smoke reproduzierbar ohne Live-Roomlist-Zufall gefahren werden kann.
- Offen bleibt damit vor allem der visuelle/externe Clean-Windows-Nachweis fuer die Haupt-UI auf sauberer Maschine/VM.

### DIST2-Phasen

- DIST2A: erledigt
- DIST2B: externer Test auf sauberer Maschine/VM
- DIST2C: nur falls noetig, minimaler Fix fuer echte DIST2-Funde

### Chat-Agent Pruefschritte fuer DIST2

1. Die externe Clean-Windows-Pruefung oder deren Evidenz einsehen.
2. Fuer jeden Release-Blocking-Punkt ein explizites Pass/Fail festhalten.
3. Bei einem einzigen Fail bleibt DIST2 `Blocked` bzw. `Pending`.
4. Erst wenn alle Release-Blocking-Kriterien bestanden sind, darf DIST2 als abgeschlossen gelten.

Hilfreiche lokale Zusatz-Evidenz:

- `dist\PlayerGrid.exe --run-dist2-selftest --roomlist-url "<roomlist-url>" --master-url "<master-url>" --evidence-file "<json>"`
- Der Selbsttest ersetzt nicht den Clean-Windows-Gate, liefert aber reproduzierbare packaged Evidenz fuer Roomlist-, Handoff- und Download-Dialog-Codepfade.
- `powershell -ExecutionPolicy Bypass -File .\start_dist2_manual_smoke.ps1`
- Der manuelle Smoke-Helfer nutzt `--roomcard-feed-url` plus lokale Roomcards-Fixture und explizite Playback-/Download-Sources, damit Roomcards-Suche, Live-Start und Download-Dialog im gepackten UI gezielt pruefbar sind.

## Operator-Sequenz

1. Aktive Lane festlegen
2. Falls erlaubt: Prep-Slice fuer spaetere Lane separat vorbereiten
3. Nur aktive Lane implementieren
4. Review/Checks fahren
5. Lane auf Done oder Blocked setzen
6. `TODO.md` aktualisieren
7. Naechste Lane erst dann aktivieren

## Quick Status Block

- Active Lane: keine — alle Feature-Lanes und Nice-to-have-Punkte (16-18) abgeschlossen; nächster Schritt: DIST2B
- Parallel Prep Allowed: keine
- External Gate Pending: DIST2B (**erst nach Abschluss aller Feature-Lanes**, Nutzer-Entscheidung)
- Deferred: RL2
- Offene Produktentscheidung: Roomcards-Web-Wechsel (Feste Produktentscheidungen, Punkt 13) — Flet-Pfad vollstaendig ablösen, sobald Web-UI feature-vollstaendig ist
- Erledigt: alles Übrige — siehe `docs/archive/snapshots/todo_runbook_erledigte_20260819.md` und `docs/archive/snapshots/todo_runbook_details_archive_20260718.md`

## Archivierte Detail-Abschnitte

- `docs/archive/snapshots/todo_runbook_erledigte_20260819.md` — Punkte 1-15, 20-27 (ausgelagert 2026-08-19)
- `docs/archive/snapshots/todo_runbook_details_archive_20260718.md` — Audit `docs/archive/prompts_responses` vs. `refactor/` (2026-07-17), Roomcards-Kartenlayout-Fix (2026-07-16), Neue Tasks aus Log-Analyse 2026-07-10 (inkl. `feat/video_dl_host_adapter_routing`), E3 tkinter->Flet-Dialoge, Branch-Reconciliation PR #43, fix/pr43-squash-regressions, RCW1-4/PX3/DL1/DL3-Details
- `docs/archive/snapshots/runbook_erledigte_lanes_20260818.md` — ältere main-Bug-Historie (siehe Punkt 26 im Erledigt-Archiv)
- `docs/archive/snapshots/archiv_tasks_done_20260710.md` — RCW1, RCW2, RCW3
