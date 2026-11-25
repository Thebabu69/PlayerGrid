> **ARCHIVIERT 2026-07-11:** Bezieht sich auf `run_roadmap.ps1`, das nach
> `docs/archive/run_roadmap_archive_20260711.ps1` verschoben wurde (veraltet,
> widerspricht dem aktuellen Runbook-Stand). Aktuelle Quelle für Prioritaet
> und Task-Status: `docs/TODO_COPILOT_RUNBOOK.md` und `docs/TODO.md`.

# Usage: Vollständige Roadmap ausführen

## Quick Start

```powershell
# Phase 0 starten (RCW3 + volume-controls finalisieren)
.\run_roadmap.ps1 -Phase 0

# Oder einzeln:
.\run_roadmap.ps1 -Task 0-1   # RCW3 Finalisierung
.\run_roadmap.ps1 -Task 0-2   # volume-controls Finalisierung
```

---

## Roadmap-Struktur

| Phase | Tasks | Effort | Status | Modell |
|---|---|---|---|---|
| **0** | RCW3, volume-controls | 5–7 AT | → Starten | Sonnet |
| **1** | RCW1 Plan, test-suite | 6–9 AT | → Nach Phase 0 | **Opus** (RCW1) |
| **2** | RCW2 Web-UI, RCW3-Integration | 10–15 AT | → Nach Phase 1 | Opus/Sonnet |
| **3** | DIST2B (Manual), DIST2C | 3–6 AT | → Nach Phase 2 | Manual |
| **4** | av-sync, video_del, roomcards-refresh | 10–14 AT | → Nach Phase 3 (parallel) | Opus/Sonnet |
| **5** | Regression-Tests, UI-Polish | 3–5 AT | → Nach Phase 4 | Sonnet/Haiku |

---

## Befehle

### Phase-Modus (alle Tasks einer Phase)
```powershell
.\run_roadmap.ps1 -Phase 0   # Starte Phase 0 (beide Tasks)
.\run_roadmap.ps1 -Phase 1   # Starte Phase 1 (RCW1 + test-suite)
.\run_roadmap.ps1 -Phase 2   # Starte Phase 2 (RCW2 + Integration)
.\run_roadmap.ps1 -Phase 4   # Starte Phase 4 (3 parallele Tasks, sequenziell hier)
```

### Task-Modus (einzelner Task)
```powershell
.\run_roadmap.ps1 -Task 0-1   # RCW3 Finalisierung
.\run_roadmap.ps1 -Task 1-1   # RCW1 Designplan (→ Output: docs/plan_rcw1_*.md)
.\run_roadmap.ps1 -Task 2-1   # RCW2 Web-UI
.\run_roadmap.ps1 -Task 4-1   # av-sync
```

### Alle Tasks sequenziell
```powershell
.\run_roadmap.ps1 -Task all   # Startet Phase 0 → 5 (Phase 3 skipped, manual)
```

---

## Modell-Empfehlungen

### Haiku (low-effort)
- UI-Polish, Label-Updates, Layout-Tweaks
- Schnelle Fixes, Boilerplate

### Sonnet (medium-effort)
- Meisten Tasks: RCW3, volume-controls, test-suite, RCW2, video_del, roomcards-refresh
- Gutes Preis/Leistungs-Verhältnis

### Opus (high-effort)
- **RCW1 Designplan:** Architektur-Entscheidungen (Start-Modelle, IPC, Risks)
- **RCW2 Web-UI:** Full-Stack (Backend-API, Frontend, Handoff)
- **av-sync:** Timing-Analyse + ffmpeg-Tuning (komplex)

---

## Workflow

### Typischer Tag-Ablauf

1. **Morning:** Phase starten
   ```powershell
   .\run_roadmap.ps1 -Phase X
   ```

2. **Claude bricht ab?** → einzelnen Task starten
   ```powershell
   .\run_roadmap.ps1 -Task X-Y
   ```

3. **Nach Task:** Status prüfen
   ```powershell
   git log --oneline -5
   git status
   ```

4. **Nächste Task:** Direkt starten oder pausieren
   ```powershell
   .\run_roadmap.ps1 -Task next-task
   ```

### Gate-Punkte (Bestätigung erforderlich)

**Phase 1 Gate:** RCW1 Designplan
- Output: `docs/plan_rcw1_hybrid_architecture.md`
- Bestätigung vor RCW2-Start erforderlich

**Phase 3 Gate:** DIST2B (Clean-Windows)
- Manual Testing auf VM
- Alle 6 Kriterien müssen ✅ Pass sein
- Sonst: DIST2C Fixes durchführen

---

## Troubleshooting

### Claude Sonnet zu schwach?
Wechsel zu Opus für high-effort Tasks:
```powershell
# Vor Task-Start: Modell umschalten
/model
# → Opus 4.8 wählen
.\run_roadmap.ps1 -Task 1-1   # RCW1 mit Opus
```

### Task verursacht Fehler?
```powershell
# Fehler lesen, fixen lokal
# Dann Task nochmals starten
.\run_roadmap.ps1 -Task X-Y   # Wiederhole Task
```

### Commit-Fehler (Pre-Hook)?
```powershell
# Hook-Fehler ist OK — Claude versucht auto-fix
# Oder: Hook-Fehler? → `/update-config` zum Allowlist anpassen
```

---

## Zeitleiste

| Phase | AT | Kalender-Tage | Gate |
|---|---|---|---|
| Phase 0 | 5–7 | 2–3 | Headless grün |
| Phase 1 | 6–9 | 3–4 | RCW1-Designplan |
| Phase 2 | 10–15 | 5–7 | Web-UI startet |
| Phase 3 | 3–6 | 3–5 (extern) | DIST2B ✅ |
| Phase 4 | 10–14 | 4–6 (parallel) | Tests grün |
| Phase 5 | 3–5 | 2–3 | UI polish |
| **Total** | **37–56** | **~25 Tage** | Release |

(AT = Arbeitstage à ~4–5h aktive Coding)

---

## Checkliste für Start

- [ ] `docs/plan_complete_roadmap.md` gelesen
- [ ] `run_roadmap.ps1` getestet (Syntax OK: `powershell -NoProfile -ExecutionPolicy Bypass -File .\run_roadmap.ps1 -Task 0-1 -WhatIf`)
- [ ] Modell-Einstellung korrekt (`/model` → Sonnet default)
- [ ] Git branch OK: `git status` → Branch ist `claude/sleepy-bohr-ezzx75`
- [ ] Bereit zu starten: Phase 0 oder einzelne Task?

---

## Support

Fragen während Ausführung?
- Task unklar? → Lies Prompt in `run_roadmap.ps1` oder `docs/plan_complete_roadmap.md`
- Claude steckt fest? → Stop Task, Claude wechseln zu Opus, nochmal versuchen
- Modell-Frage? → `/model` zum Wechseln
- Hook-Fehler? → `/update-config` zum Allowlist-Update
