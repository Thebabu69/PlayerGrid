# `tests/ui/` — Tests für Benutzeroberfläche & Dialoge

Testsuite für UI-Komponenten, Flet-Dialoge und Render-Mixins in `src/ui/`.

## Testdateien

| Datei | Fokus |
| --- | --- |
| `test_pick_local_files.py` | Mehrfachauswahl lokaler Videodateien im Datei-Dialog (`PlayerDialogsMixin.pick_files`) |
| `test_ui_improvements.py` | Menü-Trennung (Datei vs. Aufnahmen), deutsche Beschriftungen, Responsive Layout |

## Ausführen

```powershell
.\.venv\Scripts\python.exe -m pytest tests\ui\
```
