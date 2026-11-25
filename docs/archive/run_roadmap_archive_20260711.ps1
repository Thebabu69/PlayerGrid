# ARCHIVIERT 2026-07-11: Diese Roadmap ist veraltet und widerspricht dem
# aktuellen Stand in docs/TODO_COPILOT_RUNBOOK.md (RCW1-3 und volume-controls
# sind Done, DIST2 ist immer der letzte Punkt statt Phase 3 von 5, Branch-
# Referenz claude/sleepy-bohr-ezzx75 ist veraltet). Aktuelle Quelle:
# docs/TODO_COPILOT_RUNBOOK.md (Lanes/Prioritaet) + docs/prompts/*.txt
# (Task-Prompts nach docs/prompts/_TEMPLATE.md). Nur zu Referenzzwecken erhalten.
#
# run_roadmap.ps1
# Vollständige Implementierungs-Roadmap für PlayerGrid (17 Tasks, 5 Phasen)
# Basierend auf: docs/plan_complete_roadmap.md
#
# Aufruf einzeln: .\run_roadmap.ps1 -Task rcw3-finish
# Aufruf Phase:   .\run_roadmap.ps1 -Phase 0
# Alle Tasks:     .\run_roadmap.ps1
#
# Task-ID Format: <PHASE>-<TASKNUM> (z.B. 0-1, 1-3, 2-5)

param(
    [string]$Task = "all",
    [string]$Phase = ""
)

# Modell-Konstanten
$HAIKU  = "claude-haiku-4-5-20251001"      # low-effort: Quick & Light
$SONNET = "claude-sonnet-4-6"              # medium: Balanced
$OPUS   = "claude-opus-4-8"                # high: Deep Reasoning

function Run-Task {
    param(
        [string]$Label,
        [string]$PhaseNum,
        [string]$Model,
        [string]$Effort,
        [string]$Prompt
    )

    $effortColor = @{
        "low"    = "Green"
        "medium" = "Yellow"
        "high"   = "Red"
        "xhigh"  = "Magenta"
    }[$Effort]

    Write-Host "`n" + ("=" * 80) -ForegroundColor Cyan
    Write-Host "  PHASE $PhaseNum | $Label  (model: $Model | effort: $Effort)" -ForegroundColor Cyan
    Write-Host ("=" * 80) -ForegroundColor Cyan
    Write-Host ""

    $modelName = $Model -replace "claude-", "" -replace "-20251001", ""
    Write-Host "Modell-Info: $modelName (Empfehlung für $Effort Effort)" -ForegroundColor $effortColor
    Write-Host ""

    claude --model $Model $Prompt

    if ($LASTEXITCODE -ne 0) {
        Write-Host "`nFEHLER in $Label (exit $LASTEXITCODE) — abgebrochen." -ForegroundColor Red
        exit 1
    }
}

# ============================================================================
# PHASE 0: Abschluss laufende Arbeit (2–3 Tage)
# ============================================================================

# ─────────────────────────────────────────────────────────────────────────
# Task 0-1: RCW3 Finalisierung (Preview-Rooms/JPEG-Streamer)
# ─────────────────────────────────────────────────────────────────────────
$prompt0_1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/roomcards/.

Task: RCW3 Finalisierung — Preview-Rooms/JPEG-Streamer (Phase 0, Effort: 3–4 AT)
Status: In Progress → Finalisierung
Modell-Empfehlung: Sonnet (medium-Effort)

Kontakt: RCW3 ist größtenteils implementiert (preview_stream.py mit JpegStreamer,
Hover-Handler in browser.py). Offen: Robustheit-Tests, Fallback-Szenarios, Regression-Suite.

Konkrete Schritte:

1. JpegStreamer-Robustheit prüfen (claude/player_render_mixin.py)
   - Lies refactor/roomcards/preview_stream.py:JpegStreamer
   - Prüfe: ffmpeg-Spawn-Fehler, Frame-Parse-Fehler, Timeout-Handling
   - Prüfe: Thread-Cleanup bei Dialog-Close (grep nach `_stop_active_preview()`)
   - Guard `_active_preview_key` gegen Race-Conditions prüfen
   - Keine Silent-Fails — alle Errors geloggt

2. Hover-Event-Flow testen
   - Lies refactor/roomcards/browser.py:_on_card_hover() und _stop_active_preview()
   - Lies refactor/roomcards/browser_render.py:_set_roomcards()
   - Verifikation: on_hover Event feuert, Streamer startet, image.src_base64 aktualisiert
   - UI-Regression: Roomcard-Aktionen (Live-Start, Download) funktionieren während/nach Preview

3. Fallback-Szenarien testen (3–5 Test-Fälle)
   - Preview-URL nicht erreichbar → statisches Bild bleibt sichtbar
   - ffmpeg nicht installiert → Graceful Degradation (Warning, kein Crash)
   - Schnelle Hover (schneller Wechsel) → alter Streamer clean stopped
   - Timeout bei Frame-Parsing → Fallback zu Static Image

4. Headless-Verifier erweitern
   - Füge in alt\archive\_verify_player_grid.py hinzu:
     _test_preview_hover_starts_jpeg_stream()
     _test_preview_ffmpeg_timeout_fallback()
   - Beide Tests grün

5. Verifikation durchführen
   - python -m py_compile refactor/roomcards/preview_stream.py refactor/roomcards/browser.py
   - python .\alt\archive\_verify_player_grid.py
   - Check: Kein stderr-Output, exit code 0

6. Commit & Status
   - Commit Message: "Finalize RCW3: JpegStreamer robustness & hover-handler tests"
   - RCW3 → **Done** (Gate: Headless grün, 3 Fallback-Tests grün)

Gate-Kriterien:
- Headless-Verifier grün (0 Failures)
- Mindestens 3 Fallback-Test-Fälle grün
- Keine Silent-Fails, alle Errors geloggt
- `ps | grep ffmpeg` zeigt kein Zombie-Prozess nach Dialog-Close
'@

# ─────────────────────────────────────────────────────────────────────────
# Task 0-2: volume-controls Finalisierung
# ─────────────────────────────────────────────────────────────────────────
$prompt0_2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/player/.

Task: volume-controls Finalisierung (Phase 0, Effort: 2–3 AT)
Status: In Progress → Finalisierung
Modell-Empfehlung: Sonnet (medium-Effort)

Kontext: Per-Player-Slider läuft (commit 08952bf). Offen:
- on_change → on_change_end (verhindert Event-Spam)
- Master-Volume (globaler Regler)
- Presets (50%, 75%, 100%)
- Fade bei Änderung (keine Glitches)

Konkrete Schritte:

1. on_change → on_change_end
   - Lies refactor/player/player_render_mixin.py: finde Volume-Slider im Card-Aufbau
   - Ändere am Slider-Widget: on_change=... auf on_change_end=...
   - Grund: on_change feuert bei jedem Pixel-Drag, on_change_end nur beim Loslassen

2. Master-Volume implementieren
   - Neue Feld: `_master_volume` (0–100, default 100) in PlayerGridFlet
   - Getter/Setter: set_master_volume(value) → invalides alle Player
   - Formel: effective_volume = master * per_player / 100
   - Settings persistent: save/load in refactor/runtime/settings.py

3. Master-Volume UI verdrahten
   - Finder: Toolbar oder Statusleiste wo self.status gebaut wird
   - Füge Master-Slider ein: "Master:" Label + ft.Slider(0, 100, value=100)
   - Handler: _on_master_volume_change(value)
   - Aktualisiert video.volume auf allen Entries

4. Presets implementieren (optional wenn Zeit)
   - 4 ft.TextButton: "25%", "50%", "75%", "100%"
   - Neben Master-Slider platziert
   - Klick: setzt Master-Volume + alle Player

5. Fade-on-Change implementieren
   - Statt sofort Volume setzen: Fade über 1s linear
   - Hilfsmethode: _apply_volume_fade(video, target_volume, duration_ms=1000)
   - Nutze asyncio.sleep() + intermediate Volume-Updates
   - Ohne Fade: Video-Pops und Glitches möglich

6. Regressions-Tests schreiben
   - Test: Master 50% + Per-Player 100% → effective 50%
   - Test: Fade-Übergang keine hörbaren Artefakte (Qualität prüfen)
   - Test: Mute setzt Volume 0, Unmute stellt Wert wieder her
   - Test: Settings laden Master & Per-Player beim Start

7. Verifikation
   - python -m py_compile refactor/player/player_render_mixin.py refactor/player/player_state_mixin.py
   - python .\alt\archive\_verify_player_grid.py
   - UI-Test: Slider dragging fühlt sich smooth an

8. Commit & Status
   - Commit: "Add master volume & per-player gain with fade & presets"
   - volume-controls → **Done**

Gate-Kriterien:
- Headless-Tests grün
- Fade klingt smooth (kein Klick)
- Presets funktionieren (optional)
- Settings persistent
'@

# ============================================================================
# PHASE 1: Planung + Architektur (3–4 Tage)
# ============================================================================

# ─────────────────────────────────────────────────────────────────────────
# Task 1-1: RCW1 — Hybrid-Architektur festziehen
# ─────────────────────────────────────────────────────────────────────────
$prompt1_1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/.

Task: RCW1 — Hybrid-Architektur festziehen (Phase 1, Effort: 4–6 AT)
Status: Pending → Designplan
Modell-Empfehlung: **OPUS** (high-Effort: Architektur-Entscheidung)

Scope: Player in Flet bleibt. Roomcards als separate Web-/HTML-UI.
Ziel: Designdoc erstellen mit Start-Modellen, IPC-Format, Packaging, Fallbacks.

Konkrete Schritte:

1. Hybrid-Zielbild skizzieren (mit Opus denken)
   Source-Mode:
   - `python -m refactor.player`: Flet-Player + Roomcards-Button (embedded)
   - `python -m refactor.player --open-roomcards`: Dialog embedded in Flet
   - `python -m refactor.player --roomcards-only`: Web-UI separat (localhost:8000)

   Dist-Mode (`dist\PlayerGrid.exe`):
   - Startet Flet-Player + Roomcards-Button
   - Button öffnet externe Web-UI oder embedded WebView
   - Fallback falls Browser blockiert: Warntext + Copy-to-Clipboard Button

2. Start-Modell definieren
   - Entry-Punkte: refactor/player/__main__.py (Flet), refactor/roomcards/web_app.py (Web, neu)
   - CLI-Parsing: --roomcards-only, --open-roomcards, --roomcard-feed-url
   - Entry-Logik: wenn --roomcards-only → starte Web-UI, exit Flet

3. Handoff-Schnittstelle definieren (IPC/API)
   Live-Start: Roomcards → Player
     Standalone: `build_main_entry_command([url], room_metadata)`
     Embedded: callback `on_room_live_start(url, room)`

   Download-Start: Roomcards → Player
     Standalone: `build_main_entry_command([url], download_mode=True)`
     Embedded: callback `on_room_download_start(url, room)`

   Heartbeat (Player → Roomcards):
     File-based: `refactor/runtime/settings.py:touch_main_app_heartbeat(active_player_keys)`
     Roomcards liest jede 15s → markiert aktive Rooms mit grünem Border

4. Packaging-Auswirkung dokumentieren
   PyInstaller Hook: Web-UI Assets (HTML, CSS, JS)
   data_files in Spec: refactor/roomcards/web/ → roomcards/web/ in dist\
   Runtime-Path: resource_path('roomcards/web/') statt hardcoded
   Browser-Öffnen: webbrowser.open('http://localhost:8000') all-platform
   Fallback: Firewall blockiert? → random Port, Dialog mit URL

5. Risiken-Analyse durchführen
   Windows Defender: Port 8000 blockiert?
   Browser-Varianten: Edge vs. Chrome vs. Firefox
   WebView in Flet: Möglich oder nur external Browser?
   Path-Auflösung: dist\ vs. source unterschiedliche Pfade?
   Schreibe für jeden Risiko: Symptom, Mitigation

6. Test-Strategy skizzieren
   Headless: Startpfade testen (CLI-Parse, kein UI)
   UI: Player öffnet Roomcards, Handoff funktioniert
   Packaging: dist\PlayerGrid.exe --roomcards-only öffnet Web-UI

7. Designplan speichern
   Datei: docs/plan_rcw1_hybrid_architecture.md
   Format: Markdown mit Headings (Start-Modelle, IPC, Packaging, Risiken, Tests)
   Enthalten: Pseudo-Code für Web-App Entry, Handoff-Callbacks, Fallback-Logik

8. Bestätigung einholen (manuell)
   Output: Designplan-Datei
   Status: RCW1 → "Waiting für Bestätigung"

Gate-Kriterien:
- Designdoc vollständig (alle 6 Punkte adressiert)
- Startpfade klar für source & dist
- IPC-Format dokumentiert (live-start, download-start, heartbeat)
- Min. 3 Risiken + Mitigations dokumentiert
- Test-Strategy vorhanden
'@

# ─────────────────────────────────────────────────────────────────────────
# Task 1-2: test-suite-Migration Schritte (T16-7+)
# ─────────────────────────────────────────────────────────────────────────
$prompt1_2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Testdatei: alt\archive\_verify_player_grid.py

Task: test-suite-Migration Schritte (Phase 1, Effort: 2–3 AT)
Status: Pending (Phase 0 Fixes: T16-1 bis T16-6 done, 64 Failures bleiben)
Modell-Empfehlung: Haiku/Sonnet (low-medium Effort)

Kontext: 64 verbleibende Failures in Testsuite. Ziel: kategorisieren und iterativ beheben.

Konkrete Schritte:

1. Failures kategorisieren (read alt\_verify_player_grid.py Output)
   Gruppierungen erkennen:
   - A) Missing methods (neue APIs erforderlich)
   - B) API-name changes (rename in Tests, z.B. tag_checks vs tag_chips)
   - C) State-access changes (mocking anpassen, neue Struktur)
   - D) Assertion-Fehler (neue Behavior, alte Erwartung falsch)
   Zähle pro Kategorie.

2. Feature-Gap Kandidaten identifizieren
   Pro fehlende Methode: ist sie noch nötig?
   Beispiele aus TODO:
   - `_switch_player_to_live` → obsolet (neue live-cache-Logik)
   - `_entry_related_download_jobs` → bereits implementiert (T16-2)
   - Neue: durchgehen und klassifizieren

3. Für Kategorie B (API-Rename): Test-Code anpassen
   Beispiel: tag_checks statt tag_chips
   Prüfe: _toggle_tag vs _on_tag_check_change
   Update: alle Test-Assertions die alte API referenzieren

4. Für Kategorie C (State-Access): Mocks anpassen
   Neue Struktur der entry-Dicts? (z.B. neue Keys hinzugekommen)
   Neue Mixin-Reihenfolge in PlayerGridFlet?
   Passe Mock-Setup an aktuellen Code an

5. Für Kategorie D (Assertion-Fehler): Verhalten neu bewerten
   Alte Erwartung: was sollte passieren
   Neue Code-Logik: was passiert tatsächlich
   Entscheidung: ist neue Behavior richtig oder Bug?
   Falls richtig: Test anpassen; falls Bug: Code fixen

6. Regressions-Tests für neue Features schreiben
   RCW3-Test: `_test_preview_hover_starts_stream()` — bereits in RCW3-Task
   volume-controls-Test: `_test_master_volume_setter()` — bereits in Task 0-2
   Weitere neue Features: min. 1 Happy-Path + 1 Fehlerfall-Test

7. Verifikation durchführen
   python .\alt\archive\_verify_player_grid.py
   Ziel: 64 → <20 Failures (nur echte Feature-Gaps, keine API-Unterschiede)
   Output: kategorisierte Fehler, Fixes-Log

8. Commit & Status
   Commit: "Migrate test suite: fix T16-7 to T16-N, add RCW3 & volume regression tests"
   test-suite → **Mostly Done** (fortlaufend)

Gate-Kriterien:
- Keine Regression in bestehenden grünen Tests
- Neue Features (RCW3, volume) haben Regression-Tests
- 64 → <20 Failures akzeptabel
'@

# ============================================================================
# PHASE 2: Web-UI + Preview (5–7 Tage)
# ============================================================================

# ─────────────────────────────────────────────────────────────────────────
# Task 2-1: RCW2 — Separate Roomcards-Web-UI v1
# ─────────────────────────────────────────────────────────────────────────
$prompt2_1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/.

Task: RCW2 — Separate Roomcards-Web-UI v1 (Phase 2, Effort: 8–12 AT)
Status: Pending
Modell-Empfehlung: **OPUS oder SONNET** (high-medium Effort: Backend-API + Frontend)

Abhängigkeit: RCW1 Designplan muss bestätigt sein.

Scope: Web-UI läuft separat auf localhost:8000.
- Rooms-Grid, Such- und Filter-Funktionalität
- Live-Start, Download, Room-Link Aktionen
- Heartbeat-Integration (aktive Player anzeigen)
- Fallback ohne Backend-Connection

Konkrete Schritte:

1. Web-App-Backend implementieren (Claude: Backend-Logik)
   Datei: refactor/roomcards/web_app.py (neu)
   Framework: Flask (leicht, minimal dependencies)

   Struktur:
   ```python
   from flask import Flask, jsonify, request
   from refactor.roomcards.roomlist_client import RoomlistClient
   from refactor.roomcards.browser import RoomcardsBrowser

   app = Flask(__name__)
   client = RoomlistClient()

   @app.route('/api/rooms')
   def get_rooms():  # Fetch + Filter
       # roomlist_client.fetch_rooms()
       # RoomcardsBrowser._filtered_rooms()

   @app.route('/api/search')
   def search():  # Keyword-Suche

   @app.route('/api/heartbeat')
   def heartbeat():  # Aktive Player-Keys lesen
       # read_main_app_heartbeat()

   @app.route('/')
   def index():  # Serve HTML

   if __name__ == '__main__':
       app.run(host='localhost', port=8000)
   ```

2. HTML/CSS/JS-Skeleton (Copilot: Frontend)
   Datei: refactor/roomcards/web/index.html (neu)

   Struktur:
   - Search-Box oben
   - Tag-Filter (Checkboxes)
   - Grid-Layout (4–6 Spalten CSS Grid, responsive)
   - Card-Styling: Titel, Preview-Bild, 3 Buttons (Live, Download, Link)
   - Pagination oder Infinite-Scroll
   - CSS: Dark-Mode (falls Player auch Dark), Button-Styling

   JS:
   - `fetch('/api/rooms')` → Grid füllen
   - Search-Input onChange: `fetch('/api/search?q=...')`
   - Tag-Toggle: POST `/api/filter?tags=...`
   - Click-Handler: Live-Start, Download, Room-Link
   - LocalStorage für Filter-State

3. Backend-Integration (Claude)
   - RoomlistClient in web_app.py instanziieren
   - Filter-State: `_current_tags`, `_current_keywords` in Flask g-Context
   - Error-Handling: API-Fehler → JSON Error + HTTP 500
   - Heartbeat-Check: `read_main_app_heartbeat()` jede 15s abrufen, an Frontend senden

4. Frontend-Handoff implementieren (Copilot)
   Live-Start Click:
   - `fetch('/handoff/live', {url, room_metadata})`
   - Backend spawne neuen Player via `build_main_entry_command()`
   - Frontend: Warte 2s, zeige Meldung "Player wird geöffnet..."

   Download-Start Click:
   - Analog mit `download_mode=True`

   Room-Link Click:
   - Browser direct: `window.open(room_url)`

5. Fallback-Verhalten (Claude)
   - Backend nicht erreichbar?
     - localStorage-Cache letzter Rooms laden
     - Warnung: "Backend nicht erreichbar, lokal gecachte Daten anzeigen"
   - CORS-Fehler?
     - Proxy-Route im Backend: `/api/proxy?url=...`
   - Fetch-API blockiert?
     - Fallback zu Datenbank (SQLite downloads.db)

6. Regressions-Tests schreiben (Claude)
   - Headless Flask-App starten
   - `/api/rooms` gibt gültige JSON-Liste zurück
   - `/api/search?q=test` filtert korrekt
   - Heartbeat-Endpoint aktuelle Player-Keys zurück
   - Fallback-Szenarien: API-Error → Fehler-Response, nicht Crash

7. Verifikation durchführen
   - python -m py_compile refactor/roomcards/web_app.py
   - python .\alt\archive\_verify_player_grid.py
   - UI-Test: Web-UI startet ohne Errors, Rooms laden, Handoff funktioniert

8. Commit & Status (3 Commits)
   - Commit A: "Add web_app.py: Flask backend for Roomcards API"
   - Commit B: "Add roomcards web UI: HTML/CSS/JS grid & search"
   - Commit C: "Integrate handoff: live-start & download from web UI"
   - RCW2 → **Done**

Gate-Kriterien:
- Web-App startet ohne Errors
- `/api/rooms` gibt JSON zurück
- Roomcard-Grid rendert sichtbar
- Live/Download-Handoff funktioniert
- Headless-Tests grün
'@

# ─────────────────────────────────────────────────────────────────────────
# Task 2-2: RCW3 Integrationstest
# ─────────────────────────────────────────────────────────────────────────
$prompt2_2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/.

Task: RCW3 Integrationstest — Verdrahten mit RCW2 (Phase 2, Effort: 2–3 AT)
Status: In Progress → Integrationstest
Modell-Empfehlung: Sonnet (medium-Effort)

Kontext: RCW3 (JpegStreamer) ist finalisiert. Jetzt verdrahten mit RCW2 Web-UI.
Prüfe: Preview-URLs funktionieren, Hover-Handler im Web-UI, Fallback-Zusammenspiel.

Konkrete Schritte:

1. Preview-URL-Format standardisieren (Claude)
   Roomname → Preview-URL: `https://roompreview.chaturbate.com/{room_name}.jpg`
   Oder: JPEG-Stream-URL wenn vorhanden
   In RoomlistClient: room["preview_url"] setzen (falls nicht in API)
   Fallback: statisches Bild oder Placeholder

2. Web-UI Preview-Hover verdrahten (Copilot)
   JS: `on_mouseover` → `fetch('/api/preview?room={room_name}')`
   Backend gibt Preview-URL zurück
   Frontend: `<img src="...">` updaten mit Preview-URL
   Oder: Backend startet JpegStreamer, Frontend streamet von `http://localhost:8001/stream`?

   (Entscheidung: Backend-Stream vs. Direct-URL einfacher? Siehe Designplan.)

3. Flet-UI RCW3 Kompatibilität prüfen (Claude)
   Embedded Roomcards-Dialog in Flet: JpegStreamer lauffähig?
   Standalone Roomcards (Web-UI): JpegStreamer-Prozess beim Hover starten/stoppen
   Test: Hover → ffmpeg-Prozess starten, Unhover → Process stopped (kein Leak)

4. Performance-Guard (Claude)
   Max. 1 aktiver JpegStreamer gleichzeitig
   Guard in browser.py prüfen: `_active_preview_key`
   Schnelle Hovers: nur aktuelle Card streamen
   Timeout: Streamer nach 10s inaktivität stoppen (Energie-Sparen)

5. Regressions-Tests schreiben (Claude)
   Headless: Preview-URL auflösen, JpegStreamer starten/stoppen
   UI: Hover über mehrere Cards hintereinander, keine Fehler
   Performance: max. 1 Streamer gleichzeitig

6. Verifikation durchführen
   python -m py_compile refactor/roomcards/browser.py refactor/roomcards/web_app.py
   python .\alt\archive\_verify_player_grid.py

7. Commit & Status
   Commit: "Integrate RCW2 & RCW3: preview URL handling & hover-stream"
   RCW3 → **Done** (Preview-Streaming funktioniert mit RCW2-Web-UI)

Gate-Kriterien:
- Hover startet Stream
- Performance-Guard limitiert Prozesse (max 1)
- Keine Prozess-Leaks
- Headless-Tests grün
'@

# ============================================================================
# PHASE 3: Clean-Windows Release (3–5 Tage)
# ============================================================================

# ─────────────────────────────────────────────────────────────────────────
# Task 3-1: DIST2B — Clean-Windows Smoke Test (External/Manual)
# ─────────────────────────────────────────────────────────────────────────
$prompt3_1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).

Task: DIST2B — Clean-Windows Smoke Test (Phase 3, Effort: 2–3 AT Manual Testing)
Status: Pending (external)
Modell-Empfehlung: Keine (manuelles Testing)

Scope: Release-Blocking-Kriterien auf sauberer Windows-VM prüfen.
Keine Python/Tools lokal installiert. Visuelle Evidenz sammeln.

ACHTUNG: Dieser Task ist External/Manual. Nicht mit Claude/Copilot ausgeführt.
Schritte unten sind für den USER oder externe Test-Maschine:

Konkrete Schritte (MANUELL):

1. Clean-VM vorbereiten
   Windows 11 VM, kein Python, kein Git, kein ffmpeg, kein yt-dlp
   Optional: nur .NET Runtime (falls dist\ es braucht)

2. Executable starten
   Kopiere dist\PlayerGrid.exe auf VM
   Doppelklick: dist\PlayerGrid.exe

   **Test 1: Startup**
   Erwartet: Fenster öffnet sich, Player-Grid sichtbar
   Screenshot: Hauptfenster
   Result: [ ] Pass / [ ] Fail

3. Roomcards öffnen
   Klick: Menü → Roomcards oder Button "Roomcards öffnen"

   **Test 2: Roomcards starten**
   Erwartet: Web-UI oder Dialog öffnet sich
   Screenshot: Roomcards-Liste mit Rooms
   Result: [ ] Pass / [ ] Fail

4. Live-Stream abspielen
   Suche einen aktiven Room (z.B. Tag "new" filtern)
   Klick: "Live starten" auf einer Roomcard

   **Test 3: Live-Playback**
   Erwartet: Video-Stream öffnet sich in Player
   Screenshot: Player mit Video
   Result: [ ] Pass / [ ] Fail

5. Download starten
   Klick: "Download" auf einer Roomcard oder in Player

   **Test 4: Download-Dialog**
   Erwartet: Dialog öffnet sich, Tool-Anforderungen sichtbar
   Download starten (kurz laufen lassen, z.B. 5s)

   **Test 5: Download-Ausführung**
   Erwartet: Download läuft, Output-Verzeichnis wird erstellt
   Screenshot: Download-Status
   Result: [ ] Pass / [ ] Fail

6. Selbsttest ausführen (mit Internetverbindung)
   ```powershell
   .\dist\PlayerGrid.exe --run-dist2-selftest `
     --roomlist-url "https://..." `
     --master-url "..." `
     --evidence-file "C:\temp\dist2_evidence.json"
   ```
   Selbsttest prüft: Roomlist-Fetch, Handoff, Download-Dialog
   Screenshot: JSON-Evidence oder Selbsttest-Konsole
   Result: [ ] Pass / [ ] Fail

7. Ergebnisse dokumentieren
   Für jedes Kriterium: ✅ Pass / ❌ Fail / ⚠️ Workaround

   Release-Blocking-Kriterien (alle müssen ✅ Pass sein):
   1. [ ] PlayerGrid.exe startet ohne manuelle Installation
   2. [ ] Roomcard-Liste öffnet, aktive Rooms suchbar
   3. [ ] Live-Stream lässt sich in Player übergeben
   4. [ ] Download-Flow startet erfolgreich
   5. [ ] Min. 1 gebündelter Tool-Pfad funktioniert
   6. [ ] Player-Handoff funktioniert

   Wenn alle ✅: DIST2B → **Done**, DIST2 → **Done**
   Wenn Fail: DIST2 → Blocked, gehe zu DIST2C

Gate-Kriterien: Alle 6 Kriterien ✅ Pass
'@

# ─────────────────────────────────────────────────────────────────────────
# Task 3-2: DIST2C — Minimal Fixes (Conditional)
# ─────────────────────────────────────────────────────────────────────────
$prompt3_2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).

Task: DIST2C — Minimal Fixes (Phase 3, Effort: 1–3 AT conditional)
Status: Conditional (nur wenn DIST2B Fails)
Modell-Empfehlung: Sonnet (medium-Effort: Quick-Debugging)

Scope: Wenn DIST2B Failures identifiziert:
- Ursachen-Analyse durchführen
- Nur echte Release-Blocking-Bugs fixen
- Keine Features, nur Fixes
- Local Pre-Test vor VM-Re-Test

Konkrete Schritte (nur wenn DIST2B Fail):

1. Fehler-Analyse (Claude)
   Welcher Test schlägt fehl? (Startup, Roomlist, Video, Download)
   Root-Cause identifizieren:
   - Fehlender Tool (ffmpeg, yt-dlp)?
   - Falscher Pfad (resource_path nicht korrekt)?
   - Packaging-Lücke (Datei nicht gebündelt)?

   Scope: nur diesen einen Fehler beheben.

2. Minimal-Fix umsetzen (Claude + Copilot)
   Beispiel: ffmpeg nicht gebündelt
   - Finde resolve_command("ffmpeg") in refactor/runtime/core.py
   - Prüfe: ist ffmpeg in spec/data_files aufgelistet?
   - Fix: Tool-Pfad-Resolution oder Packaging korrigieren

   Beispiel: Web-UI startet nicht
   - Prüfe: Port 8000 Binding, Firewall-Fehler
   - Fix: Random-Port-Fallback oder Error-Message verbessern

   Beispiel: Roomlist-Fetch schlägt fehl
   - Prüfe: API-URL, Timeout-Setting
   - Fix: Fallback zu Offline-Daten oder klare Error-Message

3. Local Pre-Test (Claude)
   Auf lokalem System gegenkontrollieren:
   - python -m py_compile (betroffene Files)
   - Starte App, reproduziere Fehler lokal
   - Prüfe: Fix funktioniert lokal

4. Commit & Status
   Commit: "Fix DIST2 blocker: <kurze Beschreibung>"
   Beispiel: "Fix DIST2 blocker: ffmpeg not bundled in spec"

5. Rebuild + Re-Test
   `build_player_exe.ps1` neu laufen
   DIST2B nochmals auf VM fahren

   Wenn alle Kriterien ✅: DIST2 → **Done**
   Wenn immer noch Fails: DIST2 → Blocked, escalate

Gate-Kriterien: Alle 6 DIST2B-Kriterien ✅ Pass nach Fix
'@

# ============================================================================
# PHASE 4: Opt-In Features (4–6 Tage, parallel)
# ============================================================================

# ─────────────────────────────────────────────────────────────────────────
# Task 4-1: av-sync — Audio/Video-Synchronisation
# ─────────────────────────────────────────────────────────────────────────
$prompt4_1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/.

Task: av-sync — Audio/Video-Synchronisation (Phase 4, Effort: 4–6 AT)
Status: Pending
Modell-Empfehlung: **OPUS** (high-Effort: Timing-Analyse)

Scope: Timing-Deltas zwischen Audio & Video messen, HLS-Offset prüfen, Korrektur implementieren.

Konkrete Schritte:

1. Timing-Instrumentation hinzufügen (Claude)
   refactor/runtime/hls_download.py:
   - ffmpeg-Spawn-Command loggen: welche Flags werden gesetzt?
   - Audio/Video-PTS in stderr parsen (falls möglich)
   - Logging: [AV_SYNC] audio_pts=1234ms, video_pts=1240ms, delta=+6ms

   refactor/player/player_render_mixin.py:
   - on_load-Callback → video.position_ms, video.duration snapshoten
   - Regelmäßig (z.B. alle 5s) position_ms + duration vergleichen
   - Logging: [AV_SYNC] pos=25s, duration=120s, drift=+2ms

2. Reproduce & Test (Claude + Copilot)
   HLS-Streams mit bekannten Sync-Problemen finden (lokal testen)
   Measure: Delta sammeln über 30s Playback
   Analyse: ist Offset konstant oder driftend?

   Test-Cases:
   - HLS-Stream (m3u8) mit großem Initial-Delay
   - Chaturbate Live-Stream (wenn möglich)
   - ffmpeg-Eingabe: MP4 mit separaten Audio/Video-Tracks

3. Korrektur implementieren (Claude)
   Option 1: ffmpeg-Parameter in hls_download.py / dl_cb.py
   - `-avoid_negative_ts` (PTS-Normalisierung)
   - `-af aresample=async=1` (Audio-Resample mit Async-Sync)
   - `-fflags +genpts` (generiere fehlende Timestamps)

   Option 2: post-play Timestamp-Adjustment in Flet
   - Nach Load-Event: initial Delta messen
   - Dann Position-Offset applizieren (schwieriger in Flet)

   Empfehlung: Option 1 (ffmpeg-seitig) ist sauberer.

4. Validierungs-Tests schreiben (Claude)
   - Test: HLS-Stream mit ±200ms Netzwerk-Delay → delta sollte <50ms bleiben
   - Test: Datei-Playback (MP4) → delta ~0ms
   - Test: Live-Playback → delta akzeptabel (<100ms)
   - Regression: bestehende Streams nicht verschlimmern

5. Verifikation durchführen
   python -m py_compile refactor/runtime/hls_download.py refactor/runtime/dl_cb.py
   python .\alt\archive\_verify_player_grid.py
   UI-Test: Stream abspielen, Audio/Video sind synchronized

6. Commit & Status
   Commit: "Implement AV sync: add timing instrumentation & ffmpeg corrections"
   av-sync → **Done** (Delta messbar & begrenzt)

Gate-Kriterien:
- Sync-Fehler <50ms in den meisten Szenarien
- Tests grün
- Keine Regression bei bestehenden Streams
'@

# ─────────────────────────────────────────────────────────────────────────
# Task 4-2: video_del Integration
# ─────────────────────────────────────────────────────────────────────────
$prompt4_2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/.

Task: video_del Integration (Phase 4, Effort: 3–4 AT)
Status: Pending
Modell-Empfehlung: Sonnet (medium-Effort)

Kontext: Inventar fertig (docs/video_del_inventory.md). video_del ist Python-Paket (HLS/DASH-Downloader).
Ziel: als Fallback zu yt-dlp nutzen für HLS-Streams.

Konkrete Schritte:

1. Feature-Gating-Strategie festlegen (Claude)
   Lese docs/video_del_inventory.md: welche Module sind relevant?
   - HLS-Downloader (`src/hls.py`): relevant für HLS-Streams
   - Extractor (`src/extractor.py`): optional
   - DASH-Downloader: nicht priorität

   Gating-Entscheidung in download_strategy.py:
   Fallback-Priorität: yt-dlp > video_del > ffmpeg

2. Modul-Adapter schreiben (Claude)
   Datei: refactor/runtime/video_del_adapter.py (neu)
   API:
   ```python
   def download_with_video_del(url, output_path):
       # video_del HLS-Downloader aufrufen
       # Return: (success, output_file, error_msg)
   ```
   Fehler-Handling: wenn video_del-Modul nicht importierbar → Fallback zu ffmpeg

3. add_sources() Erweiterung (Copilot)
   refactor/player/player_sources_mixin.py
   - Erkenne HLS-URLs (`.m3u8` Pfade oder Content-Type)
   - Optional: Extractor mit video_del testen
   - Label: "HLS (video_del)" wenn video_del gewählt

4. download_strategy.py Gating (Claude)
   Beschreibe neue Quelle:
   1. yt-dlp verfügbar? → nutze yt-dlp
   2. video_del-Modul importierbar? → nutze video_del
   3. ffmpeg fallback? → nutze ffmpeg mit Warnung
   Status-Text: "video_del HLS-Downloader" wenn gewählt

5. Regressions-Tests schreiben (Claude)
   - Test: HLS-URL mit yt-dlp verfügbar → yt-dlp genutzt (not video_del)
   - Test: HLS-URL ohne yt-dlp, video_del vorhanden → video_del genutzt
   - Test: HLS-URL, beide fehlen → ffmpeg fallback mit Warnung
   - Negativ-Test: beschädigte video_del-Module → Fehler-Message, nicht Crash

6. Verifikation durchführen
   python -m py_compile refactor/runtime/video_del_adapter.py refactor/runtime/download_strategy.py
   python .\alt\archive\_verify_player_grid.py

7. Commit & Status (3 Commits)
   - Commit A: "Add video_del_adapter.py wrapper"
   - Commit B: "Extend add_sources() for HLS + video_del detection"
   - Commit C: "Update download_strategy.py tool fallback order"
   - video_del → **Done**

Gate-Kriterien:
- Headless-Tests grün
- Fallback-Reihenfolge funktioniert
- Keine Regressions
'@

# ─────────────────────────────────────────────────────────────────────────
# Task 4-3: roomcards-slow-refresh — Performance
# ─────────────────────────────────────────────────────────────────────────
$prompt4_3 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/roomcards/.

Task: roomcards-slow-refresh — Performance-Debugging (Phase 4, Effort: 3–4 AT)
Status: Pending
Modell-Empfehlung: Sonnet (medium-Effort: Debugging + Caching)

Problem: Tag-Klicks reagieren nach mehreren Sekunden (UI blockiert).
Reset/Aktualisieren hinterlässt leere Ansicht.

Konkrete Schritte:

1. Flow-Instrumentation (Claude)
   refactor/roomcards/browser.py:
   - `_on_tag_check_change()`: [TIMER] Tag check at <time>
   - `_filtered_rooms()`: [TIMER] Filter completed at <time>, <count> rooms
   - `show_roomcards_results()`: [TIMER] Render started at <time>
   - `refresh_roomcard_images()`: [TIMER] Render complete at <time>
   Logging-Format: [TIMER] <method>: <ms>ms

2. Payload-Timing testen (Claude)
   Wenn Tag geklickt → wartet UI auf neuem Payload?
   Oder: alter Payload wird falsch gefiltert?
   Test: Tag-Klick + parallel Payload-Fetch → welcher ist Blocker?

3. Root-Cause beheben (Claude)
   Szenario A: Payload-Fetch zu langsam
   - Caching: letzte Payload in `_current_rooms`, Cache-TTL 30s
   - Reset/Refresh: Filter auf gecachtem Payload sofort applizieren
   - Dann async neuen Payload laden

   Szenario B: Filter-Logik zu langsam
   - Debounce: 300ms vor Filter-Aufruf

   Szenario C: Render zu langsam
   - Inkrementelles Rendering: nur changed Cards updaten

4. Caching-Impl (Claude)
   `_cached_rooms` + `_cache_timestamp`
   Getter: `_get_cached_rooms()` → return cache falls <TTL, sonst None
   On-Fetch: `_cached_rooms = new_payload`
   On-Reset: Filter auf `_cached_rooms` wenn verfügbar

5. Debounce-Impl (Copilot)
   `_on_tag_check_change()`: asyncio task mit 300ms debounce
   Cancel previous task, starte neuen
   Nur einmal pro 300ms Filter-Aufruf

6. Regressions-Tests (Claude)
   - Test: Tag-Klick → UI reagiert <500ms (vorher mehrere Sekunden)
   - Test: Reset → Grid neu mit altem Payload, nicht leer
   - Test: schnelle Tag-Klicks → debounce verhindert 10x Neu-Filter
   - Performance: 1000 Rooms in <1s filtern

7. Verifikation durchführen
   python -m py_compile refactor/roomcards/browser.py refactor/roomcards/browser_actions.py
   python .\alt\archive\_verify_player_grid.py

8. Commit & Status (3 Commits)
   - Commit A: "Add instrumentation: tag-click & filter-flow timings"
   - Commit B: "Implement payload caching & debounce"
   - Commit C: "Optimize render: incremental card updates"
   - roomcards-slow-refresh → **Done**

Gate-Kriterien:
- Tag-Click-Latenz <500ms
- Reset zeigt Rooms (nicht leer)
- Debounce wirkt messbar
'@

# ============================================================================
# PHASE 5: Polish & Maintenance (2–3 Tage)
# ============================================================================

# ─────────────────────────────────────────────────────────────────────────
# Task 5-1: Regressions-Test Comprehensive
# ─────────────────────────────────────────────────────────────────────────
$prompt5_1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).

Task: Regressions-Test Comprehensive (Phase 5, Effort: 2–3 AT)
Status: Last phase
Modell-Empfehlung: Sonnet (medium-Effort)

Scope: Alle neuen Features der Phase 2-4 mit Regression-Tests absichern.
Ziel: <20 Failures (nur Feature-Gaps, keine echten Bugs).

Konkrete Schritte:

1. Test-Matrix pro Feature (Claude)
   RCW3:
   - _test_preview_hover_starts_stream()  ✓ (Phase 0)
   - _test_preview_ffmpeg_missing_fallback()  (Phase 0)
   - _test_preview_hover_stops_on_dialog_close()  (Phase 0)

   RCW2:
   - _test_web_ui_api_rooms()  (Phase 2)
   - _test_web_ui_api_handoff_live_start()  (Phase 2)
   - _test_web_ui_api_error_fallback()  (Phase 2)

   av-sync:
   - _test_av_sync_hls_flags()  (Phase 4)
   - _test_av_sync_timing_delta()  (Phase 4)

   video_del:
   - _test_video_del_fallback_no_ytdlp()  (Phase 4)

   volume-controls:
   - _test_master_volume_setter()  ✓ (Phase 0)
   - _test_volume_fade_smooth()  (Phase 0)

   roomcards-refresh:
   - _test_tag_click_responsive()  (Phase 4)
   - _test_reset_filters_non_empty()  (Phase 4)

2. Headless-Test-Matris aufbauen (Claude)
   Pro Feature: min. Happy-Path + 1–2 Fehlerfall
   Format: def _test_<feature>_<case>(): ...
   Assertions: prüfe Rückgabewert, State, Logs

3. UI-Smoke-Tests (Copilot)
   Starte Player, Roomcards
   Add 3 Sources (local file, HLS, HTTP)
   Prüfe: Mini-Details sichtbar, Status-Text korrekt
   Öffne Roomcards, suche, Live-Start, Download-Dialog
   Prüfe: kein Crash, UI responsive

4. Performance-Tests (Claude)
   - Roomcards 1000+ Rooms: Filter <1s
   - Preview-Hover: Stream startet <2s
   - Download-Dialog-Open <500ms
   - Volume-Slider: Fade smooth (keine Pops)

5. Verifikation durchführen
   python .\alt\archive\_verify_player_grid.py
   Ziel: Alle neuen Tests grün, Failures <20 (nur Feature-Gaps)

6. Commit & Status
   Commit: "Expand regression tests: all Phase 2-4 features"
   Regressions-Tests → **Done**

Gate-Kriterien:
- Alle neuen Feature-Tests grün
- Keine Regression in bestehenden Tests
- <20 Failures gesamt (akzeptabel)
'@

# ─────────────────────────────────────────────────────────────────────────
# Task 5-2: UI-Polish & Dokumentation
# ─────────────────────────────────────────────────────────────────────────
$prompt5_2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).

Task: UI-Polish & Dokumentation (Phase 5, Effort: 1–2 AT)
Status: Last phase
Modell-Empfehlung: Haiku/Sonnet (low-medium Effort)

Scope: Deutsche UI-Texte konsistent, Layout-Glitches beheben, Dokumentation aktualisieren.

Konkrete Schritte:

1. UI-Text-Audit (Copilot)
   Suche nach englischen Labels: grep "Open", "Download", "Save", etc. in *.py
   Übersetzen zu Deutsch falls noch englisch
   Konsistenz prüfen:
   - "Raumkarten" vs. "Roomcards" → einheitlich
   - "Live starten" vs. "Play Live" → einheitlich
   - Status-Texte durchkonsultieren

2. Layout-Fixes (Copilot)
   Responsiveness auf 1024px Breite prüfen (schmale Fenster)
   Button-Größen, Abstände, Text-Overflow
   Web-UI: CSS Media-Queries für Mobile (falls relevant)

3. Dokumentation aktualisieren (Claude)
   CLAUDE.md:
   - Neue Commands: python -m refactor.player --roomcards-only
   - Neue Feature-Beschreibungen (RCW2, RCW3, av-sync)

   TODO_COPILOT_RUNBOOK.md:
   - Lanes auf Done setzen (RCW3, volume-controls, etc.)
   - Neue Runbook-Einträge für Future-Work (RL2, weitere Features)

   docs/plan_complete_roadmap.md:
   - Completion-Datum updaten
   - Tatsächliche Effort vs. Schätzung
   - Learnings & Blocker dokumentieren

4. Verifikation durchführen
   python -m py_compile refactor/player/*.py refactor/roomcards/*.py
   python .\alt\archive\_verify_player_grid.py

5. Commit & Status (2 Commits)
   - Commit A: "UI Polish: German labels & responsive fixes"
   - Commit B: "Docs: update CLAUDE.md & Runbook post-Phase-4"
   - UI-Polish → **Done**

Gate-Kriterien:
- 100% deutsche Labels (kein Englisch in UI)
- Layout responsive auf 1024px
- Dokumentation aktuell
'@

# ============================================================================
# Dispatcher
# ============================================================================

if ($Phase -ne "") {
    # Phase-Modus: alle Tasks einer Phase
    switch ($Phase) {
        "0" {
            Run-Task "0-1: RCW3 Finalisierung" "0" $SONNET "medium" $prompt0_1
            Run-Task "0-2: volume-controls Finalisierung" "0" $SONNET "medium" $prompt0_2
        }
        "1" {
            Run-Task "1-1: RCW1 Hybrid-Architektur" "1" $OPUS "high" $prompt1_1
            Run-Task "1-2: test-suite Migration" "1" $SONNET "medium" $prompt1_2
        }
        "2" {
            Run-Task "2-1: RCW2 Web-UI v1" "2" $OPUS "high" $prompt2_1
            Run-Task "2-2: RCW3 Integration" "2" $SONNET "medium" $prompt2_2
        }
        "3" {
            Write-Host "PHASE 3: DIST2B ist manuelles Testing (externe VM)." -ForegroundColor Yellow
            Write-Host "Schritte siehe run_roadmap.ps1 -Task 3-1" -ForegroundColor Yellow
            Write-Host ""
            Run-Task "3-1: DIST2B Clean-Windows Smoke (MANUAL)" "3" "N/A" "medium" $prompt3_1
            Run-Task "3-2: DIST2C Minimal Fixes (conditional)" "3" $SONNET "medium" $prompt3_2
        }
        "4" {
            Write-Host "PHASE 4: Alle 3 Tasks können parallel laufen." -ForegroundColor Cyan
            Write-Host "Parallel-Execution: av-sync, video_del, roomcards-refresh" -ForegroundColor Cyan
            Write-Host ""
            # Sequential für dieses Beispiel, aber könnten parallel laufen
            Run-Task "4-1: av-sync Timing & Fixes" "4" $OPUS "high" $prompt4_1
            Run-Task "4-2: video_del Integration" "4" $SONNET "medium" $prompt4_2
            Run-Task "4-3: roomcards-slow-refresh" "4" $SONNET "medium" $prompt4_3
        }
        "5" {
            Run-Task "5-1: Regressions-Tests Comprehensive" "5" $SONNET "medium" $prompt5_1
            Run-Task "5-2: UI-Polish & Dokumentation" "5" $HAIKU "low" $prompt5_2
        }
        default {
            Write-Host "Ungültige Phase: $Phase. Gültig: 0, 1, 2, 3, 4, 5" -ForegroundColor Red
            exit 1
        }
    }
    exit 0
}

# Task-Modus
switch ($Task) {
    # Phase 0
    "0-1" { Run-Task "0-1: RCW3 Finalisierung" "0" $SONNET "medium" $prompt0_1 }
    "0-2" { Run-Task "0-2: volume-controls Finalisierung" "0" $SONNET "medium" $prompt0_2 }

    # Phase 1
    "1-1" { Run-Task "1-1: RCW1 Hybrid-Architektur" "1" $OPUS "high" $prompt1_1 }
    "1-2" { Run-Task "1-2: test-suite Migration" "1" $SONNET "medium" $prompt1_2 }

    # Phase 2
    "2-1" { Run-Task "2-1: RCW2 Web-UI v1" "2" $OPUS "high" $prompt2_1 }
    "2-2" { Run-Task "2-2: RCW3 Integration" "2" $SONNET "medium" $prompt2_2 }

    # Phase 3
    "3-1" { Run-Task "3-1: DIST2B Clean-Windows (MANUAL)" "3" "N/A" "medium" $prompt3_1 }
    "3-2" { Run-Task "3-2: DIST2C Minimal Fixes" "3" $SONNET "medium" $prompt3_2 }

    # Phase 4
    "4-1" { Run-Task "4-1: av-sync Timing & Fixes" "4" $OPUS "high" $prompt4_1 }
    "4-2" { Run-Task "4-2: video_del Integration" "4" $SONNET "medium" $prompt4_2 }
    "4-3" { Run-Task "4-3: roomcards-slow-refresh" "4" $SONNET "medium" $prompt4_3 }

    # Phase 5
    "5-1" { Run-Task "5-1: Regressions-Tests" "5" $SONNET "medium" $prompt5_1 }
    "5-2" { Run-Task "5-2: UI-Polish & Docs" "5" $HAIKU "low" $prompt5_2 }

    "all" {
        Write-Host "`n" + ("=" * 80) -ForegroundColor Green
        Write-Host "  VOLLSTÄNDIGE ROADMAP: Alle 13 Tasks" -ForegroundColor Green
        Write-Host ("=" * 80) -ForegroundColor Green
        Write-Host "`nStarte Phase 0 → 5 (sequenziell). Dauer: ~45 Arbeitstage.`n" -ForegroundColor Green

        # Phase 0
        Run-Task "0-1: RCW3 Finalisierung" "0" $SONNET "medium" $prompt0_1
        Run-Task "0-2: volume-controls Finalisierung" "0" $SONNET "medium" $prompt0_2

        # Phase 1
        Run-Task "1-1: RCW1 Hybrid-Architektur" "1" $OPUS "high" $prompt1_1
        Run-Task "1-2: test-suite Migration" "1" $SONNET "medium" $prompt1_2

        # Phase 2
        Run-Task "2-1: RCW2 Web-UI v1" "2" $OPUS "high" $prompt2_1
        Run-Task "2-2: RCW3 Integration" "2" $SONNET "medium" $prompt2_2

        # Phase 3
        Write-Host "`n[SKIP Phase 3: DIST2B ist manuelles Testing auf VM]`n" -ForegroundColor Yellow

        # Phase 4
        Run-Task "4-1: av-sync Timing & Fixes" "4" $OPUS "high" $prompt4_1
        Run-Task "4-2: video_del Integration" "4" $SONNET "medium" $prompt4_2
        Run-Task "4-3: roomcards-slow-refresh" "4" $SONNET "medium" $prompt4_3

        # Phase 5
        Run-Task "5-1: Regressions-Tests" "5" $SONNET "medium" $prompt5_1
        Run-Task "5-2: UI-Polish & Docs" "5" $HAIKU "low" $prompt5_2

        Write-Host "`n" + ("=" * 80) -ForegroundColor Green
        Write-Host "  ✅ ALLE TASKS ABGESCHLOSSEN" -ForegroundColor Green
        Write-Host ("=" * 80) -ForegroundColor Green
        Write-Host ""
        git log --oneline -10
    }

    default {
        Write-Host @"
Unbekannter Task: $Task

Gültige Task-IDs (Phase-Nummer-Task-Nummer):
  Phase 0: 0-1 (RCW3), 0-2 (volume-controls)
  Phase 1: 1-1 (RCW1), 1-2 (test-suite)
  Phase 2: 2-1 (RCW2), 2-2 (RCW3-Integration)
  Phase 3: 3-1 (DIST2B-Manual), 3-2 (DIST2C-Fixes)
  Phase 4: 4-1 (av-sync), 4-2 (video_del), 4-3 (roomcards-refresh)
  Phase 5: 5-1 (Regression-Tests), 5-2 (UI-Polish)

Oder Phase-Modus: -Phase 0, -Phase 1, ... -Phase 5
Oder alle: -Task all

Beispiel:
  .\run_roadmap.ps1 -Task 0-1           # Nur RCW3
  .\run_roadmap.ps1 -Phase 1            # Alle Phase-1-Tasks
  .\run_roadmap.ps1 -Task all           # Vollständige Roadmap
"@ -ForegroundColor Red
        exit 1
    }
}
