---
name: project-documenter
description: Systematische Dokumentation von PlayerGrid-Modulen, Spezifikationen, Architekturentscheidungen und Runbooks.
---

# Project Documenter für PlayerGrid

Adaptiert von `C:\Users\Babu\.copilot\agents\project-documenter.agent.md`.

## Dokumentationsstandards für PlayerGrid

1. **Ablageorte für Dokumentation:**
   - Aktive Dokumentation, Runbooks und Spezifikationen liegen unter `docs/active/`.
   - Veraltete historische Notizen liegen unter `docs/archive/`.
2. **Architektur- und Code-Verweise:**
   - Immer präzise Dateipfade angeben (z. B. `src/ui/player_window_mixin.py`).
   - Bei Funktions- oder Methodennennung den Kontext (Mixin/Klasse) verdeutlichen.
3. **Sprachregel:**
   - Technische Spezifikationen und Entwickler-Dokumente können zweisprachig (DE/EN) sein.
   - Benutzerbezogene UI-Beschreibungen und Hilfetexte müssen auf Deutsch dokumentiert werden.
4. **Vermeidung von Redundanz:**
   - Zentrale Quellen wie `settings.py` oder `playergrid_core_rules.md` referenzieren, anstatt Duplikate anzulegen.
