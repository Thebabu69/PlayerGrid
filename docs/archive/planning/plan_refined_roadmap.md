# Verfeinerte Roadmap — Basierend auf Code-Analyse

Completed tasks have been moved to the archive: docs/archiv_tasks_done_20260710.md. Refer to that file for details on finished items.



**Status:** 🔵 REFERENCE — Hintergrund & Justification  
**Gültig ab:** 2026-06-29  
**Siehe auch:** [ROADMAP_INDEX.md](ROADMAP_INDEX.md) für Übersicht aller Roadmaps

**Basis:** Deep Code Analysis Report (Agent-Recherche)  
**Zweck:** Erklärt warum ursprüngliche Schätzungen zu optimistisch waren (37–56 AT → 63–94 AT)

---

## TL;DR — Zusammenfassung

**Dieser Plan:** Tiefere Analyse — warum die Roadmap 63–94 Arbeitstage statt 37–56 dauert.  
**Hauptbottleneck:** Phase 2 (RCW2 Web-UI) = 20–28 AT, nicht 8–12 AT wie ursprünglich gedacht.  
**Zeitleiste:** ~75 AT = 40 Tage (vs. ~25 Tage ursprünglich).  
**Empfehlung:** Starte mit `plan_final.md` (11–19 Tage ohne Web-UI). Nutze diesen Plan als Referenz für zukünftige Phasen.

---

## Executive Summary

### Neue Effort-Schätzungen (vs. ursprünglich)

| Phase | Urspr. | Realistisch | Δ | Grund |
|---|---|---|---|---|
| **Phase 0** | 5–7 AT | 12–20 AT | +100% | volume-controls viel größer, Fade + Master |
| **Phase 1** | 6–9 AT | 7–10 AT | +10% | Tests sind wartbar |
| **Phase 2** | 10–15 AT | 25–35 AT | +50%+ | RCW2 Web-UI 0% done, komplette Neuentwicklung |
| **Phase 3** | 3–6 AT | 4–8 AT | +30% | Bundling-Fixes nötig |
| **Phase 4** | 10–14 AT | 12–16 AT | +10% | av-sync teilweise fertig, video_del klarer |
| **Phase 5** | 3–5 AT | 3–5 AT | ± 0 | Unverändert |
| **TOTAL** | **37–56 AT** | **63–94 AT** | **+80% ⚠️** | Web-UI ist Bottleneck |

**Neue Zeitleiste:**
- Ursprung: ~45 AT = ~25 Tage (bei 4-5h/Tag)
- Realistisch: ~75 AT = **~40 Tage**
- **Best Case (Phase 1 statt 0):** 10–15 Tage
- **Full Release:** 5–6 Wochen (intensiv) oder 2–3 Monate (normal-Pace)

---

## Detaillierte Phase-Analysen

### PHASE 0: RCW3 + volume-controls (12–20 AT)

#### Task 0-1: RCW3 Finalisierung (4–6 AT)

**Status quo:**
- ✅ JpegStreamer Kern zu 75% funktionsfähig
- ✅ ffmpeg-Spawn, JPEG-Parsing, Thread-Management arbeiten
- ❌ Fehlerbehandlung ist minimal (Silent-Fails)
- ❌ Keine Timeout-Logik bei Stream-Pausen
- ❌ `FileNotFoundError` bei ffmpeg-Start wird ignoriert

**Konkrete Schritte:**

1. **Exception-Handling hardening** (1–2 AT)
   - `preview_stream.py` Zeile 99-101: `FileNotFoundError` → UI-Feedback
   - `_read_frames()` Zeile 137-140: Exception-Handling weniger liberal
   - Timeouts bei langen Frame-Reads
   - Test: 3+ Fehlerfall-Szenarien

2. **Stream-Error Unterscheidung** (1 AT)
   - Distinguieren zwischen:
     - ffmpeg nicht vorhanden → "Installieren Sie ffmpeg"
     - Stream-URL ungültig → "Room offline oder URL beschädigt"
     - Timeout → "Stream zu langsam, bricht ab"
   - UI-Fallback zeigen (statisches Bild)

3. **Thread-Cleanup Verify** (1 AT)
   - Prüfe: nach Dialog-Close keine orphan ffmpeg-Prozesse
   - Headless Test mit subprocess-Liste
   - Regression: _stop_active_preview() ist idempotent

4. **Performance-Guard validieren** (1 AT)
   - Max 1 JpegStreamer gleichzeitig (_active_preview_key)
   - Schnelle Hovers → alter Streamer stoppt
   - Timeout: Streamer nach 10s inaktivität stoppen

**Deliverable:** RCW3 → **Moved to docs/archiv_tasks_done_20260710.md** (robust + error-handling)

---

#### Task 0-2: volume-controls Finalisierung (8–14 AT)

**Status quo:**
- ✅ Per-Player Volume Slider: 0–100 funktioniert
- ✅ on_change Event feuert (aber zu oft)
- ❌ **Master Volume fehlt komplett** (0% — kein globaler Regler für alle Spieler)
- ❌ **Fade (Smooth Transition) fehlt** (0% — sofort-Lautstärkeänderung)
- ❌ **Presets fehlen** (0% — z.B. 50%/75%/100% Schnellzugriff)
- ❌ Persistierung nicht vorhanden

**Konkrete Schritte:**

**Teil A: on_change → on_change_end Optimization** (0.5 AT)
- `player_render_mixin.py` Zeile 327-336: Slider `on_change` → `on_change_end`
- Grund: Jeder Pixel-Drag triggert sonst 50+ Events
- Regression: Slider muss noch reagieren

**Teil B: Master-Volume implementieren** (4–6 AT)

Zentrale Lautstärke-Regelung über alle Player:

```python
# In PlayerGridFlet:
self._master_volume = 100  # 0-100

# Formel pro Player:
effective_volume = (player_volume * master_volume) / 10000

# Settings persistent:
self._app_settings["master_volume"] = 100
```

**UI-Placement:**
- Toolbar oder Status-Bereich (neben "Kein aktiver Player")
- Label: "Master:" + Slider (0–100)
- Handler: `_on_master_volume_change(value)`

**Umsetzung (3–4 AT):**
1. Neue Feld `_master_volume` in PlayerGridFlet
2. Getter/Setter mit Effekt-Berechnung
3. UI-Slider verdrahten
4. Settings Save/Load
5. Regression-Tests: Master 50% + Pro 100% = effective 50%

**Teil C: Fade-on-Change (Smooth Transitions)** (2–3 AT)

Statt sofort Volume setzen: Fade über 1s linear

```python
# Pseudo-Code
async def _apply_volume_fade(self, video, target_volume, duration_ms=1000):
    start_volume = video.volume
    steps = 20
    for i in range(steps):
        progress = i / steps
        intermediate = start_volume + (target_volume - start_volume) * progress
        video.volume = intermediate
        await asyncio.sleep(duration_ms / steps / 1000)
```

**Problem:** Flet Video Control unterstützt möglicherweise keine schrittweisen Volume-Updates während Playback. → Test erforderlich, Fallback: keine Fade

**Umsetzung (1–2 AT):**
1. Fade-Hilfsmethode schreiben
2. on_change_end Handler mit Fade aufrufen
3. Test: Fade klingt smooth (Signal-Qualität)
4. Fallback: wenn Flet kein schrittweises Volume unterstützt → sofort setzen

**Teil D: Presets (optional, nur wenn Zeit)** (1 AT)
- 4 TextButton: "25%", "50%", "75%", "100%"
- Setzen Master-Volume
- Label: "Presets:" neben Master-Slider

**Gate-Kriterien:**
- on_change_end arbeitet (Slider-Drag single Event)
- Master Volume funktioniert (effective = master × per / 10000)
- Fade vorhanden (oder Fallback dokumentiert)
- Settings persistent
- Headless-Tests grün

**Risiko:** Flet Video Control könnte keine async Volume-Updates unterstützen → wenn ja, Fallback zu sofort-Änderung

---

### PHASE 1: RCW1 + test-suite (7–10 AT)

#### Task 1-1: RCW1 Designplan (4–6 AT)

**Status quo:**
- ✅ 85% der Infrastruktur vorhanden (CLI, IPC, Callbacks)
- ✅ Roomcards sind modular separierbar
- ⚠️ Dokumentation unklar (hybrid-Architektur nicht explizit geplant)

**Konkrete Schritte:**

1. **Hybrid-Modell dokumentieren** (2 AT)
   - Source-Mode vs. Dist-Mode Unterschiede klar machen
   - CLI-Parameter: `--roomcards-only`, `--open-roomcards` etc.
   - Entry-Points: `refactor/player/__main__.py`, `refactor/roomcards/web_app.py` (neu für Phase 2)

2. **IPC-Schnittstellen spezifizieren** (1 AT)
   - **Live-Start:** Roomcards → Player (`build_main_entry_command([url])`)
   - **Download-Start:** Roomcards → Player (`download_mode=True`)
   - **Heartbeat:** Player → Roomcards (JSON Heartbeat-File, 15s Interval)
   - **Favoriten:** Settings-File `.app_settings.json["favorite_rooms"]`

3. **Packaging & Fallbacks dokumentieren** (1 AT)
   - PyInstaller Bundling für Web-Assets (Phase 2)
   - Browser-öffnen: webbrowser.open() mit Fallback
   - Port 8000 blockiert? → Random Port + Dialog

4. **Risiken adressieren** (0.5 AT)
   - IPC Race-Conditions (Inbox/Heartbeat)
   - Callback-Typ-Sicherheit
   - Status-Sync zwischen Prozessen

**Deliverable:** `docs/plan_rcw1_hybrid_architecture.md` (~2 KB Designdoc)

**Gate:** Designplan bestätigt, keine offenen Fragen

---

#### Task 1-2: test-suite Migration (3–4 AT)

**Status quo:**
- ✅ 90% der Tests sind lauffähig
- ✅ 175 Test-Funktionen vorhanden
- ⚠️ 64 verbleibende Failures (API-Unterschiede, Mocks veraltet)

**Konkrete Schritte:**

1. **Failures kategorisieren** (0.5 AT)
   - Analysiere Output: Missing Methods vs. API-Renames vs. State-Zugriff
   - Gruppiere nach Ursache

2. **API-Renames fixen** (1 AT)
   - Beispiel: `tag_checks` vs. `tag_chips`
   - Beispiel: `_toggle_tag` vs. `_on_tag_check_change`
   - Test-Code anpassen an neue API

3. **State-Access Mocks updaten** (1 AT)
   - Neue Entry-Dict Struktur? (z.B. neue Keys)
   - Neue Mixin-Reihenfolge in MRO?
   - Mock-Setup synchron mit aktuellem Code

4. **Feature-Gap Tests hinzufügen** (0.5 AT)
   - RCW3: `_test_preview_hover_starts_jpeg_stream()`
   - volume-controls: `_test_master_volume_setter()`
   - Pro neues Feature min. 1 Happy-Path + 1 Fehlerfall

5. **Verifikation** (0.5 AT)
   - `python _verify_player_grid.py`
   - Ziel: 64 → <20 Failures (nur echte Feature-Gaps)

**Deliverable:** Tests <20 Failures, neue Features haben Regressions

**Gate:** Headless Tests grün

---

### PHASE 2: RCW2 + RCW3-Integration (25–35 AT) ⚠️ LARGEST PHASE

**Status quo:** RCW2 Web-UI ist **0% implementiert**

Dieser Phase ist der **kritische Bottleneck** für die komplette Roadmap!

#### Task 2-1: RCW2 Web-UI Backend + Frontend (20–28 AT)

**Architektur:**
```
Player (Flet)  ←→  Web-UI (FastAPI + React/Vue)
   ↓
   └─ localhost:8000/api/rooms
   └─ localhost:8000/api/search?q=...
   └─ localhost:8000/api/heartbeat
   └─ localhost:8000/handoff/play?url=...
```

**Task-Aufteilung:**

**A: Backend (FastAPI) — 8–12 AT**

1. **Datei: `refactor/roomcards/web_app.py` (neu)**

```python
from fastapi import FastAPI
from fastapi.responses import FileResponse
from refactor.roomcards.roomlist_client import RoomlistClient
from refactor.roomcards.browser import RoomcardsBrowser

app = FastAPI()
client = RoomlistClient()

@app.get("/api/rooms")
async def list_rooms(tags: str = "", keywords: str = ""):
    # Nutze RoomcardsBrowser._filtered_rooms()
    pass

@app.get("/api/search")
async def search(q: str):
    # Keyword-Filter
    pass

@app.get("/api/heartbeat")
async def get_heartbeat():
    # read_main_app_heartbeat()
    pass

@app.post("/handoff/play")
async def handoff_play(url: str, room: dict):
    # build_main_entry_command([url])
    pass

@app.get("/")
async def index():
    return FileResponse("web/index.html")
```

**Aufgaben:**
- Integriere `RoomlistClient` & `RoomcardsBrowser`
- Exporre alle Filter-Operationen als API
- Error-Handling für API-Timeouts
- CORS-Header (falls nötig)
- Starten: `app.run(host="localhost", port=8000)`

**Effort:** 6–8 AT (Backend-Logik + API-Design)

2. **Datei: `refactor/roomcards/web/index.html` (neu)**

```html
<!DOCTYPE html>
<html>
<head>
  <title>Roomcards</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <div id="search">
    <input type="text" id="search-box" placeholder="Suchen..." />
  </div>
  <div id="tags">
    <!-- Tag-Checkboxes via JS -->
  </div>
  <div id="grid">
    <!-- Room-Grid via JS -->
  </div>
  <script src="app.js"></script>
</body>
</html>
```

**Aufgaben:**
- Grid-Layout (CSS Grid, 4–6 Spalten)
- Responsive Design (Mobile support?)
- Dark-Mode (match Player-Theme?)
- Card-Styling: Titel, Bild, 3 Buttons (Live, Download, Link)

**Effort:** 4–6 AT (HTML/CSS/JS)

**B: Frontend (Vue/React oder Vanilla JS) — 6–8 AT**

**Option 1: Vanilla JS + HTML** (schneller, 4–5 AT)
```javascript
// app.js
async function loadRooms() {
  const resp = await fetch('/api/rooms');
  const data = await resp.json();
  renderGrid(data.rooms);
}

document.getElementById('search-box').addEventListener('input', async (e) => {
  const q = e.target.value;
  const resp = await fetch(`/api/search?q=${q}`);
  const data = await resp.json();
  renderGrid(data.rooms);
});

function renderGrid(rooms) {
  const grid = document.getElementById('grid');
  grid.innerHTML = rooms.map(room => `
    <div class="card">
      <img src="${room.img}" />
      <h3>${room.username}</h3>
      <button onclick="playRoom('${room.username}')">Live</button>
      <button onclick="downloadRoom('${room.username}')">Download</button>
      <button onclick="openRoomLink('${room.room_url}')">Link</button>
    </div>
  `).join('');
}

async function playRoom(username) {
  await fetch(`/handoff/play?url=${username}&mode=play`);
}
```

**Option 2: Vue.js oder React** (moderner, 6–8 AT)
- Komplex-Handling (Tags, Keywords, Pagination)
- State-Management
- Bessere Wartbarkeit

**Empfehlung:** Vanilla JS für MVP (Phase 2), Vue später wenn nötig

**Effort:** 4–5 AT (Vanilla) oder 6–8 AT (Framework)

**C: Integration & Testing — 4–6 AT**

1. **Handoff verdrahten**
   - Live-Start: `fetch('/handoff/play', {url, room})`
   - Download-Start: `fetch('/handoff/download', {url, room})`
   - Backend spawne neuen Player via `build_main_entry_command()`

2. **Fallback-Handling**
   - Backend nicht erreichbar? → LocalStorage-Cache
   - CORS-Fehler? → Proxy-Route im Backend
   - Browser nicht installiert? → Dialog mit URL-Copy-Button

3. **Regression-Tests**
   - `/api/rooms` gibt JSON zurück
   - `/api/search` filtert korrekt
   - Handoff-Callbacks funktionieren
   - Fallback-Szenarien (keine Crashes)

**Effort:** 2–3 AT

**Total Task 2-1:** 20–28 AT

---

#### Task 2-2: RCW3 Integration auf Web (3–5 AT)

**Scope:** Preview-Rooms im Web-UI (JPEG-Stream beim Hover)

1. **Preview-URL Standardisierung** (0.5 AT)
   - Room → Preview-URL: `https://roompreview.chaturbate.com/{username}.jpg`
   - Oder: JPEG-Stream-URL wenn verfügbar
   - Fallback: statisches Bild

2. **Web-UI Hover-Handler** (1–2 AT)
   - JS: `on_mouseover` → `fetch('/api/preview?room={username}')`
   - Backend startet JpegStreamer oder gibt URL zurück
   - Frontend: `<img src="...">` aktualisieren

3. **JpegStreamer Backend** (1 AT)
   - Endpoint: `@app.get("/api/preview")`
   - Starten: `preview_stream.py:JpegStreamer(url)`
   - Streamen: `http://localhost:8001/stream` (MJPEG)

4. **Performance-Guard** (0.5 AT)
   - Max 1 Stream gleichzeitig
   - Timeout nach 10s Inaktivität

**Gate:** Hover startet Preview, keine Prozess-Leaks

---

### PHASE 3: DIST2B + DIST2C (4–8 AT)

#### Task 3-1: DIST2B Bundling-Fixes (2–4 AT)

**Bekannte Probleme:**

1. **video_del nicht gebündelt** (1 AT)
   - `build_player_exe.ps1`: Ergänze `--collect-all "video_del"`
   - Test: Packaged App hat video_del importierbar

2. **dl_cb.py Quellcode-Bundling** (0.5 AT)
   - `dl_cb.py` ist aktuell Quellcode, nicht Binary
   - Fix: `--add-data "refactor/runtime/dl_cb.py;refactor/runtime"`
   - oder: in PyInstaller Hook eintragen

3. **Path-Auflösung für Logs** (0.5 AT)
   - Logs sollten in `%APPDATA%\PlayerGrid\logs` sein, nicht exe-Directory
   - Fix in `core.py`: `app_path()` für Frozen-App anpassen

4. **Tool-Discovery-Test** (1 AT)
   - Test dass `resolve_command("ffmpeg")` in packaged App funktioniert
   - Test dass `resolve_command("yt-dlp")` in packaged App funktioniert
   - Test dass `resolve_command("video_del")` fallback funktioniert

**Smoke-Test auf VM:** (2–3 AT, manuell)
- Starte `dist\PlayerGrid.exe`
- 6 Release-Blocking-Kriterien prüfen (aus Runbook)
- Screenshots sammeln

---

#### Task 3-2: DIST2C Minimal Fixes (1–4 AT, conditional)

Falls DIST2B Fails:
- Root-Cause identifizieren
- Minimal-Fix umsetzen (keine Features)
- Local Pre-Test
- Rebuild & Re-Test

---

### PHASE 4: Opt-In Features (12–16 AT, parallel)

Können alle parallel laufen (nach Phase 2):

#### Task 4-1: av-sync HLS + dl_cb (3–5 AT)

**Status quo:**
- ✅ HLS Downloads: 60% done (aresample=async=1)
- ❌ Chaturbate Downloads (dl_cb.py): 0% — kein AV-Sync

**Aufgaben:**

1. **HLS-Download finalisieren** (0.5 AT)
   - Verify: `-af aresample=async=1:min_hard_comp=0.1` funktioniert
   - Test mit echtem HLS-Stream
   - Regression: bestehende Downloads nicht langsamer

2. **dl_cb.py AV-Sync hinzufügen** (1–2 AT)
   - Zeile 130-150: yt-dlp-Nutzung
   - Kann yt-dlp aresample-Parameter übergeben?
   - Oder: ffmpeg-Post-Processing für dl_cb-Downloads

3. **Tests & Verifikation** (1–2 AT)
   - Test: HLS-Stream mit ±200ms Delay → delta <50ms
   - Test: Chaturbate-Stream Sync OK
   - Regression: bestehende Streams nicht verschlimmert

**Gate:** av-sync <50ms in meisten Szenarien

---

#### Task 4-2: video_del Integration (5–8 AT)

**Status quo:**
- ✅ Dokumentation: `docs/video_del_inventory.md`
- ⚠️ Integration: 30% (CLI vorhanden, aber dl_video_dl.py unvollständig)

**Aufgaben:**

1. **dl_video_dl.py komplettieren** (2–3 AT)
   - Nimmt HLS-URL, nutzt video_del.src.hls.HLSDownloader
   - Error-Handling für fehlende Dependencies
   - Resume-Logik (video_del ist chunk-basiert)

2. **Feature-Gating in download_strategy.py** (1 AT)
   - Fallback-Priorität: yt-dlp > video_del > ffmpeg
   - Tool-Check: `import video_del` funktioniert?
   - Status-Text: "video_del" wenn gewählt

3. **Regressions-Tests** (1–2 AT)
   - Test: HLS + yt-dlp verfügbar → yt-dlp genutzt (nicht video_del)
   - Test: HLS + video_del verfügbar, kein yt-dlp → video_del genutzt
   - Test: beide fehlen → ffmpeg Fallback
   - Negativ: video_del Crash → nicht-fatal, mit Warnung

4. **Packaging-Integration** (0.5 AT)
   - Bundling in build_player_exe.ps1 prüfen
   - DIST2C: Falls nötig, video_del Bundling fixen

**Gate:** Fallback-Reihenfolge funktioniert, keine Regressions

---

#### Task 4-3: roomcards-slow-refresh (5–8 AT)

**Identifizierte Bottlenecks:**
- API-Fetch zu langsam (blockiert UI)
- Tag-Filter iteriert alle Rooms × Tags
- Bild-Update lädt sequenziell
- Keine Caching-Logik

**Aufgaben:**

1. **Caching implementieren** (2–3 AT)
   - `_cached_rooms` + `_cache_timestamp` (TTL 30s)
   - Payload-Cache bei jedem Fetch aktualisieren
   - Filter sofort auf Cache applizieren, async neue Daten laden

2. **Tag-Click Debounce** (1–2 AT)
   - asyncio task mit 300ms debounce
   - Nur eine Filter-Aktion pro 300ms
   - schnelle Klicks kombinieren

3. **Parallel Image Fetch** (1–2 AT)
   - Statt sequenziell (50+ Bilder × 500ms = 25s)
   - Nutze `asyncio.gather()` oder ThreadPool (max 4 parallel)
   - Zeichen-Zeit sinkt auf 2–3s

4. **Regression-Tests** (1 AT)
   - Tag-Click-Latenz <500ms (vorher 10+ Sekunden)
   - Reset zeigt Rooms (nicht leer)
   - 1000 Rooms Filter <1s

**Gate:** Tag-Click <500ms, Reset nicht-leer

---

### PHASE 5: Polish & Maintenance (3–5 AT)

#### Task 5-1: Regression-Tests Comprehensive (2 AT)

Alle Features der Phase 2-4 mit min. Happy-Path + 1 Fehlerfall testen

#### Task 5-2: UI-Polish & Dokumentation (1–2 AT)

- Deutsche Labels 100% konsistent
- Responsive auf 1024px Breite
- Dokumentation (CLAUDE.md, Runbook) aktualisieren

---

## CRITICAL PATH & SEQUENZIALISIERUNG

```
Phase 0  (12–20 AT)     → BLOCKIERT NICHTS, kann parallel T16 laufen
Phase 1  (7–10 AT)      → Hängt von Phase 0 ab (z.T.)
Phase 2  (25–35 AT) ⚠️  → BLOCKIERT Phase 3 + 4 (Web-UI ist Release-Gate)
   │
   └─→ Phase 3 (4–8 AT) → Nach Phase 2
       Phase 4 (12–16 AT) → Nach Phase 2 (parallel möglich)
       Phase 5 (3–5 AT) → Nach Phase 4

PARALLEL:
- T16 Tests während Phase 0-1 (unabhängig)
- Phase 4 Tasks während Phase 3 (unabhängig)
```

---

## RELEASE-SZENARIEN

### Szenario A: Minimal Viable (6–8 Wochen, 1–2 Personen)

**Scope:** Phase 0-1 + DIST2B + bestehende Roomcards

- Zeit: 25–35 AT
- Inhalt: RCW3 finalisierung, volume-controls, test-suite, Hybrid-Architektur
- **Verzicht:** RCW2 Web-UI, Phase 4 Features
- **Prozess:** Player + Roomcards-Dialog (Flet), kein Web-UI

---

### Szenario B: Full Release (5–6 Wochen intensiv, 2–3 Personen)

**Scope:** Phase 0-5 (komplette Roadmap)

- Zeit: 75 AT
- **Kritischer Pfad:** Phase 2 (Web-UI) — am längsten
- **Parallelsisierung:**
  - Person 1: Phase 0-1 (2–3 Wochen)
  - Person 1-2: Phase 2 (2–3 Wochen) — intensiv
  - Person 2-3: Phase 4 (2–3 Wochen, während Person 1 bei Phase 2 ist)
  - Person 3: Phase 3 + 5 (1–2 Wochen)

**Timeline:**
- Week 1–2: Phase 0 + Phase 1 parallel mit T16
- Week 3–4: Phase 2 (Web-UI) — bottleneck
- Week 5: Phase 3 (DIST2B) + Phase 4 parallel
- Week 6: Phase 5 (Polish)

---

## RISIKEN & MITIGATIONS

| Risiko | Wahrsch. | Impact | Mitigation |
|---|---|---|---|
| **Phase 2 (Web-UI) zu komplex** | Hoch | +50% Effort | Early Prototype (Week 2) |
| **Flet Video Fade nicht möglich** | Mittel | volume-controls Fallback | Early Test (Task 0-2) |
| **video_del Bundling kompliziert** | Mittel | Evtl. Skip Phase 4-2 | Early Integration (Week 3) |
| **RCW2 Breaking-Change bei Roomcards** | Niedrig | Architektur-Rework | RCW1 Designplan prüfen |
| **DIST2B Blockers** | Niedrig | +1 Woche | Pre-Test auf VM Week 4 |

---

## KONKRETE NEXT STEPS

### Sofort starten (Week 1):

1. **Phase 0 Task 0-1:** RCW3 Fehlerbehandlung
   - Modell: Sonnet
   - Effort: 4–6 AT
   - Start: Morgen

2. **Parallel: Phase 0 Task 0-2:** volume-controls
   - Modell: Sonnet (für Fade: evtl. Opus)
   - Effort: 8–14 AT
   - Besorgnis: Fade-Feasibility ASAP testen

3. **Parallel: Phase 1 Task 1-2:** test-suite Migration
   - Modell: Sonnet
   - Effort: 3–4 AT
   - Independent von Phase 0

### Week 2:

4. **Phase 1 Task 1-1:** RCW1 Designplan
   - Modell: Opus (Architecture)
   - Effort: 4–6 AT
   - Blockt Phase 2

### Week 3–4:

5. **Phase 2 Task 2-1:** RCW2 Web-UI
   - Modell: Opus (Full-Stack)
   - Effort: 20–28 AT
   - **Critical Path** — allokier 2 Personen

### Später:

- Phase 3: DIST2B (nach Phase 2)
- Phase 4: Opt-In Features (nach Phase 2, parallel)
- Phase 5: Polish (letzter)

---

## MODELL-EMPFEHLUNGEN (FINAL)

| Task | Haiku | Sonnet | Opus |
|---|---|---|---|
| RCW3 (Robustheit) | — | ✅ | — |
| volume-controls | — | ✅ | (Fade-Test) |
| RCW1 (Architektur) | — | — | ✅ |
| test-suite | ✅ | — | — |
| RCW2 Backend | — | ✅ | (Complex) |
| RCW2 Frontend | — | ✅ | — |
| DIST2B (Manual) | N/A | — | — |
| av-sync | — | ✅ | — |
| video_del | — | ✅ | — |
| Roomcards Perf | — | ✅ | — |
| UI-Polish | ✅ | — | — |

**Empfehlung:** Default Sonnet, Opus nur für Architektur-Tasks (RCW1, ggf. RCW2)

---

🔗 **Zurück zu:** [ROADMAP_INDEX.md](ROADMAP_INDEX.md)

