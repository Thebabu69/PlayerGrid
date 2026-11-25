# Tests und Verifikation

Die Tests prüfen unterschiedliche Grenzen. Ein grüner Unit-Test ersetzt keinen
Browser-, Prozess-, Persistenz- oder Desktop-Nachweis.

Die konkreten Regressionen und Abnahmekriterien für die Übernahme von
Verbesserungen aus `Gridplayer-main/` werden zentral im
[Referenzvergleich und Umsetzungsplan](../docs/active/PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md)
geführt.

## Einstieg

```powershell
# Kanonischer kompletter Headless-Lauf
powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1

# PlayerGrid/Flet-Logik und Zustandsketten
.\.venv\Scripts\python.exe .\tests\verify_player_grid.py

# Echte Roomcards-Web-UI im Chromium-Browser
.\.venv\Scripts\python.exe .\tests\verify_web_ui.py

# Pytest-Suite
.\.venv\Scripts\python.exe -m pytest tests\
```

## Testbereiche (analog zu `src/`)

| Ordner / Bereich | Inhalt & Fokus |
| --- | --- |
| `tests/player/` | Tests für Anwendungslogik, Mixins (`download`, `state`), Grid-Shift, Multi-Stream |
| `tests/roomcards/` | Tests für Chaturbate-API-Client, Handoff, Preview-Stream, Web-API & Web-Subprocess |
| `tests/runtime/` | Tests für Download-Worker (`dl_cb`), Fallbacks, Process-Tree-Termination, Trim, Konverter, Settings |
| `tests/ui/` | Tests für UI-Dialoge, File-Picker und Render-Logik |
| Root `tests/` (`test_*.py`) | Globale Meta-Tests (`test_source_quality.py`, `test_verification_trace.py`) |
| `verify_player_grid.py` | Flet-Zustand, Player-/Download-/Roomcards-Ketten |
| `verify_web_ui.py` | Echte Browseraktionen, DOM, Requests und sichtbare Zustände |
| `check_flet_api.py` | Installierte Flet-API gegen tatsächliche Nutzung |
| `run_headless_checks.ps1` | Isolierte 4-Phasen-Ausführung mit Checkpoint-Evidenz |
| `verification_trace.py` | Geordnete, maschinenlesbare Zwischenbeweise |

Die allgemeine Methodik steht in
[`..\docs\archive\REUSABLE_VERIFICATION_PLAYBOOK.md`](..\docs\archive\REUSABLE_VERIFICATION_PLAYBOOK.md).
PlayerGrid-spezifische Zuordnungen stehen in
[`..\docs\archive\VERIFICATION_MATRIX.md`](..\docs\archive\VERIFICATION_MATRIX.md).

Generierte Testverzeichnisse wie `.pytest_tmp/`, `.pytest_cache/` und
`last_headless_run.log` gehören nicht zum Quellcode.
