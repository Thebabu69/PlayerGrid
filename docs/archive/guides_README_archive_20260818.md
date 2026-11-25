# docs/ — Index

Dieses Repo hat zwei Doku-Standorte mit unterschiedlichem Zweck:

- **`docs/` (hier):** Projektsteuerung — Priorität, Status, aktive Roadmap,
  PR-Pläne, Releases. Für "was ist als Nächstes dran".
- **`src/docs/`:** Architektur-Doku für die aktive Codebasis in
  `src/` — Modul-Aufteilung, Framework-Entscheidungen. Für "wie ist
  der Code aufgebaut".

## Struktur

Die `docs/`-Ordnerstruktur (siehe **[INDEX.md](../INDEX.md)**):

| Ordner | Inhalt | Zweck |
|--------|--------|-------|
| **active/** | TODO.md, ROADMAP_INDEX.md, RECENT_CHANGES.md, TODO_COPILOT_RUNBOOK.md | Täglich genutzte Arbeitsdateien |
| **guides/** | DEVELOPER.md (Start), DVR_HANDOFF.md, Release-Notes, Design-Doku | How-to & Referenzen |
| **reference/** | Architektur (RCW*.md), Diagramme, Agent-Configs | Technische Spezifikationen |
| **archive/** | Alte Pläne, PR-Specs, Prompts, Session-Snapshots | Referenzzwecke (aus Claude-Kontext ausgeschlossen) |

## Wichtigste aktive Dateien

| Datei | Zweck |
|---|---|
| `active/TODO_COPILOT_RUNBOOK.md` | **Autoritative Quelle:** Lanes, Priorität, Arbeitsregeln, Gates. |
| `active/TODO.md` | Kompakter Status-Snapshot (aktive Lane, nächste Punkte). |
| `active/RECENT_CHANGES.md` | Letzte Releases und Features. |
| `guides/DEVELOPER.md` | Einstieg für neue Entwickler/Agenten. |

## Wo finde ich...

- **Aktuelle Priorität?** → `active/TODO_COPILOT_RUNBOOK.md`, Abschnitt "Aktive Rest-Roadmap".
- **Was ist neu?** → `active/RECENT_CHANGES.md`.
- **Entwickler-Setup?** → `guides/DEVELOPER.md`.
- **Architektur-Entscheidungen?** → `reference/` oder `src/docs/ARCHITECTURE_DECISION_MATRIX.md`.
- **Modul-Zuständigkeit im Code?** → Root-`CLAUDE.md` oder `src/docs/`.
  (Framework/Architektur) bzw. `TODO_COPILOT_RUNBOOK.md` Abschnitt "Feste
  Produktentscheidungen" (Produkt-Scope).
- **Ist Task X schon erledigt?** → `TODO.md` "Zuletzt erledigt" oder
  `git log --oneline` / `archiv_tasks_done_20260710.md`.
