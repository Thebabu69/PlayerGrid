---
name: code-review
description: Führt ein systematisches Code-Review von Änderungen und Modulen im PlayerGrid-Projekt anhand der Kernarchitektur, Mixin-MRO, Settings-Integrität, Non-blocking UI und deutscher UI-Texte durch.
---

# Code-Review Skill & Richtlinien für PlayerGrid

Dieser Skill steuert das systematische Code-Review von neuen Implementierungen, Refactorings und Moduländerungen in PlayerGrid (Windows-Desktop-App mit Python und Flet).

---

## 1. Kern-Prüfkatalog

Jeder zu prüfende Codeabschnitt wird gegen folgende Kernkriterien evaluiert:

### A. Architektur & Mixin MRO
- `PlayerGridFlet` ist modular aus Mixins zusammengesetzt. Jede Methode muss strikt in ihrer zuständigen Mixin-Datei liegen:
  - **Fenster-, Layout- & Grid-Methoden:** [`src/ui/player_window_mixin.py`](../../src/ui/player_window_mixin.py)
  - **UI-Rendering & Roomcards:** [`src/ui/player_render_mixin.py`](../../src/ui/player_render_mixin.py)
  - **Dialoge & Popups:** [`src/ui/player_dialogs_mixin.py`](../../src/ui/player_dialogs_mixin.py)
  - **State-, Slot- & Player-Verwaltung:** [`src/player/player_state_mixin.py`](../../src/player/player_state_mixin.py)
  - **Download- & Stream-Logik:** [`src/player/player_download_mixin.py`](../../src/player/player_download_mixin.py)
- Mixin-Abhängigkeiten müssen sauber typisiert sein (`if TYPE_CHECKING:`-Blöcke). Keine zirkulären Laufzeit-Imports.

### B. Settings-Integrität (Single State Store)
- [`src/runtime/settings.py`](../../src/runtime/settings.py) ist die **einzige Quelle** für persistente Konfiguration (`.app_settings.json`).
- **Pflichtprüfung:** Jeder neue oder geänderte Key **muss** an beiden Stellen gepflegt sein:
  1. `DEFAULT_APP_SETTINGS` (Standardwert)
  2. `normalize_app_settings()` (Typ- und Fallback-Validierung beim Laden)

### C. Non-blocking UI-Thread & Thread-Sicherheit
- Flet UI-Event-Handler dürfen **niemals blockieren**:
  - Kein `threading.Event.wait()` oder `time.sleep()` auf dem Main-Thread.
  - Keine synchronen Subprozesse (`subprocess.run` ohne Worker-Thread) oder blockierende Netzwerk-/I/O-Aufrufe.
- Hintergrund-Threads müssen als `daemon=True` gestartet werden und Ausnahmen intern loggen/fangen, um Silent Crashes zu verhindern.

### D. UI-Sprache & Barrierefreiheit
- Alle benutzerseitig sichtbaren Texte (Buttons, Labels, Tooltips, Fehlermeldungen, Dialog-Titel, Status-Texte) müssen **konsequent auf Deutsch** formuliert sein.

### E. Flet API & Robustheit
- Volle Kompatibilität mit der installierten Flet-Version (0.85/0.86).
- Keine veralteten oder unzulässigen Event-Handler-Signaturen (immer `e.control`, `e.data`, etc. defensiv behandeln).
- Absicherung gegen `None`-Werte bei Steuerelement-Zugriffen (z. B. nach Fenster-Schließen oder Re-Rendering).

### F. Dateikonventionen & Deprecations
- Produktiver Code liegt ausschließlich unter `src/`.
- Verwaiste Module dürfen nicht gelöscht werden, sondern werden per `git mv` nach `alt/unused_src_<YYYYMMDD>/` verschoben und in `README.md` dokumentiert.

---

## 2. Review-Workflow

1. **Umfang ermitteln:**
   - Geänderte Dateien via `git status` und `git diff --name-only` bzw. spezifische Modulpfade identifizieren.
2. **Statische Analyse & Musterprüfung:**
   - Abgleich des Diffs mit den oben definierten 6 Kriterien.
3. **Klassifizierung der Befunde:**
   - 🔴 **Kritisch:** UI-Deadlocks, blockierende Threads, Settings-Inkonsistenz, Regressionen, unvollständige Fehlerbehandlung.
   - 🟡 **Warnung / Architektur:** Falsches Mixin, fehlende Normalisierung, unvollständige Typisierung, suboptimale Ressourcenfreigabe.
   - 🟢 **Optimierung / Code-Qualität:** Lesbarkeit, redundante Helfer, fehlende deutsche Lokalisierung, Namenskonventionen.
4. **Berichterstellung:**
   - Präzise Angabe von Datei, Zeilennummer, Problemursache und konkretem Lösungsvorschlag.

---

## 3. Begleitende Verifikationsbefehle

| Prüfung | Befehl |
| :--- | :--- |
| **Gezielte Modultests** | `.\.venv\Scripts\python.exe -m pytest tests/<test_file>.py` |
| **Flet-API Check** | `.\.venv\Scripts\python.exe .\tests\check_flet_api.py` |
| **Unit Verifier** | `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py` |
