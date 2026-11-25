# Plan: Projektordner-Strukturierung & .md-Aufräumen

## Context

Das Projekt hat zwei "Schichten": die alten Root-Level-Dateien (player_grid.py, roomcards_ui.py usw.) und den aktiven `refactor/`-Ordner, der die eigentliche aktuelle Codebasis enthält. Im Laufe des Refactorings sind viele .md-Dateien doppelt entstanden (Root + refactor/docs/) oder veraltet. Ziel: klare Struktur, die dem aktuellen Stand entspricht.

---

## Befund: Welche .md-Dateien sind noch relevant?

### Behalten & aktiv nutzen
| Datei | Status |
|---|---|
| `CLAUDE.md` | Behalten — Claude-Projektinstruktionen |
| `TODO.md` | Behalten — aktiver Tracker mit offenen TODOs |
| `refactor/docs/REFACTOR_PLAN.md` | Behalten — kanonischer Refactor-Plan |
| `refactor/docs/ARCHITECTURE_DECISION_MATRIX.md` | Behalten — Architektur-Entscheidungen |
| `refactor/docs/MODULE_SPLIT_MAP.md` | Behalten — Modul-Aufteilung |
| `refactor/README.md` | Behalten — Einstiegspunkt für refactor/ |
| `refactor/player/README.md` | Behalten — Modul-Doku |
| `refactor/roomcards/README.md` | Behalten — Modul-Doku |
| `.github/copilot-instructions.md` | Behalten — Copilot-Config |

### Löschen / Archivieren (veraltet oder redundant)
| Datei | Grund |
|---|---|
| `REFACTOR_PLAN.md` (Root) | Stub-Datei, verweist nur auf refactor/docs/ |
| `ARCHITECTURE_DECISION_MATRIX.md` (Root) | Duplikat von refactor/docs/ |
| `MODULE_SPLIT_MAP.md` (Root) | Duplikat von refactor/docs/ |
| `AGENTS.md` | Inhalt prüfen — wahrscheinlich veraltet |
| `TODO_COPILOT_RUNBOOK.md` | Prüfen ob noch aktiv genutzt |
| `refactor/STATUS_QUO.md` | Veraltet — beschreibt einen alten Zwischenstand |
| `refactor/player_grid.py_catalog.md` | Katalog des alten Root-Files, nicht mehr nötig |
| `refactor/roomcards_ui.py_catalog.md` | Katalog des alten Root-Files, nicht mehr nötig |
| `refactor/player_migration_matrix.md` | Prüfen ob Migration abgeschlossen |
| `alt/TODO_PLAN.md`, `alt/TODO_EVALUATION.md` | In alt/ → Archiv, kein aktiver Bedarf |
| `docs/row1_hybrid_architecture.md` | Prüfen ob in refactor/docs/ übernommen |

---

## Empfohlene Ordnerstruktur

```
refactor/                    ← aktive Codebasis
  player/
  roomcards/
  roomlist/
  runtime/
  settings/
  docs/
    REFACTOR_PLAN.md
    ARCHITECTURE_DECISION_MATRIX.md
    MODULE_SPLIT_MAP.md
    README.md
  README.md

CLAUDE.md                    ← Claude-Instruktionen (Root)
TODO.md                      ← aktiver TODO-Tracker (Root)
requirements.txt
PlayerGrid.spec
.claudeignore / .gitignore

alt/                         ← Archiv (alte Root-Skripte, Evaluierungen)
  player_grid.py             ← alter Root-Code (nicht mehr aktiv)
  roomcards_ui.py
  ...

docs/                        ← optional: externe/ergänzende Doku
```

**Kernprinzip:** Root enthält nur noch Projekt-Config + CLAUDE.md + TODO.md. Alle aktiven Python-Module in `refactor/`. Alter Root-Code in `alt/` archivieren oder löschen wenn sicher nicht mehr gebraucht.

---

## Schritte zur Umsetzung

**Phase 1 — Sicher: .md-Duplikate aufräumen**
1. Root-Stub `REFACTOR_PLAN.md` löschen (verweist nur auf refactor/docs/)
2. Root-Duplikate `ARCHITECTURE_DECISION_MATRIX.md` und `MODULE_SPLIT_MAP.md` löschen
3. Veraltete `refactor/STATUS_QUO.md` löschen
4. Katalog-Dateien `refactor/*_catalog.md` löschen (beschreiben alten Root-Code)
5. `CLAUDE.md` mit Hinweis auf `refactor/` als aktive Codebasis aktualisieren

**Phase 2 — Nach Prüfung: Root-Python-Dateien**
- Erst klären welche Root-Py-Files (player_grid.py etc.) noch per Start-Skript aufgerufen werden
- Dann entscheiden: in `alt/` verschieben oder löschen
- Empfehlung: `git log` auf Root-Files schauen — wenn seit Wochen kein Commit mehr, wahrscheinlich obsolet

**Phase 3 — Optional: CLAUDE.md & TODO.md pflegen**
- `TODO.md` bereinigen: abgeschlossene TODOs archivieren
- `refactor/README.md` als Haupteinstiegspunkt ausbauen

---

## Verifikation

- `refactor/README.md` gibt klaren Überblick über aktive Module
- `CLAUDE.md` hat korrekten Hinweis auf Einstiegspunkte
- Keine Duplikat-.md-Dateien mehr zwischen Root und refactor/docs/
- `TODO.md` bleibt aktuell und enthält nur noch relevante offene Punkte
