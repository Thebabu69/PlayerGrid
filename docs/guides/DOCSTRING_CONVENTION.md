# Docstring-Konvention

**Prüfstatus (2026-11-06):** `tests/test_source_quality.py` findet mindestens einen Verstoß: `src/ui/player_render_mixin.py:2712`, innere Funktion `invoke_callback`. Der historische Zählstand vom 08.10.2026 ist kein aktueller Nachweis.

## Überblick

Diese Datei dokumentiert die Konvention für deutsche Docstrings und hilft Contributors
beim Schreiben neuer Docstrings. Ob der aktuelle Code die Konvention erfüllt, entscheidet
der Source-Quality-Test; die Konvention selbst ist kein Coverage-Nachweis.

## Automatisierte Konvention

Docstrings werden basierend auf Funktionsnamen-Präfixen generiert:

### Häufige Präfixe und ihre Vorlagen

| Präfix        | Vorlage                  | Beispiel                                          |
| ------------- | ------------------------ | ------------------------------------------------- |
| `on_`         | Event Handler für {name} | `on_click` → "Event Handler für click."           |
| `refresh_`    | Aktualisiert {name}      | `refresh_downloads` → "Aktualisiert downloads."   |
| `update_`     | Aktualisiert {name}      | `update_state` → "Aktualisiert state."            |
| `load_`       | Lädt {name}              | `load_settings` → "Lädt settings."                |
| `save_`       | Speichert {name}         | `save_config` → "Speichert config."               |
| `clear_`      | Leert {name}             | `clear_cache` → "Leert cache."                    |
| `build_`      | Erstellt {name}          | `build_ui` → "Erstellt ui."                       |
| `create_`     | Erzeugt {name}           | `create_job` → "Erzeugt job."                     |
| `open_`       | Öffnet {name}            | `open_dialog` → "Öffnet dialog."                  |
| `close_`      | Schließt {name}          | `close_window` → "Schließt window."               |
| `show_`       | Zeigt {name}             | `show_panel` → "Zeigt panel."                     |
| `hide_`       | Verbirgt {name}          | `hide_controls` → "Verbirgt controls."            |
| `toggle_`     | Schaltet {name} um       | `toggle_recording` → "Schaltet recording um."     |
| `start_`      | Startet {name}           | `start_download` → "Startet download."            |
| `stop_`       | Beendet {name}           | `stop_playback` → "Beendet playback."             |
| `play_`       | Spielt {name}            | `play_video` → "Spielt video."                    |
| `pause_`      | Pausiert {name}          | `pause_stream` → "Pausiert stream."               |
| `remove_`     | Entfernt {name}          | `remove_source` → "Entfernt source."              |
| `add_`        | Fügt {name} hinzu        | `add_player` → "Fügt player hinzu."               |
| `get_`        | Gibt {name} zurück       | `get_status` → "Gibt status zurück."              |
| `set_`        | Setzt {name}             | `set_volume` → "Setzt volume."                    |
| `check_`      | Prüft {name}             | `check_connection` → "Prüft connection."          |
| `validate_`   | Validiert {name}         | `validate_input` → "Validiert input."             |
| `format_`     | Formatiert {name}        | `format_duration` → "Formatiert duration."        |
| `parse_`      | Parst {name}             | `parse_url` → "Parst url."                        |
| `find_`       | Sucht {name}             | `find_entry` → "Sucht entry."                     |
| `filter_`     | Filtert {name}           | `filter_jobs` → "Filtert jobs."                   |
| `sort_`       | Sortiert {name}          | `sort_items` → "Sortiert items."                  |
| `count_`      | Zählt {name}             | `count_downloads` → "Zählt downloads."            |
| `register_`   | Registriert {name}       | `register_callback` → "Registriert callback."     |
| `unregister_` | Deregistriert {name}     | `unregister_listener` → "Deregistriert listener." |
| `handle_`     | Handhabt {name}          | `handle_error` → "Handhabt error."                |
| `consume_`    | Konsumiert {name}        | `consume_request` → "Konsumiert request."         |
| `dispatch_`   | Verteilt {name}          | `dispatch_event` → "Verteilt event."              |
| `apply_`      | Wendet {name} an         | `apply_filter` → "Wendet filter an."              |
| `execute_`    | Führt {name} aus         | `execute_command` → "Führt command aus."          |
| `trace_`      | Verfolgt {name}          | `trace_call` → "Verfolgt call."                   |
| `initialize_` | Initialisiert {name}     | `initialize_app` → "Initialisiert app."           |
| `reset_`      | Setzt {name} zurück      | `reset_state` → "Setzt state zurück."             |

### Fallback (kein Präfix gefunden)

Falls das Präfix nicht oben gelistet ist, wird eine allgemeine Vorlage verwendet:

```python
"Verwaltet oder verarbeitet {humanized_name}."
```

**Beispiel:** `my_custom_function` → "Verwaltet oder verarbeitet my custom function."

## Manuelle Docstrings

Bestehende manuelle Docstrings bleiben unverändert. Die automatisierte Generierung
wird nur für Funktionen ohne Docstring aktiv.

**Gutes Beispiel für einen manuellen Docstring:**

```python
def _consume_pending_roomcards_web_request(self):
    """Konsumiert eine Roomcards-Web-Anfrage aus einem eigenstaendigen
    Prozess (z.B. "In eigenem Fenster oeffnen" mit --roomcards-web), der
    keinen direkten In-Process-Callback zum Player hat."""
```

## Bei neuen Funktionen

1. **Automatische Generierung reicht aus:** Verwende das Präfix-System oben.

   ```python
   def refresh_my_panel(self):
       """Aktualisiert my panel."""  # Automatisch oder manuell eingeben
   ```

2. **Komplexere Logik benötigt mehr:** Schreibe einen aussagekräftigen manuellen Docstring.

   ```python
   def _build_download_rows(self, jobs: list[dict], tab_name: str) -> list[ft.Control]:
       """Erstellt Tabellen-Zeilen für Download-Jobs.

       Sortiert nach started_at (neueste zuerst). Header und Zeilen
       unterscheiden sich je nach tab_name (active/kept/deleted).
       """
   ```

## Implementierung

- **Tool:** libcst (AST-basiert, erhält Formatierung)
- **Sprache:** Deutsch (konsistent mit UI-Texten)
- **Coverage:** kein dauerhaft gepflegter Zählstand; maßgeblich ist der aktuelle Lauf von `tests/test_source_quality.py`
- **Zuletzt geprüft:** 2026-11-06

## Suchbarkeit

Mit vollständigen Docstrings können IDEs und Tools jetzt besser navigieren:

```bash
# Im Code (IDE/Editor)
- Hover über Funktionsnamen zeigt Docstring
- Autocomplete zeigt Beschreibung
- "Go to Definition" + Docstring als Zusammenfassung

# Via pydoc/pdoc3 (wenn konfiguriert)
- Automatische HTML-Dokumentation
- Python-REPL: help(function)
```

---

**Fragen?** Siehe auch:

- `src/CLAUDE.md` — Architekturregeln
- `docs/reference/FILE_STRUCTURE.md` — Modulübersicht
