# Roadmap Index — PlayerGrid Release Planning

**Zuletzt aktualisiert:** 2026-08-18 (Links auf die ins Archiv verschobenen Pläne korrigiert)  

> **Historischer Stand, nicht aktuell:** Die ACTIVE-/BACKLOG-Markierungen und Lane-Angaben
> unten beschreiben den damaligen Release-Plan. Aktuelle Aufgaben und Umsetzung stehen
> in [`../active/TODO.md`](../active/TODO.md) und
> [`../active/UMSETZUNGSPLAN.md`](../active/UMSETZUNGSPLAN.md). Der frühere
> `TODO_COPILOT_RUNBOOK.md` ist archiviert; diese Seite ist kein aktueller Arbeitsplan.

---

## Quick Navigation

| Status | Datei | Zweck | Link |
|--------|-------|-------|------|
| 🔵 **ARCHIV** | `TODO_COPILOT_RUNBOOK.md` | Früherer Lane-Arbeitsplan; nur als historischer Kontext | [Archivkopie](bugs_audit_20261008/TODO_COPILOT_RUNBOOK.md) |
| 🔵 **REFERENCE** | `plan_final.md` | Historischer Arbeitsplan (vor Runbook-Migration) | [Zu Datei](../archive/planning/plan_final.md) |
| 🔵 **REFERENCE** | `plan_refined_roadmap.md` | Detaillierte Analyse — Schätzungen und Bottlenecks | [Zu Datei](../archive/planning/plan_refined_roadmap.md) |
| ⚪ **ARCHIVE** | `plan_complete_roadmap.md` | Vollständige Vision — Alle 17 Tasks über 5 Phasen | [Zu Datei](../archive/plan_complete_roadmap.md) |
| 📋 **BACKLOG** | `plan_next_steps.md` | Post-Release Features — E/F/G-Serie, H1, I-Serie | [Zu Datei](../archive/plan_next_steps.md) |

---

## Welche Datei soll ich lesen?

### 🟢 Du willst arbeiten?
→ Aktuell: [`../active/TODO.md`](../active/TODO.md) für den Kurzstatus und
[`../active/UMSETZUNGSPLAN.md`](../active/UMSETZUNGSPLAN.md) für Umsetzung,
Nachweise und offene Abnahmen.

### 🔵 Du willst historischen Kontext verstehen?
→ **`plan_refined_roadmap.md`** — Deep Dive auf alte Planung  
- Warum ursprüngliche Schätzungen zu optimistisch waren
- Bottleneck-Analyse (z.B. Web-UI)
- Nützlich für Entscheidungen nach dem Release

### ⚪ Du fragst später „was kommt nach Release?"
→ **`plan_complete_roadmap.md`** — Langfrist-Vision  
- Alle Phasen 0–5
- Web-UI, av-sync, video_del, Polish
- Zu ambitioniert für jetzt, aber zeigt die Richtung

### 📋 Du suchst kleine Features/Bugfixes?
→ **`plan_next_steps.md`** — Backlog  
- E-Serie: Code-Qualität (return-entfernen, Duplikate, tkinter→Flet)
- F-Serie: UX-Features (Download-Ziel anzeigen, Trim-Export, Thumbnail-Vorschau)
- G-Serie: TODOs aus TODO.md (rcw3, volume, video_del, av-sync, roomcards-perf)
- H/I-Serie: Komfort (SQLite DB, Session-Restore, DVR-Clip, Favoriten)

---

## Status-Erklärung

- **🔵 ARCHIV:** `TODO_COPILOT_RUNBOOK.md` — früherer Lane-Arbeitsplan; aktueller Status steht in `docs/active/TODO.md` und `docs/active/UMSETZUNGSPLAN.md`.
- **🔵 REFERENCE:** Hintergrund-Informationen (plan_final.md, plan_refined_roadmap.md). Lies das wenn Fragen zur Schätzung oder Bottlenecks kommen.
- **⚪ ARCHIVE:** Die ursprüngliche, zu optimistische Planung. Für Historiker.
- **📋 BACKLOG:** Für später, nach DIST2 bestanden. Keine Priorität jetzt.

---

## Abhängigkeiten

```
plan_final.md
  ↓ basiert auf
plan_refined_roadmap.md
  ↓ erweitert
plan_complete_roadmap.md
  ↓ (später)
plan_next_steps.md
```

---

## Historische Schnellfragen (Stand des damaligen Release-Plans)

**„Welche Lane ist aktiv?"**  
volume-controls-verbessern (Rest: per-Player-Gain, Fade, Normalisierung). Siehe den Quick-Status der archivierten [`TODO_COPILOT_RUNBOOK.md`](bugs_audit_20261008/TODO_COPILOT_RUNBOOK.md).

**„Wie heißt die nächste Lane?"**  
roomcards-slow-refresh, danach test-suite-migration, video-del-quellen-integrieren, av-sync-implementieren. DIST2 (Release-Gate) kommt per Nutzer-Entscheidung immer zuletzt.

**„Was ist schon erledigt?"**  
RL1, RL3, RL4, RL5, UX1, UX2, PX1, PX2, PX3, DL2, DIST1, DIST2A, RCW1, RCW3, E3-Abschluss (tkinter→Flet), fix/download_target_validation, fix/legacy_player_imports. Siehe „Bereits erledigt & Ausgefuehrte Schritte“ in der archivierten [`TODO_COPILOT_RUNBOOK.md`](bugs_audit_20261008/TODO_COPILOT_RUNBOOK.md).

**„Wie viel Effort insgesamt?"**  
Feature-Lanes (volume-controls, roomcards-slow-refresh, test-suite-migration, video-del, av-sync) vor DIST2. RL2 bleibt deferred. Siehe die ausführliche Lane-Liste in der archivierten [`TODO_COPILOT_RUNBOOK.md`](bugs_audit_20261008/TODO_COPILOT_RUNBOOK.md).

---

## Historische nächste Schritte

1. Öffne die archivierte Arbeitsplan-Kopie [`bugs_audit_20261008/TODO_COPILOT_RUNBOOK.md`](bugs_audit_20261008/TODO_COPILOT_RUNBOOK.md), falls historischer Lane-Kontext benötigt wird.
2. Für heutige Arbeit nutze [`../active/TODO.md`](../active/TODO.md) und [`../active/UMSETZUNGSPLAN.md`](../active/UMSETZUNGSPLAN.md).
