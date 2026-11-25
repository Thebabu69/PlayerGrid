# Architektur & System-Konzepte (`docs/architecture/`)

In diesem Verzeichnis liegen übergeordnete Architektur-Entwürfe, Migrationspläne und tiefgehende Systemkonzepte für PlayerGrid.

---

## Dokumente

| Datei | Thema & Kerninhalt |
| :--- | :--- |
| **[SRC_MODULARIZATION_PLAN.md](SRC_MODULARIZATION_PLAN.md)** | **Entwurf für weitere Modularisierung:** Vorschläge für verbleibende große Mixins. Vor Umsetzung gegen den aktuellen Modulbestand abgleichen; kein Umsetzungsnachweis. |
| **[REACTIVE_PUSH_MIGRATION_PLAN.md](REACTIVE_PUSH_MIGRATION_PLAN.md)** | **Älterer Architekturentwurf (nicht vollständig umgesetzt):** Der 5-s-IPC/UI-Refresh ist vom begrenzten Player-Runtime-Fallback getrennt. Prozessende und Growing-Segmente aktualisieren betroffene Einträge ereignisnah; Snapshot-/Statusprüfungen und gedrosselte Growing-Fallbacks bleiben bestehen. |

---

## Verwandte Architektur-Dokumente

* **Code-Verzeichnisstruktur & Mixin-MRO:** [`docs/reference/FILE_STRUCTURE.md`](../reference/FILE_STRUCTURE.md)
* **Architektur- und Datenflussdiagramme:** [`docs/reference/project_diagrams.svg`](../reference/project_diagrams.svg)
* **Code-nahe Architekturregeln:** [`src/CLAUDE.md`](../../src/CLAUDE.md)
* **Aktuelle Qualitäts- und Verifikationsregeln:** [`docs/active/RUNBOOK_REVIEW_AND_TESTING.md`](../active/RUNBOOK_REVIEW_AND_TESTING.md)
