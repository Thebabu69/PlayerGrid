# Review-Ergebnis — Ausführung von REVIEW_PROMPT_20260818.md

## Nachprüfung 2026-09-07

Der Review wurde gegen den aktuellen Arbeitsstand nachgeführt. Die zuvor
offene Archivierungsentscheidung bleibt unverändert: Die 13 unreferenzierten
Funktionen/Klassen werden nicht aus dem aktiven Code entfernt, weil mehrere
Module weiterhin verwendete Konstanten, Kompatibilitätsschichten oder bewusst
reservierte Pfade enthalten. Die bereits archivierten Dateien bleiben unter
`alt/unused_src_20260818/` bzw. `alt/unused_src_20260819/`.

Zusätzliche mechanische Prüfung:

- `src/` enthält 46 Python-Dateien und 620 Funktionen.
- Jede Funktion und asynchrone Funktion besitzt einen Docstring. Der einzige
  fehlende Eintrag war die verschachtelte Hilfsfunktion `_safe_num()` in
  `src/runtime/dl_cb.py`; der Docstring wurde ergänzt.
- `tests/verify_player_grid.py` läuft mit `ALL PASS`; der bekannte belegte
  Roomcards-Portkonflikt wird im Test weiterhin als Fehlerpfad geprüft und
  nicht verschluckt.
- Die geänderten Module bestehen die Python-Syntaxprüfung.

Damit sind Dokumentation und Docstring-Prüfung abgeschlossen. Die verbleibenden
Punkte sind echte Produkt-/Release-Aufgaben aus `docs/active/TODO.md`, keine
fehlenden Review-Dokumente.

**Ausgeführt:** 2026-08-19, Branch `claude/code-review-new-prompt-8n5lsc`,
Basis-HEAD `19ffcc2`. Fixes direkt angewendet und verifiziert (siehe
Vorab-Abstimmung mit Nutzer: ja zu Fixes, mit Dokumentation je Fund).

**Umfangs-Hinweis (Prämisse widerlegt):** Die Zeitschätzungen im Prompt
(~4–5 Stunden) sind für manuelles Lesen kalibriert. Mit direktem Tool-Zugriff
(AST-Skripte, `mypy`, `pytest`, `coverage`, `grep` über den ganzen Baum)
ist die *mechanische* Abdeckung (Import-Graph, Duplikat-Erkennung,
Type-Checking, volle Testläufe) in Minuten statt Stunden erledigt. Wo das
den vollen manuellen Umfang nicht ersetzt (z.B. jede einzelne von 99
`is None`-Stellen oder jeden der 1372 mypy-Befunde einzeln), ist das unten
explizit als Stichprobe bzw. Umfangsgrenze markiert — auf Nutzerrückfrage
wurde eine Vertiefungsrunde nachgeschoben (siehe Durchlauf 2/4 unten).

---

## DURCHLAUF 1 — ERREICHBARKEIT & TOTER CODE

**Metrik:** 1 unerreichbares Modul bestätigt (bekannt, bewusst: `dvr_handoff.py`),
13 neu gefundene unreferenzierte Funktionen/Klassen, 1 MRO-Shadowing-Bug
(gefixt), 1 verwaister Test (gefixt).

Bereits bekannt/dokumentiert, hier nur verifiziert (keine neuen Funde):

- `src/runtime/dvr_handoff.py` unreachable — TODO.md #1, bewusst
- Live-Cache-Cluster (`on_live_mode_dropdown_change`, `_should_use_live_cache`,
  `_start_live_cache_source`, `_cleanup_live_cache_directory`) —
  TODO_COPILOT_RUNBOOK.md #23, „verworfen 2026-08-18"
- `_build_live_entry_rows` + Live-Panel-Cluster — TODO.md „Offene Kleinigkeiten"
- 8 auskommentierte `_case(...)` in verify_player_grid.py — RECENT_CHANGES.md dokumentiert

**[FIX, dokumentiert]** `tests/verify_player_grid.py:1991` — Test-Funktion
`_test_build_player_card_shows_live_button_for_room_stream` war verwaist:
keine `_case()`-Registrierung, nicht mal auskommentiert, kein Kommentar.
Feature („Auf Live"-Tooltip) existiert nur noch in `alt/legacy_root/player_grid.py`.
Fix: konsistenten `# _case removed: ...`-Kommentar ergänzt (Muster der 8
Nachbar-Tests in derselben Datei).

**[HIGH, FIX] Bug** `src/roomcards/browser_actions.py:39` (vor Fix) —
`RoomcardsActionsMixin._notify_settings_changed` war eine exakte Dopplung von
`RoomcardsSettingsMixin._notify_settings_changed` (browser_settings.py:114).
Da `RoomcardsSettingsMixin` in der MRO von `RoomcardsBrowser` vor
`RoomcardsActionsMixin` steht, konnte die Kopie in `RoomcardsActionsMixin`
**nie ausgeführt werden** — exakt die in `src/CLAUDE.md` dokumentierte
Mixin-MRO-Falle. Beide Implementierungen waren inhaltsgleich, daher kein
Verhaltensfehler zur Laufzeit, aber ein totes Duplikat mit Wartungsrisiko
(künftige Änderung an der falschen Kopie bliebe wirkungslos).
   Reproduktion: AST-Skript, Methodennamen doppelt in RoomcardsSettingsMixin
   (Zeile 114, gewinnt) und RoomcardsActionsMixin (Zeile 39, MRO-Verlierer).
   Fix: tote Kopie entfernt, Kommentar mit Verweis auf lebende Implementierung.
   Verifiziert: `pytest tests/` weiterhin 49/49 grün.

**[MEDIUM, dokumentiert, nicht entfernt]** Weitere unreferenzierte Funktionen/
Klassen (Grund für „nicht entfernt": CLAUDE.md verbietet Löschen von Dateien
mit Funktionalität ohne `git mv` nach `alt/` + README-Begründung; ob WIP oder
Aufräum-Material ist eine Architekturentscheidung, keine mechanische Korrektur):

| Datei:Zeile | Name | Hinweis |
| --- | --- | --- |
| `player/player_download_mixin.py:171` | `on_download_tab_change` | ersetzt durch `_on_tab_click` (player_grid.py:368,373,378) |
| `player/player_download_mixin.py:641` | `remove_completed_download` | keine UI-Verdrahtung |
| `player/player_download_mixin.py:947` | `play_active_downloads` | nur in Kommentar erwähnt, kein Call |
| `player/room_playback.py:113-131` | Klasse `RoomPlaybackManager` | nirgends instanziiert; echte Auflösung über freie Funktion `resolve_room_playback_source` |
| `runtime/settings.py:198,204` | `save_source_history`, `remember_source` | Aufrufer nutzen `remember_url_source`/`remember_file_source` direkt |
| `runtime/dl_cb.py:61` | `run_cmd_capture` | abgelöst durch `run_cmd_capture_no_fail` |
| `runtime/download_strategy.py:41` | `_load_playlist_text_async` | ungenutzt |
| `runtime/video_dl/extractor.py:278` | `build_range_headers_for_chunks` | ungenutzt, nicht re-exportiert |
| `runtime/video_dl/hls.py:114` | `detect_drm_in_hls` | DRM-Erkennung vorhanden, aber folgenlos — nicht in download_strategy.py eingebunden |
| `roomcards/browser_actions.py:98,229,387` | `open_room_in_player`, `_favorite_action_icon`, `_build_download_placeholder_room` | ungenutzt |
| `player/download_jobs.py` | 4 Funktionen (`serialize_download_job` u.a.) | ungenutzt — **Modul selbst ist NICHT tot**, `VIDEO_SUFFIXES` wird aktiv genutzt (Korrektur nach Vertiefung) |
| `player/player_state_mixin.py:455` | `_move_path_with_retries` | ungenutzt |
| `roomcards/roomcards_state.py` | Klasse `RoomcardsState` (komplett) | nirgends instanziiert (Präzisierung nach Coverage-Check in Durchlauf 6: ganze Klasse, nicht nur einzelne Methoden) |

### Einordnung der unreferenzierten Funktionen

Die Liste oben enthält zwei unterschiedliche Fälle und ist nicht gleichbedeutend
mit „Fehler“:

- **Bewusst vorbereitete Reserve:** `dvr_handoff.py` (vollständig implementiert
  und isoliert getestet), `handleDownload()` in der Web-UI (bewusster Reserveweg
  für „nur herunterladen“), sowie der Flet-Roomcards-Fallback. Diese Pfade
  sind absichtlich nicht im normalen Ablauf verdrahtet.
- **Historische/abgelöste Alternativen:** `on_download_tab_change`,
  `play_active_downloads`, `RoomPlaybackManager`, `save_source_history`,
  `remember_source`, `run_cmd_capture`, `_load_playlist_text_async`,
  `build_range_headers_for_chunks`, `detect_drm_in_hls`,
  `open_room_in_player`, `_favorite_action_icon`,
  `_build_download_placeholder_room`, `_move_path_with_retries` und die
  ungenutzten Serializer-Helfer in `download_jobs.py`. Diese wurden durch
  andere aktive Pfade ersetzt oder sind für spätere Erweiterungen reserviert.
- **Modul mit ungenutzter Klasse, aber aktiven Imports:** `roomcards_state.py`
  liefert weiterhin Konstanten; nur die Klasse `RoomcardsState` selbst wird
  derzeit nicht instanziiert.

Die Funktionen wurden deshalb nicht stillschweigend gelöscht. Eine spätere
Bereinigung muss je Element entscheiden, ob es archiviert oder als neue
Funktion verdrahtet werden soll.

**Zusätzliche Prompt-Vorgaben, verifiziert:**

- AST-Lauf `self.X()`-Aufrufe, PlayerGridFlet (9 kombinierte Klassen, 232
  Methoden): **0 nicht auflösbare Aufrufe.**
- AST-Lauf `self.X()`-Aufrufe, RoomcardsBrowser (5 kombinierte Klassen, 89
  Methoden): **0 nicht auflösbare Aufrufe.**
- Doppelte Methoden **innerhalb** derselben Klasse: 0 (kein Rückfall in den
  historischen `roomcards_render.py`-Bug).
- Doppelte Methoden **über die Mixin-Hierarchie**: 1 gefunden und gefixt (s.o.).
- Alle 12 `# type: ignore[...]`-Stellen einzeln bewertet: 5× `arg-type`
  (Flet-Callback-Signatur-Varianz, harmlos), 6× `attr-defined` bei
  `os.startfile` (korrekt, Windows-only-API, try/except-abgesichert), 3×
  `attr-defined` bei dynamisch angehängten Card-Attributen (Schreib-/Lese-
  Namen exakt geprüft, keine Tippfehler).
- Einzige `# pragma: no cover`-Stelle (`verify_player_grid.py:111`): berechtigt.

---

## DURCHLAUF 2 — CORRECTNESS

**Metrik:** 0 neue Logikfehler in der Erstprüfung; nach Vertiefung 37/37
`is None`-Stellen in den Risikodateien ohne Befund (0 neue Bugs, 1 Korrektur
an einem Durchlauf-1-Fund).

Geprüft, kein Fund: Mutable-Default-Args (AST, 47 Module, 0 Treffer);
`if len(x) > 0`-Antipattern (nicht vorhanden — echte Schwellenwerte statt
Wahrheitswert-Ersatz); `normalize_app_settings()` Zeile für Zeile gegen
`DEFAULT_APP_SETTINGS` abgeglichen — alle 25 Schlüssel abgedeckt, der von
CLAUDE.md gewarnte Fall („vergessener Schlüssel verschwindet still") liegt
**nicht** vor; `_remove_entry_from_layout`-Shift-Loop (player_sources_mixin.py:380)
Grenzwerte nachgerechnet, kein Off-by-one; Volume-Fade-Loops korrekt;
Download-Poll-/State-Transition-Loop (player_download_mixin.py:818-862)
nachvollzogen, korrekt.

**Vertiefung nach Nutzerrückfrage:** alle 37 `is None`-Stellen in den vom
Prompt selbst benannten Risikodateien (player_download_mixin.py 24,
settings.py 8, player_window_mixin.py 3, dl_cb.py 1, hls_download.py 1)
einzeln gelesen — durchweg korrektes Defensiv-Muster, keine neuen Bugs.
Dabei 1 Korrektur an Durchlauf-1-Fund #13 gefunden (download_jobs.py-Modul
ist nicht komplett tot, nur die 4 Funktionen — s.o.).

**Vertiefung Teil 2 (nach weiterer Nutzerfreigabe):** Sweep auf den
kompletten `src/`-Baum ausgeweitet, nicht nur die 6 Risikodateien —
**alle 99 `is None`-Stellen** und **alle 53 `[0]`/`[-1]`-Indexzugriffe**
im gesamten Baum einzeln gelesen. Ergebnis: **0 neue Bugs.** Alle
Zugriffe entweder durch vorherige Guards abgesichert oder beweisbar
sicher (z.B. `struct.unpack_from(...)​[0]` mit festem Format-String,
Ergebnis-Tupel hat garantiert genug Elemente). Einzige Nebenbeobachtung
ohne Bug-Charakter: identischer Cookie-Parsing-Codeblock (Netscape-Format,
7-Spalten-Split) ist wortgleich in `video_dl/extractor.py` und
`video_dl/hls.py` dupliziert — Simplification-Kandidat, keine Korrektheitsfrage,
nicht gefixt (außerhalb des Correctness-Fokus dieses Durchlaufs).

---

## DURCHLAUF 3 — TYPE SAFETY

**WIDERLEGTE PRÄMISSE:** `mypy src/ --strict` → **1372 Fehler in 29/47
Dateien.** Das Projekt hat laut eigener CLAUDE.md bewusst keinen Linter/
Type-Checker konfiguriert und nutzt eine Mixin-Architektur ohne
Protocol-Stubs — mypy kann die zusammengesetzte Selbst-Typisierung über
Mixin-Grenzen strukturell nicht auflösen. `--strict` ist für dieses Projekt
in der aktuellen Form **kein brauchbares Signal** (Großteil: fehlende
`-> None`-Annotationen und mixin-übergreifende Fehlalarme).

Tiefenprüfung der interessantesten Fehlerklassen — keine echten Bugs:

- `player_grid.py:40` Attribut-Typkonflikt zwischen zwei Mixins — beide
  Zuweisungen zur Laufzeit unproblematisch, alle Lesestellen defensiv
  (`getattr(..., None)`). mypy-Inferenz-Artefakt.
- `player_grid.py:627,641,678-681` „Cannot assign to a method" — liegt in
  `run_dist2_selftest()`, absichtliches Monkey-Patching für Selbsttest-Harness.
- `player_grid.py:411` Checkbox-Callback-Typvarianz — Handler ist defensiv,
  läuft unabhängig vom exakten Control-Subtyp.

**Empfehlung:** `mypy --strict` nicht für dieses Projekt einführen, ohne
vorher Protocol-Stubs für die Mixin-Komposition zu bauen — eigenes,
größeres Vorhaben, keine Review-Korrektur.

---

## DURCHLAUF 4 — RESSOURCEN & NEBENEFFEKTE

**Metrik:** 12 Subprozess-Stellen identifiziert, alle 15 file-`open()`-Aufrufe
nutzen `with`. 1 High-Bug gefixt, 3 Testisolations-Bugs gefixt, 1 Design
bewusst bestätigt (kein Bug).

**[HIGH, FIX] Bug** `src/roomcards/web_launcher.py:44-53` (vor Fix) —
`launch_roomcards_web()` startete den Web-Server-Subprozess mit
`stdout=DEVNULL, stderr=DEVNULL`, wartete fix 2 Sekunden und öffnete dann
**ungeprüft** den Browser. Stirbt der Server-Prozess sofort (z.B. Port
belegt), landet der Nutzer auf einer toten URL — ganz ohne Fehlermeldung,
weil stderr verworfen und `proc.poll()`/`returncode` nie geprüft wurden.
Reproduzierbar über `--roomcards-only --roomcards-web`
(`src/player/__main__.py:184-192`, echter CLI-Pfad).
   Fix: `stderr=subprocess.PIPE`; nach dem Sleep `proc.poll()` geprüft — bei
   totem Prozess wird stderr ausgelesen, Fehlermeldung mit Exit-Code +
   Diagnose ausgegeben, `SystemExit(1)` statt Browser-Öffnung.
   Tests: bestehenden Test angepasst (poll()-Mock = Erfolgsfall) + neuen
   Test `_test_web_launcher_reports_immediate_server_crash` ergänzt.

**[MEDIUM, FIX] Test-Isolationsbug** — beim Verifizieren obigen Fixes lief
erstmals das kanonische Test-Kommando `tests/verify_player_grid.py`
vollständig durch: **3 vorbestehende Fehlschläge**, unabhängig von allen
Review-Änderungen (verifiziert per `git stash` gegen unveränderten HEAD):
`_test_start_recording_process_checks_duplicates`,
`_test_start_recording_process_ignores_live_cache_jobs`,
`_test_auto_record_starts_for_stream_source`.
Ursache: Alle drei hängen stillschweigend von einem auf `PATH` installierten
`ffmpeg` ab (`missing_tools(strategy)`-Check greift vorher), obwohl ein
etabliertes Patch-Muster im selben File existiert. In dieser (ffmpeg-losen)
Umgebung schlugen sie mit irreführendem Fehlerbild fehl.
   Fix: alle 3 Tests patchen jetzt `missing_tools` korrekt (davon 1×
   Modul-Level- statt Quell-Patch nötig, da `player_recording_mixin.py`
   die Funktion per Top-Level-Import bindet).
   **Ergebnis: `verify_player_grid.py` 217/220 → 221/221 ALL PASS
   (inkl. der 2 neuen Regressionstests aus Durchlauf 4/7),
   `pytest tests/` weiterhin 49/49.**

Geprüft, kein Fund: alle Datei-`open()`-Aufrufe nutzen `with`; Subprozess-
Cleanup in `preview_stream.py` (`finally: kill(); wait()`) korrekt; Download-
Poll-Loop prüft returncode korrekt; 3 Worker-Popen-Aufrufe in
player_download_mixin.py nutzen `DEVNULL` bewusst — Diagnose läuft über
eigene Log-Dateien (`--log-file`), nicht stdout/stderr (verifiziert bei
Vertiefung, kein Bug); kein `@cache`/`@lru_cache` im gesamten Baum, kein
unkontrollierter globaler mutabler State außerhalb `settings.py`.

**Nicht erschöpfend geprüft:** nicht alle 12 Subprozess-Stellen mit
derselben Tiefe wie `web_launcher.py`/`player_download_mixin.py`.

---

## DURCHLAUF 5 — KONSISTENZ

**Metrik:** 244 `except`-Klauseln, davon 78 bloßes `except Exception: pass`.
2/47 Module nutzen `logging`, 14 nutzen `print()`.

**[MEDIUM, dokumentiert, nicht projektweit gefixt]** Uneinheitliche
Diagnose-Strategie: Nur 2 von 47 Modulen nutzen das `logging`-Modul, der
Rest `print()` oder nichts. Gravierender: `build_player_exe.ps1` baut mit
`--windowed` (PyInstaller) — im gebauten `PlayerGrid.exe` gibt es **kein
Konsolenfenster**, `print()`-Ausgaben (inkl. der in Durchlauf 4 neu
hinzugefügten Fehlermeldung in `web_launcher.py`, konsistent mit den 4
bestehenden `print()`-Aufrufen dort) landen im gebauten Produkt nirgends
sichtbar. Der vorhandene strukturierte JSON-Logger
(`runtime/core.py::append_runtime_log()`) wird nur vereinzelt genutzt.
Projektweite Vereinheitlichung ist eine Architekturentscheidung mit Umfang
über viele Dateien — hier dokumentiert, nicht durchgeführt.

Geprüft, kein Fund: Config-Lade-Muster durchweg dynamisch (kein Modul cached
Settings global beim Import); Exception→Return-vs-Raise-Inkonsistenz für
denselben Fehlerfall nicht gefunden (Kernpfade nutzen konsistent
Rückgabewerte statt Exceptions für erwartete Fehler).

---

## DURCHLAUF 6 — TEST-AUDIT

**Metrik:** Coverage-Report (nur pytest) 57% — irreführend ohne Kontext, s.u.
125 `mock.patch`-Aufrufe in verify_player_grid.py, davon 3 mit echter Lücke
gefunden+gefixt (s. Durchlauf 4).

Das kanonische Test-Kommando `tests/verify_player_grid.py` (220, nach den 4
neuen Tests aus diesem Review 221 Fälle) lief vor diesem Review **nicht**
vollständig grün — 3 Fehlschläge, unabhängig behoben (Durchlauf 4). Die
Doku (`RECENT_CHANGES.md`) nennt zuletzt „210 PASS"/„0 Fehlschläge von
171" aus 2026-07/08 — nicht den seitherigen tatsächlichen Stand.

Coverage-Report deckt **nur** die 49 pytest-Tests ab, nicht die 220+
Tests in `verify_player_grid.py` (eigenes Runner-Skript, nicht
pytest-kompatibel) — die 57%-Zahl unterschätzt die reale Testabdeckung
erheblich und ist ohne diesen Kontext irreführend. Niedrigster Einzelwert
`roomcards_state.py` (40%) deckt sich mit dem Durchlauf-1-Fund: die
komplette Klasse `RoomcardsState` wird nirgends instanziiert.

`isolate_data_dir`-Fixture (autouse, e2e-Tests) und
`_redirect_settings_paths()` (verify_player_grid.py, module-level, greift
für alle 220+ Tests) wurden geprüft: **der in Teil B dokumentierte
Vorfall („Testsuite schrieb C:\Target in Config") ist nachweislich mit
einer strukturellen, nicht nur punktuellen Lösung behoben** — positiver,
verifizierter Befund.

**Nicht erschöpfend geprüft:** nicht alle 125 Mock-Patch-Stellen einzeln
auf korrektes Target geprüft; Mutation-Test-Gedankenexperiment nicht für
alle 269 Tests einzeln durchgespielt.

---

## DURCHLAUF 7 — REGRESSION-ANALYSE

**Metrik:** 3 inhaltliche Commits detailliert geprüft (`a7cbe5c` + 2
Doku-Commits); 1 Test-Lücke bei einem High-Severity-Fix gefunden+gefixt.

**[MEDIUM, FIX] Test-Lücke bei vorherigem High-Fix** — Commit `a7cbe5c`
behob einen als „[High]" eingestuften Bug in `start_web_server_embedded()`
(Port-Konflikt wurde durch den Daemon-Thread verschluckt,
`_embedded_server_started`-Flag blieb fälschlich `True`). Die Commit-Message
selbst vermerkt „Manually verified both paths" — es gab **keinen
automatisierten Regressionstest** dafür. Fix: Test
`_test_start_web_server_embedded_raises_on_port_conflict` ergänzt (belegt
echten Port mit Blocker-Socket, prüft `OSError` + Flag bleibt `False`).

Übrige Punkte aus `a7cbe5c` (Duplikat-Extraktion, FILE_STRUCTURE.md-Korrektur,
reaktivierte Recording-Tests) gegen Beschreibung geprüft — Umsetzung passt,
keine Diskrepanz.

**Nicht erschöpfend geprüft:** `git diff HEAD~20` nicht für alle 47 Module
einzeln, sondern gezielt für die inhaltlich relevantesten Commits.

---

## WIDERLEGTE PRÄMISSEN

- **„4–5 Stunden Prüfzeit"** → Tool-gestützte mechanische Prüfungen (Import-
  Graph, Duplikat-Scan, mypy, volle Testläufe) sind in Minuten erledigt;
  echte Tiefe bei stichprobenbasierten Abschnitten braucht dennoch gezielte
  Nutzerentscheidung (hier: eine Vertiefungsrunde nach Rückfrage).
- **„mypy --strict als Signal nutzbar"** → für dieses Projekt in aktueller
  Form nicht, s. Durchlauf 3.
- **„Coverage-Report zeigt reale Testabdeckung"** → zeigt nur pytest-Abdeckung,
  nicht die deutlich größere `verify_player_grid.py`-Suite, s. Durchlauf 6.
- **„Testsuite ist grün"** (implizit durch Doku-Stand) → war es nicht, bis
  zu diesem Review (3 Fehlschläge unabhängig von Review-Änderungen), s.
  Durchlauf 4/6.

---

## TEIL B — ZUSAMMENARBEIT

### Assistenzseite (Vorsitzung — hier mit zusätzlicher Commit-Evidenz verifiziert)

**1. Muster:** Massenmigration auf ungeprüfter Prämisse (`ft.TextButton`
fälschlich als entfernt behauptet).
**Belege:** `ed298f6` „Replace TextButton with OutlinedButton" →
musste in `2b950d0` „restore TextButton text= ... lost in PR #43 squash"
teilweise zurückgenommen werden; Folge-Fix `42d8884`.
**Kosten:** ≥3 Commits Nacharbeit für einen einzelnen ungeprüften API-Alarm.
**Regel:** Vor jeder „API ist entfernt/veraltet"-Behauptung den Einzeiler
ausführen und das Ergebnis im nächsten Turn zitieren, bevor eine Zeile
geändert wird.

**2. Muster:** Realer Bug (falscher Attributname) blieb liegen, während an
einer Fehlbehauptung migriert wurde.
**Belege:** `8bc04b1` „Fix dead resize hook..." (Titel bestätigt „dead
hook"), `b5519e5` „page.window_width/height -> page.window.width/height".
**Kosten:** Resize-Funktionalität real kaputt, während Aufmerksamkeit auf
einer Nicht-Änderung lag.
**Regel:** Bei gemeldeten API-Problemen zuerst den exakten Attributnamen in
der installierten Runtime grep'en, nicht nur auf die Symptombeschreibung
reagieren.

**3. Muster:** Testsuite schrieb in echte Nutzer-Config, mehrfacher
Fehlschlag bis zur echten Lösung.
**Belege:** zwei „Fix: Testisolation lückenlos"-Commits (`afe8582`,
`b293df1`), zusätzlich `aec5e77` „Stop tests from overwriting the real
download dir". Generische Lösung (`isolate_data_dir`, alle `Path`-Attribute
per Sweep) in Durchlauf 6 als wirksam verifiziert.
**Kosten:** Nutzer-Einstellungen mehrfach überschrieben, bis die
strukturelle Lösung stand.
**Regel:** Testisolation grundsätzlich per generischem Sweep über alle
`Path`-Attribute eines Settings-Moduls lösen, nie einzelne Konstanten von
Hand umbiegen.

**4. Muster (aus Prompt übernommen, keine zusätzliche Commit-Evidenz
gefunden):** Web-UI vor Commit nie gestartet; abgrenzende Sprache bei
Fehlern („vorbestehend, nicht von mir"); unleserliche
Durchgestrichen-Dokumentation.
**Status:** aktuelle `docs/active/*.md` enthält keine Durchstreichungen
mehr — der Dokumentationsstil wurde seither bereits korrigiert (positiver
Befund, unabhängig verifiziert).

### Diese Sitzung (2026-08-19)

**5. Muster:** Diskrepanz zwischen Prompt-Zeitschätzung (~4–5h) und
tatsächlicher Ausführung (~20 Min. bis Durchlauf 7) nicht proaktiv
eingeordnet — Nutzer musste nachfragen.
**Belege:** Nutzer-Rückfrage „jetzt sind es nur 20 Minuten bis Punkt 7?"
**Kosten:** kurzzeitiges Vertrauensdefizit, zusätzliche Rückfrage-Runde.
**Regel:** Bei Zeitschätzungen für werkzeuggestützte Durchläufe im ersten
Status-Update proaktiv klarstellen, dass Tool-Ausführung schneller ist als
die Schätzung fürs manuelle Lesen — nicht erst auf Nachfrage.

### Nutzerseite (aus Prompt übernommen — kein Transkriptzugriff auf die

### referenzierte Vorsitzung, daher nicht unabhängig verifizierbar)

Mehrdeutige Fehlermeldung („Größenänderung" statt Lautstärke); Entwurf als
Spezifikation behandelt (falsche Seitenverhältnisse); zwei Aufträge in
einem Satz gebündelt; Reviews ohne Verifikationsauftrag (Vermutungen als
Tatsachen); „was du für richtig hältst" bei Architekturfragen zu teuer.
Diese 5 Punkte werden unverändert aus dem Prompt übernommen, aber
ausdrücklich als **nicht durch eigene Recherche verifiziert** gekennzeichnet
— im Unterschied zu den commit-belegten Punkten 1–3.

---

## ZUSAMMENFASSUNG

**Durchläufe:** 1 ✓ · 2 ✓ (+ 2 Vertiefungsrunden, jetzt 99/99 is-None und
53/53 Index-Zugriffe im GESAMTEN src/-Baum vollständig geprüft, nicht nur
Risikodateien) · 3 ✓ · 4 ✓ · 5 ✓ · 6 ✓ · 7 ✓ · B ✓

**Code-Funde:** 15 gesamt

- 2 High (gefixt: MRO-Duplikat `_notify_settings_changed`;
  `web_launcher.py` stiller Absturz)
- 2 Medium (gefixt: 3 Testisolations-Bugs durch fehlenden ffmpeg-Mock;
  fehlender Regressionstest für vorherigen High-Fix)
- 1 Medium (dokumentiert, nicht gefixt: uneinheitliche Diagnose-Strategie/
  print() im `--windowed`-Build unsichtbar)
- 1 Low (gefixt: verwaister Test ohne `_case()`-Registrierung)
- 13 Low (dokumentiert, nicht entfernt: unreferenzierte Funktionen/Klassen —
  Archivierungsentscheidung liegt beim Nutzer)
- 1 Korrektur an eigenem Fund (download_jobs.py: Modul lebt teilweise)

**Tests:** `pytest tests/` 49/49 (unverändert grün). `verify_player_grid.py`
217/220 → **221/221 ALL PASS** (3 vorbestehende Fehlschläge behoben, 4 neue
Regressionstests ergänzt: web_launcher-Crash-Pfad, web_server-Port-Konflikt,
2× ffmpeg-Isolation).

**Zusammenarbeit:** 4 Assistenz-Muster aus Vorsitzung mit Commit-Evidenz
nachverifiziert (3 davon zusätzlich belegt, 1 als bereits behoben bestätigt),
1 neues Muster aus dieser Sitzung, 5 Nutzer-Muster unverändert übernommen
(nicht unabhängig verifizierbar).

**Top 3 Regeln (nach erwartetem Nutzen):**

1. Testisolation immer per generischem Sweep über alle `Path`-Konstanten
   eines Settings-Moduls lösen, nie einzelne Namen von Hand — verhindert die
   am teuersten dokumentierte Vorsitzungs-Panne (Nutzer-Config überschrieben).
2. Vor jeder „API ist entfernt/veraltet"-Behauptung den Einzeiler ausführen
   und zitieren, bevor migriert wird — verhindert Massenmigration auf
   falscher Prämisse UND das Liegenlassen des echten Bugs daneben.
3. Bei Bugfixes, die nur „manuell verifiziert" sind (Commit-Message-Signal),
   im nächsten Review-Pass gezielt nach fehlenden Regressionstests dafür
   suchen — hier fand sich genau ein solcher Fall (Port-Konflikt-Fix ohne Test).

**Offene Entscheidung für den Nutzer:** die 13 dokumentierten,
unreferenzierten Funktionen/Klassen aus Durchlauf 1 — archivieren
(`git mv` nach `alt/`) oder als beabsichtigtes WIP belassen?
**Entschieden (2026-08-19): belassen, nicht archivieren.**

---

## Nachtrag (PR #87, 2026-08-19) — nach diesem Review gefunden

Drei weitere Commits, außerhalb der 7 Durchläufe:

1. **Markierung erledigt:** Alle aktuell bekannten ungenutzten Funktionen/
   Klassen (die 13 oben + die bereits vorher dokumentierten Cluster
   live-cache-modus, Live-Panel, `dvr_handoff.py`) sind jetzt im Code selbst
   mit einer Zeile `# Wird aktuell nicht genutzt.` markiert, statt nur in
   dieser Doku zu stehen.

2. **[HIGH, FIX] Bug, vom Nutzer gemeldet:** `_build_player_card()`
   (`src/ui/player_render_mixin.py`) baute das Video-Widget mit
   `volume=0.0 if not initial_state["muted"] else initial_state["volume"]`
   — verdrehte Bedingung: Lautstärke wurde auf 0 gesetzt genau dann, wenn
   die Karte NICHT stumm war. Bei einem brandneuen Stream harmlos (der
   startet ohnehin stumm), aber jede Karte, die mit bereits nicht-stummem
   Zustand neu aufgebaut wird (Reload, Zustands-Wiederherstellung,
   deaktiviertes „Stumm starten"), wurde dadurch lautlos, obwohl das UI
   „an" zeigte. Der einzige bestehende Test für diese Zeile nutzte
   `muted=True` und traf zufällig den harmlosen Zweig — deshalb blieb der
   Bug unentdeckt. Vom Nutzer über mehrere Tage als „Ton geht nicht, egal
   was ich mache" beschrieben, aber in einer anderen (mir nicht
   zugänglichen) Session gemeldet — deshalb nicht Teil der ursprünglichen
   7 Durchläufe. Erst durch die konkrete Verhaltensbeschreibung in diesem
   Chat auffindbar, nicht durch musterbasiertes Code-Scannen.

3. **[MEDIUM, FIX] Bug, vom Nutzer gemeldet:** `auto_record_source()`
   scheiterte bei fehlendem Tool (ffmpeg/yt-dlp) komplett lautlos — keine
   Statusmeldung. Selbst die eine Fehlermeldung, die im Exception-Fall
   gesetzt wurde, überschrieb `add_sources()` sofort mit der
   „X Player geladen"-Zusammenfassung, bevor je ein `page.update()` lief.
   Symptom: Streams liefen immer nur live, nie wurde etwas aufgenommen —
   ohne jeden Hinweis warum.

**Tests danach:** `verify_player_grid.py` **224/224 ALL PASS** (2 weitere
Regressionstests: Auto-Aufnahme-Fehler sichtbar, Lautstärke bei
`muted=False` korrekt übernommen). `pytest tests/` weiterhin 49/49.

**Lehre für Teil B (Zusammenarbeit):** Beide Bugs oben wurden nicht durch
die systematische Review gefunden, sondern erst durch konkrete
Verhaltensbeschreibungen des Nutzers im Chat danach. Musterbasiertes
Code-Scannen (Durchläufe 1-7) findet Fehlerklassen wie fehlende
None-Checks oder tote Codepfade — es findet keine Logikinversionen wie
eine verdrehte Ternary-Bedingung, wenn kein Test genau diesen Zweig prüft.
Das bestätigt die bereits in Teil B notierte Regel Nr. 2: konkrete,
reproduzierbare Symptombeschreibungen sind für solche Bugs unersetzlich.
