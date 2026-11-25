# Implementierungsplan: Härtung & Bereinigung aller Test-Suiten

## Ziel & Problemstellung

Im Rahmen der Analyse des gesamten Testbestands (`tests/`) über alle 458 Pytest-Fälle sowie die UI- und Headless-Prüfroutinen wurden zwei kritische Probleme identifiziert:

1. **7 scheiternde Pytest-Fälle nach der Modularisierung und UI-Überarbeitung**:
   - `tests/test_source_quality.py`: Fehlende Standard-Docstrings in den neu modularisierten Klassen (`DownloadProcessLauncher.__init__`, `GrowingFileManager.__init__`, `HlsStreamResolver.__init__`, `StreamReconnectManager.__init__` sowie interne Hilfsfunktionen).
   - `tests/ui/test_ui_improvements.py` (4 Fehler): Mockt ein minimalistisches `SimpleNamespace` ohne `PlayerSourcesMixin._hls_resolver`-Eigenschaft und patcht das falsche Modul (`src.player.player_sources_mixin.urlopen` statt `src.player.hls_stream_resolver.psm.urlopen`).
   - `tests/ui/test_packet4_shortcuts_and_drag_drop.py`: Veralteter Assert auf Kategorie `"Hilfe & Schnellauswahl"` anstelle des aktuellen UI-Texts `"Hilfe & Support"`.
2. **Gefahr von „Schein-PASS“-Tests (False Positives)**:
   - Tests, die mit reinen Mocks oder `SimpleNamespace` arbeiten, prüfen oft nur, ob ein Rückgabewert nicht abstürzt, anstatt zu prüfen, ob die UI-Komponente tatsächlich ansprechbar ist und Invarianten einhält.
   - Es fehlt eine einheitliche Richtlinie zur Härtung von System- und UI-Tests durch **echte Flet-Objekte**, **Invarianten-Assertions** und **Reaktionsprüfungen**.

---

## User Review Required
>
> [!IMPORTANT]
>
> - Alle UI-Strings und Assertion-Texte bleiben wie gewohnt auf Deutsch (`Hilfe & Support`).
> - Tests werden nicht einfach „abgeschwächt“, sondern gezielt gehärtet: Sie prüfen den echten Vertrag zwischen Mixin und modularisiertem Subsystem.

---

## Proposed Changes

### 1. Qualitäts- & Docstring-Integrität (`tests/test_source_quality.py`)

Ergänzung der vorgeschriebenen Docstrings in den neuen Modulen:

- `src/downloader/download_process_launcher.py`: `__init__` Docstring.
- `src/player/growing_file_manager.py`: `__init__` Docstring.
- `src/player/hls_stream_resolver.py`: `__init__` Docstring.
- `src/player/stream_reconnect_manager.py`: `__init__` Docstring.
- `src/player/player_download_mixin.py`: `_watch_proc_exit` Docstring.
- `src/player/player_sources_mixin.py`: `_delayed_hide` Docstring.

### 2. UI-Shortcuts-Test Angleichung (`tests/ui/test_packet4_shortcuts_and_drag_drop.py`)

- Korrektur der Assertion von `"Hilfe & Schnellauswahl"` auf `"Hilfe & Support"`, passend zum aktuellen deutschen Hilfedialog in `src/ui/player_dialogs_mixin.py`.
- Ergänzung einer Prüfung auf die Kategorie `"Quellen & Dateien"`, damit alle 5 Dialogkategorien vollständig abgedeckt sind.

### 3. Entkoppelte HLS-Resolver-Tests (`tests/ui/test_ui_improvements.py`)

- Anpassung von `TestHlsResolutionFilter`:
  - Einbindung der `_hls_resolver`-Property auf dem Test-Mock oder direkte Instanziierung von `PlayerSourcesMixin` / `HlsStreamResolver`.
  - Patching von `src.player.hls_stream_resolver.psm.urlopen`, sodass die Tests den tatsächlichen Weg über das entkoppelte `HlsStreamResolver`-Modul durchlaufen und sicherstellen, dass `min_stream_height` strikt beachtet wird.

### 4. Härtung von Unit- & Integrations-Tests gegen Schein-PASS

- Erweiterung von `tests/unit/test_core.py`:
  - Sicherstellen, dass `test_spawn_supervised_process_handles_assign_failure` robust gegenüber mehrfachen Logging-Aufrufen bei Subprozess-Kaskaden bleibt (z. B. Assertion auf Event-Typ statt strengem `assert_called_once()`).
- Etablierung klarer Invarianten-Prüfungen in den UI- und Player-Tests:
  - Bei Aktionen wie Play/Pause prüfen, dass Event-Handler nicht `None` sind.
  - Bei Dialogaufrufen prüfen, dass Dialoge aktiv geöffnet und modale Zustände gesetzt werden.

---

## Verification Plan

### Automated Tests

1. **Test-Qualitätsprüfung**:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/test_source_quality.py
   ```

2. **UI-Paket- & Improvements-Tests**:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/ui/test_packet4_shortcuts_and_drag_drop.py tests/ui/test_ui_improvements.py
   ```

3. **Core- & Subprozess-Tests**:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/unit/test_core.py
   ```

4. **Gesamter Testlauf (Pytest)**:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/
   ```

5. **PlayerGrid Verifier**:

   ```powershell
   .\.venv\Scripts\python.exe tests/verify_player_grid.py
   ```

6. **UI-Vertragstest**:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/verify_ui_contracts.py
   ```
