# Master Review- & Audit-Auftrag — PlayerGrid (Stand 2026-10-08)

**Autoritativer Leitfaden für Fehlersuche, Code-Review und Qualitäts-Audit**  
Adaptiert und aktualisiert von [`docs/archive/reviews/REVIEW_PROMPT_20260818.md`](../archive/reviews/REVIEW_PROMPT_20260818.md) unter vollständiger Integration von:
- [`ALL_BUGS_SUMMARY_20261008.md`](../archive/bugs_audit_20261008/ALL_BUGS_SUMMARY_20261008.md) (Bugs P1–P10)
- [`BUG_FIXES_AND_CHANGES_SUMMARY.md`](../archive/pre_consolidation_20261008/BUG_FIXES_AND_CHANGES_SUMMARY.md) (Bugs B1–B13 & historische Audio-/Hover-Fehler)
- [`FUNKTIONALE_ANFORDERUNGEN.md`](FUNKTIONALE_ANFORDERUNGEN.md) (Spezifikationen FA-DL, FA-PL, FA-RC, FA-TK, FA-QS)

---

## 1. Arbeitsweise & Grundregeln — BINDEND

Jedes Review und jede Fehlersuche muss sich strikt an diese 8 Grundregeln halten:

1. **Nichts aus dem Gedächtnis behaupten:**  
   Jede Aussage über APIs (Flet, Flask, FFmpeg, yt-dlp) wird vorher in der tatsächlichen virtuellen Umgebung verifiziert:  
   `.\.venv\Scripts\python.exe -c "import flet as ft; print(ft.__version__)"`  
   Das installierte Windows-Python-Environment ist maßgeblich, nicht Dokumentation aus dem Internet.

2. **Die Prämissen können falsch sein:**  
   Wenn eine Annahme über einen Fehler oder eine Anforderung widerlegt wird, ist das ein zentrales Ergebnis – sag es deutlich mit Belegen.

3. **Erreichbarkeit vor Schweregrad:**  
   Für jeden Fund gilt: Wer ruft den Codepfad auf? Ist er von einem aktiven Einstiegspunkt (`src.player.__main__`, `web_api.py`, CLI-Worker) erreichbar? Ein Fehler in totem Code ist kein kritischer Fehler, sondern ein Fall für das sichere Archivieren (`alt/unused_src_<YYYYMMDD>/`).

4. **Belegen statt vermuten:**  
   Kein Befund ohne präzise Datei, Zeilennummer und minimalen Reproduktionsschritt. Wo möglich: ausführen, nicht nur lesen.

5. **Explizit gemeldete Verdachtsmomente sind Pflicht-Prüfpunkte:**  
   Jeder in Abschnitt 3 erfasste Bug (P1–P10, B1–B13) muss in der Prüfmatrix verifiziert werden. Ein Befund gilt nicht dadurch als erledigt, dass automatisierte Tests grün sind.

6. **Semantik vor Syntax (End-to-End Tracing):**  
   Verfolge Parameter lückenlos vom UI-Eingang bis zur sichtbaren Wirkung:  
   $$\text{Benutzereingabe} \longrightarrow \text{Normalisierung} \longrightarrow \text{State-Store (.app_settings.json)} \longrightarrow \text{Callback/Worker} \longrightarrow \text{FFmpeg/Prozess} \longrightarrow \text{UI-Endzustand}$$  
   Nicht nur Parameternamen vergleichen, sondern Werte, Flags, Exitcodes und Seiteneffekte dokumentieren.

7. **Keine Freigabe ohne Gegenprobe:**  
   Für jeden gemeldeten Fehler muss der Reviewer entweder einen reproduzierbaren Fehlschlag und einen Fix liefern oder mit Datei/Zeile und konkretem Gegenbeweis belegen, warum der Verdacht nicht zutrifft. *„Code sieht plausibel aus“* ist kein Gegenbeweis.

8. **Plattformgrenze Windows beachten:**  
   PlayerGrid ist eine Windows-Desktop-Anwendung. Pfade, Subprozess-Signale, PowerShell-Befehle und `taskkill /T /F` müssen für Windows validiert sein.

---

## 2. Prüfumfang & Architektur (Oktober 2026)

- **Aktiver Scope:** Ausschließlich Dateien unter [`src/`](../../src/) (PlayerGrid, Mixins, Web-UI, Runtime, Video-DL).
- **Archiv / Ausgeschlossen:** [`alt/`](../../alt/) und [`docs/archive/`](../archive/) werden nicht editiert.
- **Aktuelle Kernarchitektur:**
  - `src/player/player_grid.py`: Modularer Mixin-Host (`PlayerGridFlet`). Der Klassenrumpf enthält nur `__init__`, den Shortcut-Dispatcher `_on_keyboard_event` und die Web-UI-Delegaten.
  - `src/ui/player_window_mixin.py`: Alleiniger Ort für Fenstergröße, Grid-Spalten (`set_cols`), Soft-Close und Layout.
  - `src/ui/player_render_mixin.py`: UI-Rendering, Player-Karten, Slider-Reactivity, non-blocking Volume-Fades.
  - `src/roomcards/web/` & `web_api.py`: Reine HTML/JS Web-UI für Roomcards (Flask-API auf Port 8001 mit Threading und Port-Schutz).
  - `src/runtime/settings.py`: Einziger State-Store (`.app_settings.json`). 100% Parität zwischen `DEFAULT_APP_SETTINGS` und `normalize_app_settings()`.

---

## 3. Pflicht-Prüfmatrix für bekannte Bugs (Zero-Regression)

| ID | Bug / Symptom | Kritische Ursache | Prüfpfad im Code | Gegenprobe / Akzeptanzkriterium |
| :--- | :--- | :--- | :--- | :--- |
| **P1** | **Orphaned FFmpeg-Prozesse** | Fehlendes Killen von Kindprozessen bei App-Exit | `src/runtime/core.py::_terminate_process_tree` & `player_window_mixin.py::close_window` | Windows `taskkill /T /F` wird ausgeführt; kein verwaister `ffmpeg.exe` oder `yt-dlp.exe` im Task-Manager nach Schließen. |
| **P2** | **Grid: Karten-Duplikate nach Schließen** | In-place Mutation ohne sauberen Shift; Key-Konflikte | `src/player/player_sources_mixin.py::remove_source_after_snapshot` & `player_render_mixin.py` | Sequentieller Links-Shift; `grid.controls` wird sauber aus `entries` synchronisiert; keine doppelten Stream-URLs. |
| **P3** | **Download-Panel friert ein (Stalls)** | Exceptions im UI-Poll verschlucken Update | `src/player/player_download_mixin.py::_download_refresh_loop` | Alle Sub-Operationen in `try/except` gekapselt; Statuszeile und UI bleiben responsiv. |
| **P4** | **Doppelte Recorder pro Raum** | Race Condition beim automatischen & manuellen Start | `src/player/player_recording_mixin.py` & `_find_active_download` | Canonical Room-Key Schutz; maximal 1 aktiver Recorder pro Raum-Key. |
| **P5** | **Web-UI: POST /api/window-size 400 Flut** | Unthrottled Resize-Events kleiner 800px | `src/roomcards/web/app.js` & `src/roomcards/web_api.py` | 300 ms Debounce auf Clientseite; Server klemmt Werte >= 800px; keine 400-Fehler in den Browser-DevTools. |
| **P6** | **Rohes HTML in Streamer-Topics** | Fehlende Bereinigung von `<a href...>` Markup | `src/roomcards/browser_fetch.py::strip_html` & `web/app.js` | `strip_html` entfernt alle Tags vor JSON-Auslieferung; reiner Text im DOM. |
| **P7** | **Download-Drosselung (Max 3)** | Historisches Hard-Limit behinderte Downloads | `src/runtime/settings.py` & `player_download_mixin.py` | `MAX_CONCURRENT_DOWNLOADS` de-throttled; beliebig viele parallele Downloads möglich. |
| **P8** | **Dokumentations-Konsolidierung** | Redundante, widersprüchliche Berichte | `docs/active/` | Aktive Runbooks und Specs unter `docs/active/` sind synchron; historische Dateien in `docs/archive/`. |
| **P9** | **Testqualität & Tautologien** | Mocks verdeckten echte Kontrollflüsse | `tests/` | 182 Tests laufen gegen reale Module; keine `assert True == True`; Windows-Encoding abgesichert. |
| **P10** | **Player-UI Slider bei 0% farblos** | Slider zeigte Restbalken trotz Null-Position | `src/ui/player_render_mixin.py` | Initialwert exakt 0%; roter Fortschrittsbalken wandert synchron mit `video.get_current_position()`. |
| **B1** | **Kein Ton im PlayerGrid** | Vertauschte `volume`/`muted` Argumente | `src/ui/player_render_mixin.py` (`fv.Video`-Konstruktor) | Standardmäßig stumm (`muted=True`); bei Unmute sofort Ton mit berechnetem Master-Volume hörbar. |
| **B2** | **Preview-Streamer Guard Collision** | Race beim Wechseln von Vorschau-Streams | `src/roomcards/preview_stream.py::PreviewStreamerGuard` | Exakte Objektidentitätsprüfung bei `release()`; neuer Streamer wird nicht vom Vorgänger gekillt. |
| **B3** | **Settings-Verlust Preview-FPS** | Key fehlte in Normalisierung | `src/runtime/settings.py` | `roomcard_preview_fps` in `DEFAULT_APP_SETTINGS` und `normalize_app_settings()` (1.0–30.0 FPS geklemmt). |
| **B4** | **Close-Sammeldialog (FA-DL-16)** | Fehlen einer Entscheidung bei laufender Aufnahme | `src/ui/player_dialogs_mixin.py::_prompt_close_with_active_recordings` | Dreistufiger Sammeldialog (*Alle behalten*, *Alle verwerfen*, *Einzeln entscheiden*) erscheint bei Soft-Close. |
| **B5** | **Soft-Close UI-Blockade** | Synchrones Warten auf Prozessbeendigung | `src/ui/player_window_mixin.py::_finish_closing_window` | Sofortiges `window.visible = False`; Terminierung via `asyncio.to_thread` im Hintergrund. |
| **B6** | **Atomic Active-Players & Crashschutz** | Sharing-Violations unter Windows & Zombie-Streams | `src/runtime/settings.py::write_active_players` & `read_active_players` | Atomares Schreiben via `os.replace`; `psutil.pid_exists` prüft App-PID; Zombies werden verworfen. |
| **B7** | **Non-blocking stop_download** | UI fror beim manuellen Klick auf Download-Stop ein | `src/player/player_download_mixin.py::stop_download` | Entkopplung von `_terminate_process_tree` in Daemon-Thread; Flet-Loop bleibt flüssig. |

---

## 4. Abgleich gegen FUNKTIONALE_ANFORDERUNGEN.md

### A. Downloads & Aufnahmen (FA-DL)
- [ ] **FA-DL-01:** Automatische Aufnahme startet bei Stream-Öffnung in `data/Downloads/` ohne Dialog.
- [ ] **FA-DL-04:** HLS-Master-Playlists behalten Audio-Synchronität; Download via `hls_download.py`.
- [ ] **FA-DL-16:** Schließen mit aktiver Aufnahme fragt via Sammeldialog (Behalten / Verwerfen / Abbrechen).
- [ ] **FA-DL-17:** Verwerfen löscht physisch `.mkv` und alle zugehörigen `.part*`-Dateien.
- [ ] **FA-DL-18:** Unbegrenzte parallele Downloads (keine künstliche Warteschlange).

### B. Player & Grid (FA-PL)
- [ ] **FA-PL-01:** Dynamisches Grid mit 1 bis 8 Spalten (`set_cols`).
- [ ] **FA-PL-04:** Sequentieller Links-Shift beim Schließen von Playern (letzter rückt nach).
- [ ] **FA-PL-09:** Startet standardmäßig stummgeschaltet (`default_player_muted=True`).
- [ ] **FA-PL-25:** Proportionale Master-Lautstärke: $V_{\text{eff}} = V_{\text{player}} \cdot V_{\text{master}} / 100$.

### C. Roomcards & Web-UI (FA-RC)
- [ ] **FA-RC-01:** Reine HTML/JS Web-UI als Standard-Ansicht (kein Flet-Dialog-Fallback mehr).
- [ ] **FA-RC-07:** Hover-Vorschau mit Debounce (15 FPS MJPEG oder direkter fMP4-Stream).
- [ ] **FA-RC-08:** Preview-Streamer Guard verhindert parallele Überlastung durch mehrere Worker.
- [ ] **FA-RC-10:** Aktive Player werden ereignisbasiert markiert und im Activity-Tab gefiltert.

### D. Tastaturkürzel (FA-TK)
- [ ] **FA-TK-01:** `R` öffnet die Roomcards-Web-UI im Standardbrowser.
- [ ] **FA-TK-02:** `Strg+W` schließt den gehoverten Player (oder den letzten bei keinem Hover).
- [ ] **FA-TK-03:** `M` toggelt Mute für gehoverten Player; `Umschalt+M` wirkt global auf alle Player.
- [ ] **FA-TK-04:** `Leertaste` toggelt Play/Pause für gehoverten Player; `Umschalt+Leertaste` global.
- [ ] **FA-TK-05:** `1`–`8` schalten direkt die Spaltenanzahl um.
- [ ] **FA-TK-06:** `Strg+O` (Datei öffnen), `Strg+L` (URL-Dialog), `Strg+,` (Einstellungen), `D` (Downloadpanel), `F`/`F11` (Fullscreen).

### E. Qualität & Sicherheit (FA-QS)
- [ ] **FA-QS-01:** Alle sichtbaren Benutzeroberflächen-Texte konsequent auf Deutsch.
- [ ] **FA-QS-05:** Non-blocking UI-Thread (kein `wait()`, `sleep()` oder synchrones I/O im Flet-Eventloop).
- [ ] **FA-QS-06:** Single State Store in `src/runtime/settings.py` (100% Parität).

---

## 5. Die 7 Durchläufe des Master-Audits

Führe das Audit strukturiert in folgenden Etappen durch:

```text
1. Durchlauf 1: Erreichbarkeit & Toter Code
   - AST-Prüfung: Gibt es Module oder Funktionen in src/, die nie aufgerufen werden?
   - Verwaister Code wird nach alt/unused_src_<YYYYMMDD>/ archiviert, niemals mit rm gelöscht.

2. Durchlauf 2: Korrektheit & Logikprüfung
   - Schleifen, Off-by-One beim Grid-Shift, None-Handling in Mixins, Mutability bei Defaults.

3. Durchlauf 2A: End-to-End Parameter- & Semantik-Trace
   - Wahrheitstabelle für Audio/Volume/Mute (Kombination aus Player-Vol und Master-Vol).
   - Trace: URL-Eingabe -> download_strategy.py -> Worker-Prozess -> .active_players.json -> Web-UI.

4. Durchlauf 3: Type Safety & Attribut-Integrität
   - Prüfung aller TYPE_CHECKING Blöcke in Mixins auf vollständige Methodensignaturen.
   - Prüfung von # type: ignore[attr-defined] Stellen.

5. Durchlauf 4: Ressourcen & Prozess-Lifecycle
   - Suche nach open() ohne 'with open'.
   - Subprozess-Cleanup: Alle Popen-Instanzen müssen über _terminate_process_tree abgesichert sein.

6. Durchlauf 5: Konsistenz & Fehlerbehandlung
   - Einheitliches Logging, defensive Rückgabewerte, keine verschluckten Exceptions ohne Statusmeldung.

7. Durchlauf 6: Test-Audit & Regression
   - Prüfung der 182 Pytest-Tests und verify_player_grid.py auf echte Verifikation statt Mocks.
```

---

## 6. Abschlussbericht-Format

Jedes durchgeführte Master-Audit schließt mit einem Bericht nach diesem Schema ab:

1. **Prüfungsübersicht & Scope (Git Commit SHA, Python-Version, Flet-Version).**
2. **Status der Bug-Matrix (P1–P10, B1–B13):** Für jeden Bug der Nachweis *Behoben*, *Regressionsfrei* oder *Offen*.
3. **Status der Funktionalen Anforderungen (FA-DL, FA-PL, FA-RC, FA-TK, FA-QS):** Konkrete Soll-Ist-Bewertung.
4. **Befunde nach Schweregrad:**
   - 🔴 **Kritisch** (Absturz, Deadlock, Datenverlust, Prozess-Leak)
   - 🟡 **Warnung / Architektur** (Mixin-MRO, unvollständige Typisierung)
   - 🟢 **Optimierung** (Code-Hygiene, Doku, Lesbarkeit)
5. **Freigabeempfehlung mit konkreten Zeilenangaben und Befehlen.**
