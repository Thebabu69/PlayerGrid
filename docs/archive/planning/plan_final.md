# Final Roadmap: PlayerGrid Release (11–19 Tage)

NOTICE: The tasks marked as completed have been moved to the archive: docs/archiv_tasks_done_20260710.md. Completed items include: E1_download_refresh, E2_remove_find_entry_dup, E3_tkinter_to_flet (step 1), row3_preview_streamer, consolidate-video-dl, video-dl-g3, video-dl-g6.



**Status:** 🟢 ACTIVE — Working Plan  
**Gültig ab:** 2026-06-30  
**Siehe auch:** [ROADMAP_INDEX.md](ROADMAP_INDEX.md) für Übersicht aller Roadmaps

**Baseline:** 5 Tage bereits investiert (H1, G6, G1, Tests)  
**Ziel:** Produktionsreife .exe + robuste Features  
**Scope:** DIST2 Release, RCW3/volume komplett, Tests sauber, Performance gut  
**Nicht enthalten:** Web-UI, Remote-Zugriff, Master-Volume (optional)

---

## TL;DR — Zusammenfassung

**Dieser Plan:** 11–19 Tage bis `dist\PlayerGrid.exe` auf sauberer Windows-VM funktioniert.  
**Fokus:** DIST2 Release-Gate + RCW3 Robustheit + volume-controls + Test-Fixes.  
**Web-UI nicht enthalten** — Komplettierung später möglich (siehe `plan_refined_roadmap.md`).  
**Nächster Schritt:** Tag 1 mit RCW3 Robustheit starten (Task 0-1).

---

## Phase-Übersicht (Tage statt Wochen)

| Phase | Tasks | Tage | Ziel |
|---|---|---|---|
| **0** | RCW3 Robustheit | 2–3 | Fehlerbehandlung + Fallback |
| **0** | volume-controls | 2–4 | Fade + optional Master |
| **1** | test-suite Fix | 1–2 | <20 Failures |
| **1** | RCW1 Architektur | 1–2 | Design-Doc, später Web-ready |
| **3** | DIST2 Release | 2–4 | .exe auf sauberer VM funktioniert |
| **4** | Roomcards Performance | 1–2 | Tag-Clicks <500ms |
| **4** | av-sync + video_del | 1–2 | Optional finish |
| **5** | Polish + Docs | 1–2 | Final cleanup |
| **TOTAL** | | **11–19 Tage** | Release-Ready |

---

## Task-Details (Kurz & Prägnant)

### **Task 0-1: RCW3 Robustheit (2–3 Tage)**

**Was ist kaputt:**
- Silent-Fails wenn ffmpeg fehlt (zeigt einfach statisches Bild, keine Fehlermeldung)
- Keine Unterscheidung zwischen "Stream-URL ungültig" vs. "ffmpeg nicht da"
- Timeout-Handling fehlt

**Zu tun:**
1. `preview_stream.py`: Exception-Handling hardening (zeige Fehler statt silent)
2. Unterscheide Fehler-Typen: ffmpeg missing, URL invalid, timeout
3. Thread-Cleanup testen (keine orphan-Prozesse nach Dialog-Close)
4. Headless-Tests: 3+ Fehlerfall-Szenarien

**Gate:** RCW3 → Moved to docs/archiv_tasks_done_20260710.md (robust + error-Feedback)

---

### **Task 0-2: volume-controls Finishing (2–4 Tage)**

**Was ist da:**
- Per-Player Volume Slider (0–100) ✅
- on_change feuert zu oft (jeder Pixel)

**Was fehlt:**
- on_change → on_change_end Optimierung (0.5 Tag)
- Fade (smooth volume transition) — OPTIONAL, nur wenn Flet unterstützt (1–2 Tage)
- Master-Volume (globaler Regler) — OPTIONAL (2–3 Tage)
- Persistierung (1 Tag)

**Minimum (2 Tage):**
- on_change_end
- Persistierung
- Tests

**Full (4 Tage):**
- + Fade
- + Master-Volume
- + Settings Save/Load

**Entscheidung:** Minimum oder Full?

---

### **Task 1-1: test-suite Migration (1–2 Tage)**

**Status quo:** 64 Failures bleiben (API-Unterschiede, veraltete Mocks)

**Zu tun:**
1. Failures kategorisieren (Missing Methods vs. API-Renames vs. State-Access)
2. API-Renames fixen (`tag_checks` vs. `tag_chips`, etc.)
3. Mocks auf neue Code-Struktur anpassen
4. RCW3/volume Tests hinzufügen

**Gate:** <20 Failures (nur echte Feature-Gaps, keine API-Unterschiede)

---

### **Task 1-2: RCW1 Architektur-Designplan (1–2 Tage)**

**Deliverable:** `docs/plan_rcw1_hybrid_architecture.md`

**Zu dokumentieren:**
1. Start-Modelle: source vs. dist, CLI-Parameter
2. IPC-Schnittstellen: Live-Start, Download-Start, Heartbeat
3. Packaging: Tool-Bundling, Path-Auflösung
4. Fallbacks: Was wenn Browser fehlt, Port blockiert, etc.
5. Risiken: Race-Conditions, Callback-Typ-Sicherheit

**Gate:** Designplan bestätigt, keine offenen Fragen zur Architektur

---

### **Task 3-1: DIST2 Release-Gate (2–4 Tage) ⚠️ KRITISCH**

**Ziel:** Gepackte `dist\PlayerGrid.exe` funktioniert auf sauberer Windows-VM

**Zu tun:**
1. **Bundling fixen** (1 Tag)
   - `video_del` Modul: `--collect-all "video_del"` in spec
   - `dl_cb.py`: `--add-data "refactor/runtime/dl_cb.py;refactor/runtime"`
   - Logs-Directory: Fix zu `%APPDATA%\PlayerGrid\logs` statt exe-dir

2. **Tool-Discovery testen** (0.5 Tag)
   - `resolve_command("ffmpeg")` in packaged App funktioniert?
   - `resolve_command("yt-dlp")` funktioniert?
   - `resolve_command("video_del")` Fallback funktioniert?

3. **Clean-Windows Smoke-Test** (1–2 Tage, manuell)
   - VM ohne Python/Tools vorbereiten
   - Starte `dist\PlayerGrid.exe`
   - 6 Release-Blocking-Kriterien prüfen:
     1. ✅ App startet ohne Installation
     2. ✅ Roomcards öffnen
     3. ✅ Live-Stream abspielen
     4. ✅ Download-Dialog funktioniert
     5. ✅ Min. 1 Tool funktioniert (ffmpeg oder yt-dlp)
     6. ✅ Handoff funktioniert
   - Screenshots für jeden Punkt

4. **Minimal-Fixes falls Fail** (0.5–1 Tag, conditional)
   - Nur echte Blocker fixen
   - Lokal pre-testen
   - Rebuild & Re-Test

**Gate:** Alle 6 Kriterien ✅ Pass auf sauberer VM

---

### **Task 4-1: Roomcards Performance (1–2 Tage)**

**Problem:** Tag-Klicks reagieren nach Sekunden, Reset zeigt leere Ansicht

**Lösung (Rapid):**
1. Payload-Caching: `_cached_rooms` + TTL 30s (0.5 Tag)
2. Tag-Click Debounce: 300ms (0.5 Tag)
3. Parallel Image-Fetch statt sequenziell (0.5 Tag)

**Gate:** Tag-Click <500ms, Reset nicht-leer

---

### **Task 4-2: av-sync + video_del (1–2 Tage, OPTIONAL)**

**av-sync:**
- HLS: bereits 60% done (`aresample=async=1`)
- dl_cb: ergänze AV-Sync-Parameter (0.5 Tag)
- Test + Verify (0.5 Tag)

**video_del:**
- Verify `dl_video_dl.py` vollständig (0.5 Tag)
- Bundling-Test in DIST2 (bereits included)
- Fallback funktioniert (0.5 Tag)

**Gate:** Fallback-Reihenfolge korrekt (yt-dlp > video_del > ffmpeg)

---

### **Task 5-1: Polish + Docs (1–2 Tage)**

- Deutsche UI-Labels 100% konsistent
- Docs aktualisieren (CLAUDE.md, Runbook)
- Final regression-tests
- Cleanup

---

## Tages-Plan (11–19 Tage)

### **Week 1: Core Features (5–7 Tage)**

**Tag 1–2: RCW3 Robustheit**
- Exception-Handling hardening
- Error-Typen unterscheiden
- Tests: 3+ Fehlerfall-Szenarien
- Commit: "Hardening RCW3: robust error handling & fallback"

**Tag 2–3: volume-controls**
- Option A (2 Tage): on_change_end + Persistierung (minimum)
- Option B (4 Tage): + Fade + Master-Volume (full)
- Entscheidung: Was brauchst du?
- Commit: "Add volume: on_change_end, fade, master volume (optional)"

**Tag 3–4: test-suite Migration**
- Kategorisiere 64 Failures
- API-Renames fixen
- <20 Failures erreichen
- Commit: "Migrate test suite: fix API diffs, add RCW3/volume tests"

**Tag 4–5: RCW1 Designplan**
- Architektur-Doc schreiben
- CLI, IPC, Packaging, Fallbacks dokumentieren
- Commit: "Add RCW1 design: hybrid architecture specification"

### **Week 2: Release (4–7 Tage)**

**Tag 6–7: DIST2 Bundling**
- video_del, dl_cb.py, Logs-Directory fixen
- Tool-Discovery testen
- Rebuild .exe
- Commit: "Fix DIST2 bundling: video_del, dl_cb, logs path"

**Tag 7–9: DIST2 Smoke-Test**
- Clean-VM vorbereiten (manuell, ~1 Tag)
- 6 Kriterien testen (2–3 Tage)
- Screenshots sammeln
- Falls Fails: Minimal-Fixes (0.5–1 Tag)
- Commit: "DIST2B: Clean-Windows validation passed ✅"

**Tag 9–10: Roomcards Performance**
- Caching + Debounce + Parallel-Fetch implementieren
- Tests: Tag-Click <500ms
- Commit: "Optimize roomcards: caching, debounce, parallel fetch"

**Tag 10–11: Opt-In Features (av-sync, video_del)**
- av-sync: HLS verify + dl_cb ergänzen
- video_del: verify Fallback
- Tests
- Commit: "Finalize av-sync & video_del: complete feature chain"

**Tag 11–12: Polish + Release-Ready**
- Labels prüfen
- Docs aktualisieren
- Final regression-tests
- Commit: "Polish: German labels, docs, final regression tests"

---

## Effort-Summary (realistisch)

| Task | Tage | Aufwand |
|---|---|---|
| RCW3 | 2–3 | Straightforward |
| volume-controls | 2–4 | Minimum: 2, Full: 4 |
| test-suite | 1–2 | Mühsam aber klar |
| RCW1 | 1–2 | Documentation only |
| **DIST2** | **2–4** | **KRITISCH** |
| Roomcards Perf | 1–2 | Klar |
| av-sync/video_del | 1–2 | Optional |
| Polish | 1–2 | Finish |
| **TOTAL** | **11–19** | **2–3 Wochen** |

---

## Go/No-Go Checkpoints

**Ende Tag 5 (Week 1):**
- ✅ RCW3, volume-controls, tests, RCW1 fertig?
- ✅ Komplett klar für DIST2?
- Falls Nein: Was ist blocker? Umplan.

**Ende Tag 10 (Week 2 Mitte):**
- ✅ DIST2 bestanden (alle 6 Kriterien ✅)?
- ✅ Roomcards Performance OK?
- Falls Nein: Blocker beheben vor Release.

**Ende Tag 12 (Week 2 Ende):**
- ✅ Alle Tasks abgeschlossen?
- ✅ Release-Ready?

---

## Decisions Required

1. **volume-controls:** Minimum (2 Tage) oder Full (4 Tage)?
   - Minimum: on_change_end + Persist
   - Full: + Fade + Master-Volume
   - Empfehlung: Minimum für Release, Full später

2. **av-sync + video_del:** Required oder Optional?
   - Required: Teil der Release (mit Tests)
   - Optional: Nice-to-have, kann verzögert werden
   - Empfehlung: Optional (0.5–1 Tag sparen)

3. **DIST2 Timeline:** Wann testen auf sauberer VM?
   - Week 2 Tag 7–9 (Vorschlag) oder später?
   - Braucht: Zugang zu sauberer Windows-VM

---

## Start Procedure

```powershell
# Phase 0 starten
.\run_roadmap.ps1 -Phase 0

# Oder einzeln
.\run_roadmap.ps1 -Task 0-1   # RCW3
.\run_roadmap.ps1 -Task 0-2   # volume-controls
```

Modell: **Sonnet (default)**

---

## Result: Release-Ready PlayerGrid

**Nach 11–19 Tagen:**

✅ `dist\PlayerGrid.exe` funktioniert auf sauberer Windows-VM (DIST2 bestanden)  
✅ RCW3 Preview-Streaming robust (Error-Feedback, Fallback)  
✅ volume-controls vollständig (on_change_end, optional Fade/Master)  
✅ Tests sauber (<20 Failures)  
✅ Roomcards Performance gut (Tag-Clicks <500ms)  
✅ Architektur dokumentiert (für zukünftige Web-UI, falls nötig)  
✅ Code Polish + German Labels  

**Nicht enthalten:** Web-UI (später wenn nötig)

---

🔗 **Zurück zu:** [ROADMAP_INDEX.md](ROADMAP_INDEX.md)

