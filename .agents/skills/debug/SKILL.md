---
name: debug
description: Systematisches 4-Phasen Debugging für PlayerGrid (Assessment, Reproduktion, Ursachenanalyse, zielgerichteter Fix & QA) unter Beachtung der Windows- und Flet-Laufzeit.
---

# Debug Specialist für PlayerGrid

Adaptiert von `C:\Users\Babu\.copilot\agents\debug.agent.md` speziell für das PlayerGrid Desktop-System.

## Phasenweiser Debug-Workflow

### Phase 1: Problem Assessment & Reproduktion
1. **Fehler-Kontext erfassen:**
   - Stacktrace, Konsolen-Output oder Test-Failure analysieren.
   - Relevante Logdateien (z. B. unter `tests/`) oder Prozess-Zustände prüfen.
2. **Reproduktionsbefehl festlegen:**
   - Reproduktion IMMER mit dem Projekt-Python ausführen:
     `.\.venv\Scripts\python.exe -m pytest <test_file> -k <test_name>`
     oder für Standalone: `.\.venv\Scripts\python.exe -m src.player --roomcards-only`
   - Vor jeglicher Code-Änderung sicherstellen, dass der Fehler nachvollziehbar auftritt.

### Phase 2: Root-Cause-Analyse (Ursachenforschung)
1. **PlayerGrid-spezifische Fehlerquellen prüfen:**
   - **Mixin-MRO:** Wird eine Methode in `PlayerGridFlet` durch die falsche MRO-Reihenfolge überschrieben oder an der falschen Stelle aufgerufen?
   - **Threading & Event-Loop:** Blockiert ein synchroner Aufruf (`time.sleep`, blockierendes I/O) den Flet UI-Thread?
   - **Settings-State:** Fehlt ein Key in `DEFAULT_APP_SETTINGS` oder `normalize_app_settings()`?
   - **Prozess-Lifecycle:** Hängen verwaiste Subprozesse (ffmpeg, VLC, yt-dlp)?

### Phase 3: Minimaler, zielgerichteter Fix
1. **Chirurgische Änderung:**
   - Nur das spezifische Problem beheben, keine unnötigen Refactorings oder Stil-Änderungen.
   - Änderungen ausschließlich in `src/` vornehmen (`alt/` ist schreibgeschützt).
   - Defensives Error-Handling und aussagekräftige Logs einbauen.

### Phase 4: Quality Assurance & Verifikation
1. **Gezielte Verifikation:**
   - Reproduktionstest erneut ausführen: `.\.venv\Scripts\python.exe -m pytest <test_file>`
   - Syntax- und Flet-Check: `.\.venv\Scripts\python.exe .\tests\check_flet_api.py`
2. **Keine Regressionen:**
   - Zugehörige Nachbarmodule und betroffene Mixin-Methoden gegenprüfen.
