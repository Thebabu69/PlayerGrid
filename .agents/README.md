# PlayerGrid — Agenten- & Skill-Ökosystem (`.agents/`)

Dieses Verzeichnis enthält die agentenübergreifenden Kernregeln und die
projektspezifischen Skills. Die maßgeblichen Kernregeln stehen in
[`rules/playergrid_core_rules.md`](rules/playergrid_core_rules.md); Skills
ergänzen sie für passende Aufgaben.

## Quellen und Zuständigkeiten

| Quelle | Zuständigkeit |
| :--- | :--- |
| [`../AGENTS.md`](../AGENTS.md) | Kurzer Einstieg und Wegweiser zu den maßgeblichen Regeln |
| [`rules/playergrid_core_rules.md`](rules/playergrid_core_rules.md) | Agentenübergreifende Kernregeln |
| [`../.github/copilot-instructions.md`](../.github/copilot-instructions.md) | Maßgebliche Copilot-Referenz für PlayerGrid-Architektur, Befehle und Konventionen |
| `CLAUDE.md`, `src/CLAUDE.md` | Repository- und Codebereichsregeln |
| [`../docs/active/`](../docs/active/) | Aktive Anforderungen, Status und Verifikationsworkflow |

Die meisten Skills liegen unter `skills/`. Copilot-spezifische Skills können
unter `.github/skills/` liegen; beide Orte sind nachfolgend aufgeführt.

---

## 1. Verbindliche Systemregeln

- **[`rules/playergrid_core_rules.md`](rules/playergrid_core_rules.md)**:  
  Verbindliche Kernregeln (Arbeitsbereich, Architektur, Tests, Dokumentation
  und proportionale Verifikation). Subagenten und Rollen-Workflows sind
  standardmäßig nicht erforderlich.

---

## 2. Projektspezifische Skills & Rollen (`skills/`)

Diese Skills werden hier gepflegt und bei passendem Bedarf geladen:

| Skill | Zweck | Zuständigkeit bei ausdrücklichem Einsatz |
| :--- | :--- | :--- |
| **[`code-developer`](skills/code-developer/SKILL.md)** | Produktionscode umsetzen | Ändert nur `src/`; Tests dürfen zur Verhaltensklärung gelesen werden. |
| **[`test-specialist`](skills/test-specialist/SKILL.md)** | Tests und Boundary-Coverage | Ändert nur `tests/`; sinnvolle Mocks an externen Grenzen sind erlaubt. |
| **[`implementation-planner`](skills/implementation-planner/SKILL.md)** | Komplexe Änderungen planen | Schreibt Planungsdokumente, keinen Produktivcode oder Tests. |
| **[`coordinator`](skills/coordinator/SKILL.md)** | Gewünschte Rollenkoordination | Optional; erzwingt keine Delegation oder Blind-Testing. |
| **[`controller`](skills/controller/SKILL.md)** | Aufwand und Prüfumfang begrenzen | Optionale Budgethilfe, keine Freigabeinstanz. |
| **[`code-review`](skills/code-review/SKILL.md)** | Lesender Architektur-/Diff-Review | Keine Codeänderungen. |
| **[`test-audit`](skills/test-audit/SKILL.md)** | Testqualität prüfen | Ergänzende lesende Prüfung. |
| **[`debug`](skills/debug/SKILL.md)** | Fehler systematisch untersuchen | Optionales Debugging-Verfahren. |
| **[`flet-api-check`](skills/flet-api-check/SKILL.md)** | Flet-API-Kompatibilität prüfen | Bei passenden Flet-Änderungen. |
| **[`run-headless-checks`](skills/run-headless-checks/SKILL.md)** | Verifikation auswählen | Gezielte Prüfung standardmäßig; Suite bei breitem Scope/Release/Wunsch. |
| **[`janitor`](skills/janitor/SKILL.md)** | Code-Hygiene | Beachtet die Archivierungsregel für funktionalen Code. |
| **[`project-documenter`](skills/project-documenter/SKILL.md)** | Dokumentation pflegen | Aktualisiert direkt betroffene aktive Dokumente. |
| **[`regression-investigator`](skills/regression-investigator/SKILL.md)** | Laufzeit-/UI-Regressionen untersuchen | Optional, besonders für Playwright-/Playback-Probleme. |
| **[`researcher`](skills/researcher/SKILL.md)** | APIs und vorhandene Muster recherchieren | Optionale externe/Repository-Recherche. |
| **[`lateral-thinker`](skills/lateral-thinker/SKILL.md)** | Alternative Lösungsansätze entwickeln | Optionale Ideenhilfe. |

### Copilot-spezifische Skills (`.github/skills/`)

| Skill | Zweck |
| :--- | :--- |
| **[`self-verify-code`](../.github/skills/self-verify-code/SKILL.md)** | Anforderungen in gezielte, nachvollziehbare Verifikation übersetzen. |

---

## 3. Externe Agenten-Registrierungen

Diese optionalen Rollen sind extern registriert und werden nur bei
ausdrücklicher Anforderung eingesetzt:
1. **`code_developer`**: Führt reine Code-Änderungen in `src/` aus.
2. **`test_specialist_agent`**: Führt unabhängige Testläufe in `tests/` aus.

---

## 4. Historische Teamwork-Artefakte (`teamwork/`)

Enthält historische Task-Splits und Briefings aus früheren Agent-Teams.
