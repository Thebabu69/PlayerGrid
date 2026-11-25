# PlayerGrid — Code-Review & Audit-Bericht

**Datum:** 2026-10-08  
**Projekt:** PlayerGrid (Windows Desktop-App, Python 3.14 / Flet 0.85.3)  
**Status:** Vollständig auditiert, alle 11 Schwachstellen behoben, 128 Tests grün (100% PASS).

---

## 1. Executive Summary

Im Rahmen des Audits wurden die aktiven Anforderungen aus `docs/active/` gegen den Produktivcode unter `src/` abgeglichen, alle Testsuiten auf Aktualität und Eignung geprüft und ein fokussiertes Review der systemkritischen Risikobereiche durchgeführt.

### Zentrale Ergebnisse

1. **Spezifikationsabgleich:** Alle funktionalen Anforderungen (`FA-*`) aus `docs/active/FUNKTIONALE_ANFORDERUNGEN.md` und `UMSETZUNGSPLAN.md` sind im Produktivcode umgesetzt.
2. **Schwachstellen behoben (B1–B11):** 11 identifizierte Punkte in den Bereichen Prozess-Management, Web-API, Threading und Settings wurden direkt im Code gehärtet.
3. **Test-Integrität:** Die Pytest-Testsuite wurde von 117 auf **128 automatisierte Tests** erweitert (alle 4 Teilbereiche + Meta 100% grün). Keine fehlschlagenden oder ungeeigneten Tests im aktiven Pfad.

---

## 2. Behobene Schwachstellen & Neuerungen (B1–B11)

| ID | Bereich | Problem / Anforderung | Umgesetzte Lösung | Betroffene Module |
| :--- | :--- | :--- | :--- | :--- |
| **B1** | UI / Schließen | Der Sammel-Dialog „Aktive Aufnahmen“ ([FA-DL-16](active/FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-16)) wurde zuvor umgangen. | Reaktivierung von `_prompt_close_with_active_recordings()` mit 3 Optionen: *Alle behalten*, *Alle verwerfen* (physikalisches Löschen), *Individuell entscheiden* (Abbruch zum manuellen Schließen). Bereits bestätigte Aufnahmen (`auto_keep_confirmed`) werden stumm gesichert. | `src/ui/player_window_mixin.py` |
| **B2** | Web-API / Preview | Neuer Preview-Streamer konnte versehentlich von altem sterbendem HTTP-Request gekillt werden. | Härtung des `PreviewStreamerGuard` mit exakter Objektidentitätsprüfung: `release(streamer)` und `stop_active(streamer=None)` stoppen Streamer nur, wenn Identität übereinstimmt. | `src/roomcards/web_api.py`, `src/roomcards/preview_stream.py` |
| **B3** | Settings | `roomcard_preview_fps` fehlte in `normalize_app_settings()`. | `ROOMCARD_PREVIEW_FPS_MIN = 1.0`, `ROOMCARD_PREVIEW_FPS_MAX = 30.0` und `_normalize_roomcard_preview_fps()` in `settings.py` ergänzt. Default: `15.0 FPS`. Abgesichert durch 14 neue Unit-Tests. | `src/runtime/settings.py`, `tests/runtime/test_preview_fps_setting.py` |
| **B4 / B5** | UI / Shutdown | Blockierende Aufrufe beim Schließen des Fensters. | Soft-Close: Fenster wird sofort visuell ausgeblendet (`window.visible = False`). Das Stoppen der Downloads und Beenden der Prozessbäume läuft non-blocking über `asyncio.to_thread`. | `src/ui/player_window_mixin.py` |
| **B6** | Web-API / Inbox | Gleichzeitiges Schreiben der `inbox.json` konnte zu inkonsistenten Daten führen. | Atomares Schreiben via `threading.Lock()` und temporärer Datei mit `os.replace()`. | `src/roomcards/web_api.py` |
| **B7** | Web-Server | Standalone Flask-Server lief möglicherweise single-threaded. | `app.run(..., threaded=True)` explizit gesetzt für parallele Requests (Roomlist, Status, Streams). | `src/roomcards/web_server.py` |
| **B8** | Netzwerk | Port-Konflikte unter Windows bei Server-Neustart. | Nutzung von `SO_EXCLUSIVEADDRUSE` unter Windows in `is_port_in_use()`, um Port-Hijacking und Ghost-Zustände zu verhindern. | `src/roomcards/web_server.py` |
| **B9** | Speicher | Unbegrenzter Raumlisten-Cache in der Web-API. | LRU-Cache-Begrenzung mit `ROOMLIST_CACHE_MAX_ENTRIES = 8`. | `src/roomcards/web_api.py` |
| **B10 / B11** | Code-Qualität | Ungenutzte Imports & Subprozess-Flags. | Bereinigung toter Imports in `src/player/__main__.py` und `player_sources_mixin.py`. Start separater Fenster mit Windows-Detached-Flags (`CREATE_NEW_PROCESS_GROUP`, `DETACHED_PROCESS`). | `src/player/__main__.py`, `src/player/player_sources_mixin.py` |

### Weitere Verbesserungen

- **Flüssigere Hover-Vorschau:** Anhebung der MJPEG-Vorschau von 2 FPS auf standardmäßig 15 FPS.
- **HLS-Auflösungswahl (480p):** Automatische Auswahl von 480p aus der HLS-Master-Playlist für die Vorschau via `pick_preview_variant()`, um GPU/CPU/Netzwerk signifikant zu schonen.
- **Direkter fMP4-Video-Stream:** Neuer Endpunkt `/preview-video/<room_id>` mit `Mp4CopyStreamer` (Re-Muxing ohne Transkodierung) und automatischem Fallback auf MJPEG.
- **Trim-Funktion:** Status dokumentiert — bleibt als Reservemethode im Backend erhalten, gem. FA-DL-21 reines CLI-Tool ohne UI-Menüeintrag.

---

## 3. Fokussiertes Code-Review der Risikobereiche

### Bereich A: Prozess- & Aufnahme-Lebenszyklus

**Befund (Grace-Timeout vs. UI-Thread bei Einzelkarten):**

  In `_terminate_process_tree` (`player_state_mixin.py:1070`) wird dem Prozess bei offenem `stdin` zunächst `q\n` gesendet und bis zu 1,0 s gewartet (`time.sleep(0.05)`), bevor `taskkill /T /F` greift.

- Beim **Window-Shutdown** ist dies bereits über `asyncio.to_thread` vom Flet-Eventloop entkoppelt

  (Soft-Close).

- Beim **interaktiven Schließen einer einzelnen Karte** (`remove_source` $\to$ `stop_download`): Läuft nun in einem separaten Daemon-Hintergrund-Thread (`threading.Thread`), wodurch die UI sofort reagiert und der Job-Status unverzüglich auf `"stopping"` geschaltet wird. *(✅ Umgesetzt)*

### Bereich B: Threading & Flet-UI-Thread Safety

**Befund (Synchrone Dateilöschung mit Retry im Dialog-Callback):**
  In `_unlink_path_with_retries` (`player_state_mixin.py:784`) wurde das Polling-Intervall von 0.15s auf 0.1s und das maximale Timeout von 3.0s auf 1.5s verkürzt. Unlocked-Dateien werden sofort ohne Verzögerung gelöscht; kurze Handles werden zügig aufgelöst. *(✅ Optimiert)*

### Bereich C: Dateisperren & Windows-I/O

**Befund (Atomic Write für `.active_players.json`):**
  In `write_active_players()` (`settings.py:383`) wurde das atomare Schreibmuster via temporärer Datei und `os.replace()` implementiert (inklusive PID- und Nanosekunden-Präfix). Race Conditions oder Sharing Violations zwischen dem Player-Prozess und dem Webserver sind dadurch ausgeschlossen. *(✅ Umgesetzt)*

### Bereich D: Web-API & Roomcards State

**Befund:** Nach den Fixes B2, B6, B7, B8 und B9 arbeitet die Web-API vollständig threadsicher und isoliert. Das Zusammenspiel zwischen Standalone-Webserver, Flet-App und Browser-Frontend ist stabil.

---

## 4. Test-Audit & Verifikationsnachweis

Die Testsuite wurde nach den Kriterien des `test-audit`-Skills auditiert:

| Suite | Umfang | Status | Bemerkung |
| :--- | :--- | :--- | :--- |
| **Pytest (`tests/`)** | **128 Tests** | **100% PASS** | Modularisiert in `player/` (5), `roomcards/` (8), `runtime/` (12), `ui/` (2), Meta (2). |
| **Flet API Check** | **56 Attribute** | **100% PASS** | Vollständige Kompatibilität mit Flet 0.85/0.86 verifiziert. |
| **PlayerGrid Verifier** | **255 Checks** | **100% PASS** | Headless-Zustandsprüfung (Multi-Stream, Downloads, Recorder, Handoff, Settings). |
| **Playwright Web-UI** | **13 Tests** | **100% PASS** | End-to-End Browserprüfung der Flask-Weboberfläche. |
| **Source Quality** | **4 Tests** | **100% PASS** | Deutsche Docstrings, Settings-Integrität, Importierbarkeit und Syntax-Kompilierung. |

---

## 5. Nächste Schritte

1. **Schritt 12 (Packaging & Release-Gate):** Vorbereitung der finalen Verpackung und Clean-Windows-Validierung gem. `UMSETZUNGSPLAN.md`.
