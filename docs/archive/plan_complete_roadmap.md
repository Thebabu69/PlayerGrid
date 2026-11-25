# Vollständige Implementierungs-Roadmap (17 Aufgaben)

**Status:** ⚪ ARCHIVE — Langfrist-Vision (zu optimistisch)  
**Gültig ab:** 2026-06-29  
**Siehe auch:** [ROADMAP_INDEX.md](ROADMAP_INDEX.md) für Übersicht aller Roadmaps

**Gesamteffort:** ~40–50 Arbeitstage (ursprünglich, zu optimistisch)  
**Realität:** Siehe `plan_refined_roadmap.md` (63–94 AT mit Web-UI)  
**Status quo:** Entwurf zur Bestätigung — nicht der aktuelle Arbeitsplan

---

## TL;DR — Zusammenfassung

**Dieser Plan:** Ursprüngliche vollständige Vision — alle 17 Tasks über 5 Phasen (40–50 AT).  
**Problem:** Zu optimistisch eingeschätzt. Realität: 63–94 AT (siehe `plan_refined_roadmap.md`).  
**Hauptbottleneck:** RCW2 Web-UI Phase viel komplexer als gedacht.  
**Status:** ARCHIVIERT — nicht der aktuelle Arbeitsplan. Nutze stattdessen `plan_final.md` (11–19 Tage für Release).  
**Nutzbar für:** Nachdenken über langfristige Features nach dem Release.

---

## Executive Summary

| Phase | Tasks | Effort | Gate | Duration |
|---|---|---|---|---|
| **Phase 0: Abschluss aktive Arbeit** | RCW3, volume-controls | 3–5 AT | Keine | 2–3 Tage |
| **Phase 1: Planung + Core-Architektur** | RCW1, test-suite (T16-7+) | 5–8 AT | RCW1 Design-Sign-Off | 3–4 Tage |
| **Phase 2: Web-UI + Preview** | RCW2, RCW3 Finalisierung | 10–15 AT | Hybrid-App startet | 5–7 Tage |
| **Phase 3: Clean-Windows Release** | DIST2B (extern), DIST2C (fallback) | 2–4 AT | Clean-VM Evidenz | 3–5 Tage (extern) |
| **Phase 4: Opt-In Features** | av-sync, video_del, roomcards-slow-refresh | 8–12 AT | Keine hard Gates | 4–6 Tage |
| **Phase 5: Polish & Maintenance** | Regression-Tests, UI-Feinschliff | 3–5 AT | Keine | 2–3 Tage |

**Abhängigkeiten-Kritikalität:**
- RCW1 **muss** vor RCW2/RCW3 sein (Hybrid-Modell definiert Schnittstellen)
- DIST2B **muss** vor RCW2-Release sein (Clean-Windows-Gate)
- test-suite-Migration läuft parallel, blockiert nicht

---

## Task-Details (alle 17)

### **PHASE 0: Abschluss laufende Arbeit (2–3 Tage)**

---

#### **Task 1: RCW3 Finalisierung (Preview-Rooms/JPEG-Streamer)**

**Status:** In Progress  
**Effort:** 3–4 AT  
**Owner:** Claude (Thread-Logik), Copilot (UI-Wiring)

**Scope:**
- JpegStreamer-Thread Stabilitäts-Tests
- Hover-Handler Regression-Checks
- Fallback-Verhalten (langsame/fehlende Preview-URLs)
- Handoff-Stabilität während Preview-Aktivität

**Konkrete Schritte:**

1. **JpegStreamer-Robustheit prüfen** (Claude)
   - `preview_stream.py:JpegStreamer`: ffmpeg-Spawn-Fehler, Frame-Parse-Fehler, Timeout-Handling
   - Thread-Cleanup bei Dialog-Close (Leak-Test mit `ps | grep ffmpeg`)
   - Guard `_active_preview_key` gegen Race-Conditions prüfen
   - Commit-Ready-Zustand: Alle Errors geloggt, keine Silent-Fails

2. **Hover-Event-Flow testen** (Copilot)
   - `browser_render.py`: `on_hover` Event verdrahtet, Callback in `browser.py` aufgerufen
   - `_on_card_hover()`: Streamer starten, `image.src_base64` aktualisieren
   - `_stop_active_preview()`: Streamer stop, Key cleared
   - UI-Regression: normale Roomcard-Aktionen (Live-Start, Download) müssen während/nach Preview funktionieren

3. **Fallback-Szenarien testen** (Claude + Copilot)
   - Preview-URL nicht erreichbar → statisches Bild bleibt sichtbar
   - ffmpeg nicht installiert → Graceful Degradation (Warning, kein Crash)
   - Schnelle Hover (schneller Wechsel zwischen Cards) → alter Streamer clean stopped

4. **Headless-Verifier erweitern** (Claude)
   - RCW3-Regressionstest: `_test_preview_hover_starts_jpeg_stream()` 
   - Prüfe: Streamer läuft nach Hover, stoppt nach Dialog-Close
   - Prüfe: Fallback auf statisch bei Fehler

5. **Commit & Status**
   - Commit: `Finalize RCW3: JpegStreamer robustness & hover-handler tests`
   - RCW3 → **Done** (alle Chat-Agent Pruefschritte aus Runbook bestanden)

**Risiken:**
- Hover-Events können auf unterschiedlichen Plattformen (Windows/Linux) unterschiedlich feuern
- ffmpeg-Timeouts bei schlechtem Netz (Fallback zu statisch prüfen)
- Frame-Parse-Fehler wenn MJPEG-Stream beschädigt ist

**Gate:** Headless-Verifier grün, mindestens 3 Fallback-Testfälle grün, keine Silent-Fails

---

#### **Task 2: volume-controls Finalisierung**

**Status:** In Progress  
**Effort:** 2–3 AT  
**Owner:** Claude (State-Algebra), Copilot (UI)

**Scope:**
- Master-Volume (globaler Regler über alle Player)
- Per-Player-Gain (0–100 Slider pro Karte)
- Mute-Toggle mit Feedback
- Fade bei Volumenänderung (keine Klicks/Glitches)
- Presets (z.B. 50%, 75%, 100%)

**Konkrete Schritte:**

1. **Master-Volume API entwerfen** (Claude)
   - Neue Feld `_master_volume` in PlayerGridFlet
   - Getter/Setter: `set_master_volume(0–100)` → invalidiert alle Per-Player-Outputs
   - Formel: `effective_volume = master_volume * per_player_gain / 100`
   - Settings persistent: `_app_settings["master_volume"]` speichern

2. **Per-Player-Gain-Erweiterung** (Claude)
   - `player_state["gain"]` (0–100, default 100)
   - Handler `_on_player_gain_change(entry_id, gain)` in `player_state_mixin.py`
   - Berechne `effective_volume`, setze auf Video-Control

3. **Fade-on-Change implementieren** (Claude)
   - `on_change_end` statt `on_change` verwenden (verhindert Event-Spam bei Slider-Drag)
   - Fade-Kurve: `1.0s` linear fade (optional: exponentiell für bessere UX)
   - Wenn `on_change_end` nicht verfügbar: asyncio task mit 500ms debounce

4. **UI wiren** (Copilot)
   - Master-Volume-Regler oben im Window (neben Fenster-Controls oder Menü)
   - Per-Player-Slider auf jeder Karte (unter dem Video)
   - Preset-Buttons: 50%, 75%, 100%, Mute
   - Labels: `Lautstärke: XX%`, `Stumm: An/Aus`

5. **Regression-Tests** (Claude)
   - Test: Master auf 50% setzen, Per-Player auf 100% → effective 50%
   - Test: Fade-Übergang keine hörbaren Glitches (Signal-Qualität prüfen)
   - Test: Mute setzt Volume auf 0, Unmute stellt vorherigen Wert wieder her
   - Test: Settings laden Master & Per-Player-Werte beim Start

6. **Commit & Status**
   - Commit: `Add master volume & per-player gain with fade & presets`
   - volume-controls → **Done**

**Risiken:**
- Fade-on-Change kann Flet-Video-Control nicht unterstützen (Fallback: sofort)
- Mute-State kann sich mit Fade-Timing überlappen
- Settings-Format ändern (Compat-Fallback für alte Saves)

**Gate:** Headless + UI-Tests grün, Fade klingt smooth, Presets funktionieren, Settings persistent

---

### **PHASE 1: Planung + Architektur (3–4 Tage)**

---

#### **Task 3: RCW1 — Hybrid-Architektur festziehen**

**Status:** Pending  
**Effort:** 4–6 AT  
**Owner:** Claude (Designplan), Copilot (Validations-Pseudo-Code)

**Scope:**
- Player bleibt in Flet (`refactor/player/`)
- Roomcards als separate Web-/HTML-UI (neue Komponente)
- Start-Modell: source vs. `dist\PlayerGrid.exe`
- IPC/Handoff-Schnittstelle definieren
- Packaging-Auswirkung

**Konkrete Schritte:**

1. **Hybrid-Zielbild skizzieren** (Claude)
   - **Source-Mode:**
     - `python -m refactor.player`: Flet-Player startet
     - `python -m refactor.player --open-roomcards`: Roomcards-Dialog embedded in Flet
     - `python -m refactor.player --roomcards-only`: Web-UI separat in Browser (localhost:8000?)
   - **Dist-Mode (`dist\PlayerGrid.exe`):**
     - `dist\PlayerGrid.exe`: Flet-Player + Roomcards-Button (öffnet externe Web-UI oder embedded WebView)
     - `dist\PlayerGrid.exe --roomcards-only`: Web-UI in separatem Browser/WebView-Fenster
     - Fallback falls Browser nicht verfügbar: Meldung + Link zu manueller URL

2. **Start-Modell definieren** (Claude)
   - **Flet-Player Entry:** `refactor/player/__main__.py:main()`
     - Parse `--roomcards-only`, `--open-roomcards`, `--roomcard-feed-url`
     - Wenn `--roomcards-only`: starte Web-UI, exit Flet
     - Wenn `--open-roomcards`: starte Web-UI in Embedded-Mode (Callback)
   - **Web-UI Entry:** `refactor/roomcards/web_app.py:main()` (neu)
     - Flask oder FastAPI Server auf localhost
     - Serve HTML, CSS, JS
     - Endpoints: `/api/rooms`, `/api/search`, `/api/fetch`
     - Mode-Param: standalone vs. embedded

3. **Handoff-Schnittstelle definieren** (Claude)
   - **Live-Start:** Roomcards → Player
     - Standalone: `build_main_entry_command(['url'], room_metadata)` → neue PlayerGrid-Instanz mit URL geöffnet
     - Embedded: callback `on_room_live_start(url, room)` → Player direct
   - **Download-Start:** Roomcards → Player
     - Standalone: `build_main_entry_command(['url'], download_mode=True)` → neuer Player mit Download-Dialog geöffnet
     - Embedded: callback `on_room_download_start(url, room)` → Player direct
   - **Heartbeat (aktive Rooms):** Player → Roomcards
     - File-basiert (`refactor/runtime/settings.py`): `touch_main_app_heartbeat(active_player_keys)`
     - Roomcards liest periodisch (15s Intervall)

4. **Packaging-Auswirkung** (Claude)
   - PyInstaller-Hook für Web-UI Assets (HTML, CSS, JS)
   - `data_files` in Spec: `refactor/roomcards/web/` → `roomcards/web/` in `dist\`
   - Runtime-Path in Web-UI: `resource_path('roomcards/web/')` statt hard-coded `./`
   - Browser-Öffnen: `webbrowser.open('http://localhost:8000')` (alle Plattformen)
   - Fallback wenn Browser nicht öffnet: Warntext mit URL + Copy-Button

5. **Risiken dokumentieren** (Claude)
   - **Windows Defender/Firewall:** Port 8000 blockiert? → random Port wählen, Firewall-Popup?
   - **Browser-Varianten:** Edge vs. Chrome vs. Firefox unterschiedliche Handling?
   - **WebView in Flet:** Kann Flet WebView-Component nutzen oder external Browser notwendig?
   - **Path-Auflösung:** `dist\` vs. source unterschiedliche `resource_path()` Pfade?

6. **Test-Strategy** (Claude)
   - Headless: Startpfade testen (kein UI, nur CLI-Parse)
   - UI: Player öffnet Roomcards korrekt, Handoff funktioniert
   - Packaging: `dist\PlayerGrid.exe --roomcards-only` öffnet Web-UI korrekt

7. **Designplan speichern & Bestätigung**
   - Datei: `docs/plan_rcw1_hybrid_architecture.md`
   - Enthält: Startpfade, IPC-Format, Fallbacks, Risiken, Test-Kriterien

**Deliverable:** 
- Designdoc `plan_rcw1_hybrid_architecture.md`
- Pseudo-Code für Web-App Entry, Handoff-Callbacks, Fallback-Logik
- RCW1 → **Waiting für Bestätigung**

---

#### **Task 4: test-suite-Migration Kontrollierte Schritte (T16-7+)**

**Status:** Pending (Phase 0 Fixes: T16-1 bis T16-6 done)  
**Effort:** 2–3 AT  
**Owner:** Claude (API-Design), Copilot (Test-Adapter)

**Scope:**
- 64 verbleibende Failures analysieren
- Fehlende Methoden kategorisieren: Feature-Gap vs. API-Rename
- Für jede Kategorie: implementieren oder Test anpassen
- Regression-Tests erweitern bei neuen Features

**Konkrete Schritte:**

1. **Failures kategorisieren** (Claude)
   - Analysiere `alt\_verify_player_grid.py` Output: welche Fehler wiederholen sich?
   - Gruppierungen:
     - A) Missing methods (neue APIs erforderlich)
     - B) API-name changes (rename in Tests)
     - C) State-access changes (mocking anpassen)
     - D) Assertion-Fehler (neue Behavior, alte Erwartung falsch)

2. **Feature-Gap Kandidaten implementieren** (Claude)
   - Für jede fehlende Methode: ist sie noch nötig oder obsolet?
   - Beispiele (aus TODO):
     - `_switch_player_to_live` → obsolet (neue live-cache-Logik)
     - `_entry_related_download_jobs` → implementiert (T16-2)
     - Weitere: Fall-by-Fall-Analyse

3. **Test-Adapter schreiben** (Copilot)
   - API-Rename: `tag_checks` → `tag_chips` (done, aber weitere?)
   - Mock-Updates: `flet`-Patches an neue Mixin-Struktur anpassen
   - Assertion-Updates: neue Status-Texte, neue Layout-Struktur
   - Pro Kategorie max 5–10 Zeilen Code-Änderung

4. **Regression-Tests für neue Features** (Claude)
   - RCW3-Test: `_test_preview_hover_...`
   - volume-controls-Test: `_test_master_volume_...`
   - Jede neue Feature: min. 1 Happy-Path, 1 Fehlerfall

5. **Commit & Status**
   - Commit: `Migrate test suite: fix T16-7 to T16-N, add RCW3 & volume regression tests`
   - Ziel: 64 → <20 Failures (nur echte Feature-Gaps, keine API-Unterschiede)
   - test-suite → **Mostly Done** (fortlaufend)

**Gate:** Keine Regression in bestehenden grünen Tests, neue Features haben Regression-Tests

---

### **PHASE 2: Web-UI + Preview (5–7 Tage)**

---

#### **Task 5: RCW2 — Separate Roomcards-Web-UI v1**

**Status:** Pending  
**Effort:** 8–12 AT  
**Owner:** Claude (Backend-API, Handoff), Copilot (Frontend HTML/CSS/JS)

**Dependencies:**
- RCW1 Designplan muss bestätigt sein (Start-Modell, IPC)
- Bestehende `roomlist_client.py`, `roomcards/browser.py` Logik wiederverwenden

**Scope:**
- Web-UI läuft separat (Flask/FastAPI auf localhost:8000)
- Rooms-Grid mit Such- und Filter-Funktionalität
- Live-Start, Download, Room-Link Aktionen
- Heartbeat-Integration (aktive Player-Rooms anzeigen)
- Fallback ohne Backend-Connection

**Konkrete Schritte:**

1. **Web-App-Backend implementieren** (Claude)
   - Datei: `refactor/roomcards/web_app.py` (neu)
   - Framework: Flask (leicht, minimal dependency)
   - Struktur:
     ```
     Flask(__name__)
     @app.route('/api/rooms')  # Fetch + Filter
     @app.route('/api/search')  # Keyword-Suche
     @app.route('/api/heartbeat')  # Aktive Player-Keys lesen
     @app.route('/')  # Serve HTML
     ```
   - Wiederverwende `roomlist_client.py:RoomlistClient` für Fetch
   - Wiederverwende `RoomcardsBrowser._filtered_rooms()` für Filter
   - Entry-Point: `if __name__ == '__main__': app.run(host='localhost', port=8000)`

2. **HTML/CSS/JS-Skeleton** (Copilot)
   - HTML: Grid-Layout (CSS Grid, 4–6 Spalten je nach Breite), Search-Box, Tag-Filter, Pagination
   - CSS: Responsive Design, Dark-Mode (falls UI-Theme matcht), Card-Styling (Titel, Preview, Buttons)
   - JS: 
     - `fetch('/api/rooms')` → Grid füllen
     - Click-Handler: Live-Start, Download, Room-Link
     - Search-Input: onChange `fetch('/api/search?q=...')`
     - Tag-Toggle: POST `/api/filter?tags=...`

3. **Backend-Integration** (Claude)
   - `RoomlistClient` in `web_app.py` instanziieren
   - Filter-State: `_current_tags`, `_current_keywords` in Flask `g`-Context
   - Error-Handling: API-Fehler → JSON Error + HTTP 500, Frontend zeigt Nachricht
   - Heartbeat-Check: `read_main_app_heartbeat()` jede 15s abrufen, an Frontend senden

4. **Frontend-Handoff implementieren** (Copilot)
   - Live-Start Click:
     - Standalone-Mode: `fetch('/handoff/live', {url, room_metadata})`
     - Backend antwortet: spawne neuen Player via `build_main_entry_command()`
     - Frontend: Warte 2s, zeige Meldung "Player wird geöffnet..."
   - Download-Start Click:
     - Analog, aber mit `download_mode=True`
   - Room-Link Click:
     - Simple: Browser direct zu Chaturbate-URL öffnen (`window.open()`)

5. **Fallback-Verhalten** (Claude)
   - Wenn Backend nicht erreichbar:
     - localStorage-Cache der letzten Rooms zeigen (falls verfügbar)
     - Warnung: "Backend nicht erreichbar, lokal gecachte Daten anzeigen"
   - Wenn Fetch-API blockiert (z.B. CORS):
     - Proxy-Route hinzufügen: `/api/rooms` → intern rufe `RoomlistClient` auf, serialize JSON

6. **Regression-Tests** (Claude)
   - Headless Flask-App starten, HTTP-Requests testen
   - `/api/rooms` gibt gültige JSON-Liste zurück
   - `/api/search?q=test` filtert korrekt
   - Heartbeat-Endpoint aktuelle Player-Keys zurück
   - Fallback-Szenarien: API-Error → Fehler-Response, nicht Crash

7. **Commit & Status**
   - Commit A: `Add web_app.py: Flask backend for Roomcards API`
   - Commit B: `Add roomcards web UI: HTML/CSS/JS grid & search`
   - Commit C: `Integrate handoff: live-start & download from web UI`
   - RCW2 → **Done** (Web-UI startet, Rooms laden, Handoff funktioniert)

**Risiken:**
- Port 8000 bereits verwendet → zufälliger Port wählen + URL in Statusbar
- CORS-Fehler wenn Frontend/Backend unterschiedliche Origins
- Browser-Cache können alte Rooms zeigen → Cache-Busting-Header

**Gate:** 
- Web-App startet ohne Errors
- `/api/rooms` gibt JSON zurück
- Roomcard-Grid rendert sichtbar
- Live/Download-Handoff funktioniert
- Headless-Tests grün

---

#### **Task 6: RCW3 Finalisierung — Integrationstest**

**Status:** In Progress → Finalisierung in Phase 2  
**Effort:** 2–3 AT  
**Owner:** Claude (Integration), Copilot (UI-Verification)

**Scope:**
- RCW2-Preview-URLs mit RCW3-JpegStreamer verdrahten
- Hover-Handler in Web-UI und Flet-UI testen
- Fallback-Zusammenspiel prüfen
- Performance: nicht zu viele ffmpeg-Prozesse gleichzeitig

**Konkrete Schritte:**

1. **Preview-URL-Format standardisieren** (Claude)
   - Roomname → Preview-URL: `https://roompreview.chaturbate.com/{room_name}.jpg` (oder JPEG-Stream-URL)
   - In RoomlistClient: `room["preview_url"]` setzen (falls nicht in API vorhanden)
   - Fallback: statisches Bild oder Placeholder

2. **Web-UI Preview-Hover verdrahten** (Copilot)
   - JS: `on_mouseover` → `fetch('/api/preview?room={room_name}')` (Backend gibt URL)
   - Frontend: `<img src="...">` updaten mit Preview-URL
   - Oder: Backend startet JpegStreamer, Frontend streamet von `http://localhost:8001/stream`?

3. **Flet-UI RCW3 Kompatibilität prüfen** (Claude)
   - Embedded Roomcards-Dialog in Flet: JpegStreamer lauffähig?
   - Standalone Roomcards (Web-UI): JpegStreamer-Prozess beim Hover starten/stoppen
   - Test: Hover → ffmpeg-Prozess starten, Unhover → Process stopped (kein Leak)

4. **Performance-Guard** (Claude)
   - Max. 1 aktiver JpegStreamer gleichzeitig (Guard in `browser.py` prüfen)
   - Wenn User schnell auf viele Cards hovert: nur aktuelle Card streamen
   - Timeout: Streamer nach 10s inaktivität stoppen (energiesparen)

5. **Regression-Test** (Claude)
   - Headless: Preview-URL auflösen, JpegStreamer starten/stoppen
   - UI: Hover über mehrere Cards hintereinander, keine Fehler

6. **Commit & Status**
   - Commit: `Integrate RCW2 & RCW3: preview URL handling & hover-stream`
   - RCW3 → **Done** (Preview-Streaming funktioniert mit RCW2-Web-UI)

**Gate:** Hover startet Stream, Performance-Guard limitiert Prozesse, keine Leaks

---

### **PHASE 3: Clean-Windows Release (3–5 Tage)**

---

#### **Task 7: DIST2B — Clean-Windows Smoke Test (External/Manual)**

**Status:** Pending (external)  
**Effort:** 2–3 AT (manual Testing)  
**Owner:** User (externe Clean-VM), Claude (Evidenz-Prüfung)

**Scope:**
- Release-Blocking-Kriterien auf sauberer Windows-VM prüfen
- Keine Python/Tools lokal installiert
- Visuelle Evidenz sammeln (Screenshots)
- Selbsttest-Evidence via `--run-dist2-selftest`

**Konkrete Schritte:**

1. **Clean-VM vorbereiten** (User)
   - Windows 11 VM, kein Python, kein Git, kein ffmpeg, kein yt-dlp
   - Optional: Only .NET Runtime (falls `dist` es braucht)

2. **Executable kopieren & ausführen** (User)
   - Kopiere `dist\PlayerGrid.exe` auf VM
   - Starte `dist\PlayerGrid.exe`
   - **Test 1: Startup**
     - Erwartet: Fenster öffnet sich, Player-Grid sichtbar
     - Screenshot: Hauptfenster

3. **Roomcards öffnen** (User)
   - Klick: Menü → Roomcards oder Button "Roomcards öffnen"
   - **Test 2: Roomcards starten**
     - Erwartet: Web-UI oder Dialog öffnet sich
     - Screenshot: Roomcards-Liste mit Rooms

4. **Live-Stream abspielen** (User)
   - Suche einen aktiven Room (z.B. Tag "new" filtern)
   - Klick: "Live starten" auf einer Roomcard
   - **Test 3: Live-Playback**
     - Erwartet: Video-Stream öffnet sich in Player
     - Screenshot: Player mit Video

5. **Download starten** (User)
   - Klick: "Download" auf einer Roomcard oder in Player
   - **Test 4: Download-Dialog**
     - Erwartet: Dialog öffnet sich, Tool-Anforderungen sichtbar
     - Download starten (kurz laufen lassen, z.B. 5s)
     - **Test 5: Download-Ausführung**
     - Erwartet: Download läuft, Output-Verzeichnis wird erstellt
     - Screenshot: Download-Status

6. **Selbsttest ausführen** (User)
   - Starte (mit Internetverbindung):
     ```powershell
     .\dist\PlayerGrid.exe --run-dist2-selftest `
       --roomlist-url "https://..." `
       --master-url "..." `
       --evidence-file "C:\temp\dist2_evidence.json"
     ```
   - Selbsttest prüft: Roomlist-Fetch, Handoff, Download-Dialog
   - Screenshot: JSON-Evidence-Datei (oder Selbsttest-Konsole)

7. **Ergebnisse dokumentieren** (Claude)
   - Pro Kriterium: ✅ Pass / ❌ Fail / ⚠️ Workaround
   - Wenn **alle Kriterien Pass**: DIST2B → **Done**
   - Wenn **ein Kriterium Fail**: DIST2 → Blocked, gehe zu DIST2C

**Release-Blocking-Kriterien (aus Runbook):**
1. ✅ `dist\PlayerGrid.exe` startet ohne manuelle Installation
2. ✅ Roomcard-Liste öffnet, aktive Rooms suchbar
3. ✅ Live-Stream lässt sich in Player übergeben
4. ✅ Download-Flow startet erfolgreich
5. ✅ Min. 1 gebündelter Tool-Pfad funktioniert
6. ✅ Player-Handoff / separates Player-Fenster funktioniert

**Risiken:**
- VM hat keine Internet → Live-Roomlist-Fetch schlägt fehl (lokal mit `--roomcard-feed-url` testen)
- Firewall blockiert Port 8000 (Web-UI) → manuell zulassen oder Dialog
- Edge/Chrome nicht installiert → Browser-Öffnen fehlschlag (Fallback URL-Copy)

**Gate:** Alle 6 Kriterien ✅ Pass

---

#### **Task 8: DIST2C — Minimal Fixes (if DIST2B Fails)**

**Status:** Conditional  
**Effort:** 1–3 AT (je nach Fehleranzahl)  
**Owner:** Claude (Ursachen-Analyse), Copilot (Quick-Fixes)

**Scope:**
- Wenn DIST2B Fails: Ursachen identifizieren
- Nur echte Release-Blocking-Bugs fixen
- No Feature-Adds, nur Fixes

**Konkrete Schritte:**

1. **Fehler-Analyse** (Claude)
   - Was schlägt fehl? Startup, Roomlist, Video, Download?
   - Root-Cause: fehlender Tool, falscher Pfad, Packaging-Lücke?
   - Scope: nur DIST2-Kriterium beheben

2. **Minimal-Fix umsetzen** (Claude + Copilot)
   - Beispiel: `ffmpeg` nicht gebündelt → Tool-Pfad-Resolution fixen
   - Beispiel: Web-UI startet nicht → Port-Binding-Fallback
   - Beispiel: Roomlist-Fetch schlägt fehl → Offline-Fallback

3. **Local Pre-Test** (Claude)
   - Auf lokalem System gegenkontrollieren
   - Commit: `Fix DIST2 blocker: <kurze Beschreibung>`

4. **Rebuild + Re-Test**
   - `build_player_exe.ps1` neu laufen
   - DIST2B nochmals auf VM fahren

5. **Status**
   - Wenn alle Kriterien Pass: DIST2C → **Done**, DIST2 → **Done**
   - Wenn immer noch Fails: DIST2 → Blocked, escalate

---

### **PHASE 4: Opt-In Features (4–6 Tage)**

Keine hard Gates vor diesen Tasks. Sie können parallel oder sequenziell laufen.

---

#### **Task 9: av-sync — Audio/Video-Synchronisation**

**Status:** Pending  
**Effort:** 4–6 AT  
**Owner:** Claude (Timing-Instrumentation, Analyse), Copilot (ffmpeg-Parameter-Test)

**Scope:**
- Timing-Deltas zwischen Audio & Video messen
- HLS-Stream & ffmpeg-Offset prüfen
- Timestamp-Kalibrierung implementieren
- Tests mit variablem Netzwerk-Delay

**Konkrete Schritte:**

1. **Timing-Instrumentation** (Claude)
   - `refactor/runtime/hls_download.py`: ffmpeg-Spawn-Command + Audio/Video-PTS loggen
   - `refactor/player/player_render_mixin.py`: on_load-Callback → `video.position_ms`, `video.duration` snapshoten
   - Logging: `[AV_SYNC] audio_pts=1234ms, video_pts=1240ms, delta=+6ms`

2. **Reproduzieren & Testen** (Claude + Copilot)
   - Finde HLS-Streams mit bekannten Sync-Problemen (lokal testen)
   - Measure: Delta sammeln über 30s Playback
   - Analyse: Konstanter Offset oder driftend?

3. **Korrektur implementieren** (Claude)
   - Option 1: ffmpeg-Parameter `async=1` (audio sync Verzögerung)
   - Option 2: post-play Timestamp-Adjustment in Flet Video-Control
   - Kalibrierung: lernen aus erstem Sync-Point, dann beibehalten

4. **Regression-Tests** (Claude)
   - Test: HLS-Stream mit ±200ms Netzwerk-Delay → delta sollte <50ms bleiben
   - Test: Datei-Playback (MP4) → delta ~0ms
   - Test: Live-Playback → delta akzeptabel (<100ms)

5. **Commit & Status**
   - Commit: `Implement AV sync: measure deltas & apply corrections`
   - av-sync → **Done** (Delta messbar & begrenzt)

**Gate:** Sync-Fehler <50ms in den meisten Szenarien, Tests grün

---

#### **Task 10: video_del Integration**

**Status:** Pending  
**Effort:** 3–4 AT  
**Owner:** Claude (Feature-Gating-Strategie), Copilot (add_sources-Erweiterung)

**Dependencies:**
- Inventar fertig: `docs/video_del_inventory.md` ✅
- Entscheidung: welche Module nutzen? (HLS-Downloader, Extractor)

**Scope:**
- video_del HLS-Downloader als Fallback zu yt-dlp
- add_sources() erweitern für video_del-kompatible URLs
- download_strategy.py gating

**Konkrete Schritte:**

1. **Feature-Gating-Strategie** (Claude)
   - Lese `video_del_inventory.md`: welche Module sind relevant?
   - Entscheidung: Nur HLS-Downloader (`src/hls.py`) oder auch Extractor?
   - Gating: `download_strategy.py` → wenn HLS-Stream & yt-dlp fehlt → versuche video_del
   - Fallback-Priorität: yt-dlp > video_del > ffmpeg

2. **Modul-Integration** (Claude)
   - Wrapper: `refactor/runtime/video_del_adapter.py` (neu)
   - Adapter-API:
     ```python
     def download_with_video_del(url, output_path):
         # video_del HLS-Downloader aufrufen
         # Return: (success, output_file, error_msg)
     ```
   - Fehler-Handling: wenn video_del-Modul nicht importierbar → Fallback zu ffmpeg

3. **add_sources() Erweiterung** (Copilot)
   - Erkenne HLS-URLs (`.m3u8` Pfade oder Content-Type)
   - Optional: Extractor mit video_del (`src/extractor.py`) testen
   - Label: "HLS (video_del)" wenn video_del gewählt

4. **download_strategy.py Gating** (Claude)
   - Tool-Check-Reihenfolge:
     1. yt-dlp verfügbar?
     2. video_del-Modul importierbar?
     3. ffmpeg Fallback
   - Status-Text: "video_del HLS-Downloader" wenn gewählt

5. **Regression-Tests** (Claude)
   - Test: HLS-URL mit yt-dlp verfügbar → yt-dlp genutzt
   - Test: HLS-URL ohne yt-dlp, video_del vorhanden → video_del genutzt
   - Test: HLS-URL, beide fehlen → ffmpeg Fallback mit Warnung
   - Negativ-Test: beschädigte video_del-Module → Fehler-Message, nicht Crash

6. **Commit & Status**
   - Commit A: `Add video_del_adapter.py wrapper`
   - Commit B: `Extend add_sources() for HLS + video_del gating`
   - Commit C: `Update download_strategy.py tool fallback order`
   - video_del → **Done** (fallback functional)

**Risiken:**
- video_del-Module verursachen Importfehler → saubere exception-Handling
- HLS-URLs falsch identifiziert → false positives für video_del
- Performance: video_del langsamer als yt-dlp?

**Gate:** Headless-Tests grün, Fallback-Reihenfolge funktioniert, keine Regressions

---

#### **Task 11: roomcards-slow-refresh — Performance-Debugging**

**Status:** Pending  
**Effort:** 3–4 AT  
**Owner:** Claude (Instrumentation, Root-Cause), Copilot (Cache-Impl)

**Problem:** Tag-Klicks reagieren nach mehreren Sekunden; Reset/Refresh lässt Grid leer.

**Scope:**
- Filter-Flow instrumentieren
- Root-Cause identifizieren (Payload-Warten, alte State, Reload-Fehler)
- Caching & Debounce implementieren
- Regressions-Tests

**Konkrete Schritte:**

1. **Flow-Instrumentation** (Claude)
   - `refactor/roomcards/browser.py`:
     - `_on_tag_check_change()`: `[TIMER] Tag check at <time>`
     - `_filtered_rooms()`: `[TIMER] Filter completed at <time>, <count> rooms`
     - `show_roomcards_results()`: `[TIMER] Render started at <time>`
     - `refresh_roomcard_images()`: `[TIMER] Render complete at <time>`
   - Logging-Format: `[TIMER] <method>: <ms>ms`

2. **Payload-Timing testen** (Claude)
   - Wenn Tag geklickt → wartet UI auf neuem Payload?
   - Oder: alter Payload wird falsch gefiltert?
   - Test: Tag-Klick + parallel Payload-Fetch-Request → welcher ist der Blocker?

3. **Root-Cause beheben** (Claude)
   - Szenario A: Payload-Fetch zu langsam
     - Lösung: Caching (letzter Payload in `_current_rooms`, Cache-TTL 30s)
     - Reset/Refresh: auf gecachtem Payload sofort filtern
   - Szenario B: Filter-Logik zu langsam
     - Lösung: Debounce (300ms) vor Filter-Aufruf
   - Szenario C: Render zu langsam
     - Lösung: Inkrementelles Rendering (nur changed Cards updaten)

4. **Caching-Impl** (Claude)
   - `_cached_rooms` + `_cache_timestamp`
   - Getter: `_get_cached_rooms()` → return cache falls <TTL, sonst `None`
   - On-Fetch: `_cached_rooms = new_payload, _cache_timestamp = now()`
   - On-Reset: Filter auf `_cached_rooms` wenn verfügbar

5. **Debounce-Impl** (Copilot)
   - `_on_tag_check_change()`: asyncio task mit 300ms debounce
   - Cancel previous task, starte neuen
   - Nur einmal pro 300ms Filter-Aufruf

6. **Regression-Tests** (Claude)
   - Test: Tag-Klick → UI reagiert <500ms (vorher mehrere Sekunden)
   - Test: Reset → Grid neu mit altem Payload, nicht leer
   - Test: schnelle Tag-Klicks hintereinander → debounce verhindert 10x Neu-Filter
   - Performance: 1000 Rooms in <1s filtern

7. **Commit & Status**
   - Commit A: `Add instrumentation: tag-click & filter-flow timings`
   - Commit B: `Implement payload caching & debounce`
   - Commit C: `Optimize render: incremental card updates`
   - roomcards-slow-refresh → **Done** (responsive <500ms)

**Gate:** Tag-Click-Latenz <500ms, Reset zeigt Rooms, debounce wirkt messbar

---

### **PHASE 5: Polish & Maintenance (2–3 Tage)**

---

#### **Task 12: Regression-Test Comprehensive**

**Status:** Continuous  
**Effort:** 2–3 AT  
**Owner:** Claude (Test-Design), Copilot (Test-Code)

**Scope:**
- Alle neuen Features RCW3, RCW2, volume-controls, av-sync, video_del, roomcards-refresh
- Headless-Verifier erweitern
- UI-Smoke-Tests

**Konkrete Schritte:**

1. **Headless-Test Matrix** (Claude)
   - Pro Feature eine Happy-Path + 2–3 Fehlerfall-Tests
   - Beispiel RCW3:
     - `_test_preview_hover_starts_stream()` ✅
     - `_test_preview_ffmpeg_missing()` (Fallback)
     - `_test_preview_hover_stops_on_dialog_close()` ✅
   - Beispiel RCW2:
     - `_test_web_ui_api_rooms()` (Flask-Endpoint)
     - `_test_web_ui_handoff_live_start()` (Subprocess)
     - `_test_web_ui_api_error_fallback()`

2. **UI-Smoke** (Copilot)
   - Starte Player, Roomcards
   - Add 3 Sources (local file, HLS, HTTP)
   - Prüfe: Mini-Details sichtbar, Status-Text korrekt
   - Öffne Roomcards, suche, Live-Start, Download-Dialog
   - Prüfe: kein Crash, UI responsive

3. **Performance-Tests** (Claude)
   - Roomcards 1000+ Rooms: Filter <1s
   - Preview-Hover: Stream startet <2s
   - Download-Dialog-Open <500ms
   - Volume-Slider: fade smooth (keine Pops)

4. **Commit & Status**
   - Commit: `Expand regression tests: all Phase 2-4 features`
   - Regression-Tests → **Done** (<100 Failures, nur Feature-Gaps)

**Gate:** All new feature tests green, no regression in existing tests

---

#### **Task 13: UI-Polish & Dokumentation**

**Status:** Last phase  
**Effort:** 1–2 AT  
**Owner:** Copilot (UI-Tweaks), Claude (Docs)

**Scope:**
- Deutsche UI-Texte konsistent prüfen
- Layout-Glitches beheben
- Dokumentation aktualisieren (CLAUDE.md, Runbook)

**Konkrete Schritte:**

1. **UI-Text-Audit** (Copilot)
   - Suche nach englischen Labels (grep `"Open"`, `"Download"`, etc. in `.py`)
   - Übersetzen zu Deutsch falls noch englisch
   - Konsistenz prüfen (z.B. "Raumkarten" vs. "Roomcards")

2. **Layout-Fixes** (Copilot)
   - Responsiveness auf 1024px Breite prüfen (schmale Fenster)
   - Button-Größen, Abständae, Text-Overflow

3. **Dokumentation** (Claude)
   - Update `CLAUDE.md`:
     - Neue Commands für Web-UI: `python -m refactor.player --roomcards-only`
     - Neue Feature-Beschreibungen (RCW2, RCW3, av-sync)
   - Update `TODO_COPILOT_RUNBOOK.md`:
     - Lanes auf Done setzen (RCW3, volume-controls, etc.)
     - Neue Runbook-Einträge für Future-Work
   - Update `docs/plan_complete_roadmap.md`:
     - Completion-Datum, tatsächliche Effort, Learnings

4. **Commit & Status**
   - Commit A: `UI Polish: German labels & responsive fixes`
   - Commit B: `Docs: update CLAUDE.md & Runbook post-Phase-4`
   - UI-Polish → **Done**

---

### **Completed Tasks (Bereits Erledigt — No Action)**

Diese 11 Tasks sind bereits ✅ Done und brauchen keine Implementierung:

| # | Task | Status |
|---|---|---|
| 1 | core-module-refactor | ✅ Done (refactor/ Struktur etabliert) |
| 2 | double-start-protection | ✅ Done (Source-Key Guards) |
| 3 | download-panel-collapse | ✅ Done (Höhen-Memory) |
| 4 | roomcards-ipc-active-entries | ✅ Done (Heartbeat JSON) |
| 5 | shift-on-close-preserve-state | ✅ Done (Shift statt Swap) |
| 6 | progress-bar-update | ✅ Done (State-Snapshot on_load) |
| 7 | derive-metadata-from-url | ✅ Done (Room-Dict aus URL) |
| 8 | compact-menu-reorg | ✅ Done (Menus umstrukturiert) |
| 9 | test-suite-migration (T16-1 bis T16-6) | ✅ Mostly Done (64/66 Failures behoben) |
| 10 | rcw3 (architektur & preview_stream.py) | ✅ Implementiert (JpegStreamer, Hover) |
| 11 | volume-controls (per-player slider) | ✅ Implementiert (0–100 Slider pro Karte) |

---

## Sequenz & Abhängigkeiten

```
Phase 0 (2–3 Tage)
├─ Task 1: RCW3 Finalisierung
└─ Task 2: volume-controls Finalisierung

Phase 1 (3–4 Tage, nach Phase 0)
├─ Task 3: RCW1 Designplan [BLOCKING für RCW2]
└─ Task 4: test-suite-Migration (parallel)

Phase 2 (5–7 Tage, nach Phase 1 Sign-Off)
├─ Task 5: RCW2 Web-UI
├─ Task 6: RCW3 Integrationstest
└─ (Task 4 parallel weiter)

Phase 3 (3–5 Tage, nach Phase 2)
├─ Task 7: DIST2B Clean-Windows [GATE für Release]
└─ Task 8: DIST2C Fixes (conditional)

Phase 4 (4–6 Tage, after DIST2 Pass)
├─ Task 9: av-sync (parallel)
├─ Task 10: video_del Integration (parallel)
└─ Task 11: roomcards-slow-refresh (parallel)

Phase 5 (2–3 Tage, last)
├─ Task 12: Regression-Tests Comprehensive
└─ Task 13: UI-Polish & Docs

Total: ~20–25 Arbeitstage aktive Coding + ~3–5 Tage extern DIST2B
```

---

## Claude vs. Copilot Aufteilung (Summary)

| Kategorie | Claude | Copilot |
|---|---|---|
| **Architektur & Planung** | RCW1 Design, RCW1 Risks | — |
| **Backend/API** | Web-App Flask Setup, IPC, Handoff | — |
| **Thread-Sicherheit & Streaming** | JpegStreamer Robustheit, Preview-Thread-Guards | — |
| **Debugging & Performance** | Instrumentation, Root-Cause-Analysis, av-sync | Profiling-Tools |
| **Tests & Regression** | Test-Strategy, Headless-API-Tests | Test-Code, Mocks |
| **Frontend HTML/CSS/JS** | — | Grid-Layout, Hover-Events, Slider-UI |
| **Quick UI Fixes** | — | Labels, Responsive-Tweaks, Button-Styling |
| **Boilerplate & Helpers** | — | API-Endpoints, Event-Handler, Cache-Impl |

---

## Effort-Schätzung (Detailliert)

| Phase | Task | Effort | Notes |
|---|---|---|---|
| **Phase 0** | RCW3 Finish | 3–4 AT | Thread-Robustheit, Tests |
| | volume-controls | 2–3 AT | Master + Fade + Presets |
| **Subtotal** | | **5–7 AT** | |
| **Phase 1** | RCW1 Plan | 4–6 AT | Design + Risk-Analysis |
| | test-suite (T16-7+) | 2–3 AT | API-Adapter + Tests |
| **Subtotal** | | **6–9 AT** | |
| **Phase 2** | RCW2 Web-UI | 8–12 AT | Flask + HTML/CSS/JS + Handoff |
| | RCW3 Integration | 2–3 AT | Preview-URL + Hover |
| **Subtotal** | | **10–15 AT** | |
| **Phase 3** | DIST2B Smoke | 2–3 AT | Manual Testing |
| | DIST2C Fixes | 1–3 AT | If needed |
| **Subtotal** | | **3–6 AT** | |
| **Phase 4** | av-sync | 4–6 AT | Timing-Instrumentation + Correction |
| | video_del | 3–4 AT | Adapter + Feature-Gating |
| | roomcards-refresh | 3–4 AT | Cache + Debounce + Render-Opt |
| **Subtotal** | | **10–14 AT** | Parallel |
| **Phase 5** | Regression-Tests | 2–3 AT | Comprehensive Matrix |
| | UI-Polish & Docs | 1–2 AT | German Labels, Layout, Docs |
| **Subtotal** | | **3–5 AT** | |
| **TOTAL** | | **37–56 AT** | ~45 AT avg |

---

## Risiken & Mitigations

| Risiko | Wahrscheinlich | Auswirkung | Mitigation |
|---|---|---|---|
| Web-UI Port 8000 blockiert (Firewall) | Mittel | DIST2B Fail | Zufälliger Port + Dialog |
| Browser nicht installiert | Niedrig | DIST2B Fail | Fallback: URL in Clipboard + Nachricht |
| ffmpeg/yt-dlp Packaging fehlt | Niedrig | DIST2B Fail | Bundling prüfen, Fallback zu video_del |
| Flet WebView nicht verfügbar | Mittel | RCW2-Architektur geändert | Plan B: external Browser nur |
| Thread-Leaks in JpegStreamer | Mittel | Performance-Degradation | Guard + daemon-Threads + Cleanup-Tests |
| Payload-Cache veraltet bei Live-Änderungen | Niedrig | roomcards-slow-refresh | TTL 30s + Manual-Refresh-Button |
| CORS-Fehler Web-UI ↔ Player | Mittel | RCW2 Handoff Fail | Proxy-Route im Backend |
| AV-Sync nicht lösbar bei allen Streams | Niedrig | av-sync Task bleibt Pending | Dokumentieren, nicht blocking |

---

## Gate-Kriterien pro Phase

### **Phase 0 Gate:** Headless & UI Tests grün
- RCW3: No ffmpeg Leaks, Fallback funktioniert
- volume-controls: Fade smooth, Presets funktionieren

### **Phase 1 Gate:** RCW1 Design-Bestätigung
- Startpfade klar (source vs dist)
- IPC-Format dokumentiert
- Fallbacks adressiert

### **Phase 2 Gate:** RCW2 + RCW3 Integration
- Web-UI startet ohne Errors
- Roomcard-Grid rendert
- Handoff funktioniert (Live + Download)

### **Phase 3 Gate:** DIST2 All Criteria Pass
1. ✅ Startup ohne Installation
2. ✅ Roomcards öffnen
3. ✅ Live-Playback funktioniert
4. ✅ Download startet
5. ✅ Min. 1 Tool funktioniert
6. ✅ Player-Handoff stabil

### **Phase 4 Gate:** Opt-In Features funktionieren
- av-sync: Deltas messbar
- video_del: Fallback aktiv
- roomcards-refresh: <500ms responsiv

### **Phase 5 Gate:** Regression-Tests komplett
- Headless: <20 Failures (nur Feature-Gaps)
- UI-Smoke: kein Crash, responsive
- German Labels: 100% konsistent

---

## Next Step

Diese Plan ist **Entwurf zur Bestätigung**. Bitte Feedback:

1. **Ist die Sequenz sinnvoll?** (Gibt es Hidden Dependencies?)
2. **Sind die Effort-Schätzungen realistisch?** (Zu optimistisch?)
3. **Sollen Phases parallel laufen oder sequenziell?** (Phase 4 könnte parallel zu Phase 3 starten)
4. **Welche Gate-Kriterien sind unklar?**
5. **Startpunkt:** Phase 0 Task 1 (RCW3 Finalisierung) oder RCW1 Plan zuerst?

---

🔗 **Zurück zu:** [ROADMAP_INDEX.md](ROADMAP_INDEX.md)

