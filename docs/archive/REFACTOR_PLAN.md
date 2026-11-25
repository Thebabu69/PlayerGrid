# Refactor Plan & Module Split Map

> **Status: abgeschlossen (2026-07), Dokument nur noch historisch.**
>
> Die hier geplante Aufteilung ist umgesetzt. Die Zielnamen unten entsprechen
> **nicht** den tatsächlichen Dateinamen — aus `player_cards.py`/`player_state.py`
> wurden Mixins (`player_state_mixin.py` usw.), aus dem geplanten
> `roomcards_bridge.py` wurde `ui/browser_render.py`. Ein paralleler Versuch mit
> den ursprünglich geplanten Namen wurde nie verdrahtet und liegt seit
> 2026-08-18 in `alt/unused_src_20260818/`.
>
> **Maßgeblich für den heutigen Zuschnitt ist `docs/reference/FILE_STRUCTURE.md`.**

## Ziele

- Kopplung in den Kernmodulen reduzieren.
- Verhalten stabil halten, während Verantwortlichkeiten aufgeteilt werden.
- Lesbarkeit, Testbarkeit und Raum für zukünftige UI-Änderungen verbessern.

---

## Praktische Regel

- Kurzfristig: Funktionen innerhalb der bestehenden Datei logisch gruppieren.
- Mittelfristig: zusammengehörige Gruppen in eigene Module auslagern.
- Langfristig: keine Monolith-Dateien für UI, State, Handoff und Download-Logik.

---

## Reihenfolge der Arbeiten

### 1. `app_runtime.py` stabilisieren

Als gemeinsame Utility-Schicht behalten, aber sicherstellen dass sie nur enthält:

- Pfad-Helfer
- Bundled-Tool-Suche
- Runtime-Logging
- Command-Building

Kein UI-Verhalten gehört hierher.

### 2. `player_grid.py` aufteilen

Auslagern in separate Module:

- `player_cards.py`
- `player_state.py`
- `player_sources.py`
- `player_actions.py`
- `player_roomcards_bridge.py`

### 3. `roomcards_ui.py` aufteilen

Auslagern in separate Module:

- `roomcards_state.py`
- `roomcards_fetch.py`
- `roomcards_render.py`
- `roomcards_bridge.py`

### 4. `download_settings.py` aufteilen

Trennung in:

- Settings laden/speichern
- Heartbeat lesen/schreiben
- Inbox-Dateien schreiben/lesen
- Pfad-/Datei-Helfer

### 5. `roomlist_client.py` (falls weiter wächst)

- `roomlist_url.py`
- `roomlist_filters.py`
- `roomlist_api.py`

---

## Ziel

**Separate Dateien pro Verantwortlichkeit.** Die Sortierung innerhalb einer Datei ist nur ein Zwischenschritt.
