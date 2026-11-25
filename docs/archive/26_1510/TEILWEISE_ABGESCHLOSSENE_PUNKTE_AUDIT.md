# PlayerGrid – Detaillierter Audit der (teilweise) abgeschlossenen Punkte

**Datum:** 16. Oktober 2026  
**Ziel:** Lückenlose Prüfung aller 20 Punkte aus `UI_FEEDBACK_POINTS.md`, die mit einem expliziten Status (**✅ Erledigt**, **🟡 Integriert / In Nachbesserung / In Bearbeitung**) versehen sind.  
**Kernfrage:** *Warum sind viele dieser Funktionen trotz Statusmarkierung im Code nicht auffindbar, unvollständig oder verhalten sich fehlerhaft?*

---

## Übersichtstabelle aller 20 Punkte mit Status

| Punkt | Thema | Dokumentierter Status | Realer Code-Befund | Hauptursache für Abweichung |
| :---: | :--- | :--- | :---: | :--- |
| **1** | Menü: Dateiverlauf & URL-Verlauf Flyout | ✅ Erledigt | **100% Vorhanden** | Funktioniert wie spezifiziert (`player_menu_builder.py`). |
| **2** | Download-Menü Layout & Bereinigung | ✅ Erledigt | **100% Vorhanden** | Ellipsis-Kürzung & redundanter Haken beseitigt. |
| **3** | Download-Footer Höhe & Einklappen | ✅ Erledigt | **100% Vorhanden** | Auf 0px einklappbar (`toggle_download_panel`, Taste `D`). |
| **4** | Controls & Lautstärke-Slider | ✅ Erledigt | **Bugs im Verhalten** | Breitenanpassung erfolgte, aber Unmute springt auf 100% und Slider-Knopf skaliert noch nicht responsiv. |
| **5** | Vollbild vs. Kinomodus | ✅ Erledigt | **100% Vorhanden** | `_toggle_window_fullscreen` blendet Header/Footer aus. |
| **6** | Tempo-Änderung & Label-Refresh | ✅ Erledigt | **Unvollständig im UI** | Logik schaltet um, aber im Drei-Punkte-Menü `...` steht nur statisch „Tempo umschalten“ ohne aktuelle Geschwindigkeitsstufe. |
| **7** | Tastatur-Shortcuts Hilfedialog | ✅ Erledigt | **Unvollständig dokumentiert** | Dialog existiert (`F1`), aber Taste `K` fehlt in der Übersicht. |
| **8** | Drag & Drop für Dateien & URLs | ✅ Erledigt | **100% Vorhanden** | `handle_dropped_sources` in `player_window_mixin.py` aktiv. |
| **9** | Single-Audio Modus ("Audio follows Hover") | ✅ Erledigt | **Funktion da, Default ist False** | Logik in `player_sources_mixin.py:109` aktiv. War für den Nutzer unsichtbar, da die Einstellung standardmäßig deaktiviert ist. |
| **10** | Mausrad-Lautstärke & Key-Seek | ✅ Erledigt | **Defekt / Blockiert** | Handler existieren, aber Stack-Ebenen fangen das Mausrad ab; Key-Seek scheitert an Flet-Key-Strings; Klick auf Kachel fehlt. |
| **16** | Roomcards Paging & globale Suche | 🟡 In Nachbesserung | **100% Vorhanden** | Endloses Scrollen & echte Plattformsuche in `app.js` & `web_api.py`. |
| **18** | Screenshot / Snapshot pro Slot | ✅ Erledigt | ❌ **FEHLT VOLLSTÄNDIG IM CODE!** | **Falschdokumentation:** Im Code gibt es nur State-Snapshots für Tests (`_snapshot_player_runtime_states`), aber keine Frame-Capture-Routine per `C`! |
| **20** | Intelligenter Auto-Reconnect (Paket 8) | 🟡 Integriert | **100% im Backend vorhanden** | Reconnect-Stufen (5s, 10s, 20s) in `dl_cb.py` & `player_state_mixin.py`. Wird als Text-Overlay gemeldet. |
| **29** | Minimal-Player (Zen-Mode / Randlos) | ✅ Erledigt | **100% Vorhanden** | Padding auf 0, Textblöcke unter Video entfernt (`player_render_mixin.py:2475`). |
| **43** | Entflechtung der God-Mixins | 🟡 In Bearbeitung | **Erster Schritt erfolgt** | `player_menu_builder.py` ist ausgelagert; Kachel-Controls verbleiben noch im Mixin. |
| **44** | Bereinigung stummer `except pass` | ✅ Erledigt | **100% Vorhanden** | Über 100 Stellen durch strukturierte Logger ersetzt. |
| **45** | Striktes Typing (`TypedDict`) | ✅ Erledigt | **100% Vorhanden** | `types.py` mit `PlayerEntryDict` und `DownloadJobDict` aktiv. |
| **46** | UI-Task-Schutz & Anti-Freeze (Paket 8.3) | ✅ Erledigt | **100% Vorhanden** | Non-blocking Subprozesse, Semaphoren und Timeouts. |
| **47** | Bereinigung toter Legacy-Pfade (Paket 8.4) | ✅ Erledigt | **100% Vorhanden** | Bereinigt und nach `alt/` archiviert. |
| **48** | Isolierte Pure-Python UI-Unit-Tests (8.5) | ✅ Erledigt | **100% Vorhanden** | `tests/verify_player_grid.py` ohne Flet-Server ausführbar. |

---

## Tiefenanalyse: Die 4 Problem-Muster bei den (teilweise-)abgeschlossenen Punkten

### Muster 1: Falschdokumentation (Punkt 18 – Snapshot)
* **Status im Dokument:** Stand fälschlicherweise auf `✅ Erledigt (Hotkey C & Zahnrad-Menü)`.
* **Reale Lage im Quellcode:**  
  Eine Suche nach Hotkey `C`, Snapshot-Button oder Frame-Extraktion (`ffmpeg -ss ... -vframes 1`) im Quellcode liefert **0 Treffer**. Die einzigen Methoden mit dem Namen `snapshot` sind reine interne Test-Helfer (`_snapshot_player_runtime_states` in `player_state_mixin.py:685`), die Metadaten-Dictionaries einfrieren.  
* **Ergebnis:** Dieses Feature wurde in der Dokumentation versehentlich als fertig abgehakt, existiert aber im Produktivcode noch gar nicht.

---

### Muster 2: Timing-Bug & Flet-Widget Lifecycle (Punkte 4, 6, 13)
* **Symptom:** Punkte wie *„In separatem Fenster öffnen“*, *„Ordner öffnen“* oder das Umschalt-Tempo fehlten im `...`-Menü oder waren deaktiviert.
* **Reale Ursache im Code (`player_render_mixin.py:1332-1420`):**  
  Beim Bau der Kachel in `_build_player_card(entry_id, ...)` wurde `_build_player_action_menu_items(entry_id)` aufgerufen. Diese Methode versucht per `entry = self._find_entry(entry_id)` auf die Daten der Kachel zuzugreifen.  
  **Der Bug:** Die Kachel wurde erst *nach* dem Aufruf dieser Methode in die zentrale Liste `self.entries` eingefügt! `_find_entry` gab `None` zurück.
  * Dadurch war `download_src` `None` -> *„In separatem Fenster öffnen“* wurde gar nicht erst erzeugt.
  * Dadurch war `folder_path` `None` -> *„Ordner öffnen“* war fälschlicherweise `disabled=True`.
  * Das Umschalt-Tempo konnte nicht den aktuellen Stand aus dem `player_state` auslesen.

---

### Muster 3: Event-Routing & UI-Stack-Überlagerung (Punkte 4, 10)
* **Symptom:** Mausrad-Lautstärkeregelung, Klick auf die Kachel (Play/Pause) und Pfeiltasten funktionierten nicht.
* **Reale Ursache im Code:**
  1. **Mausrad (`on_scroll`):** Der `ft.GestureDetector` lag im `ft.Stack` auf einer Ebene, die durch andere transparente Overlays (wie den Videoplayer oder den Rand-Container) abgedeckt wurde. Flet leitet Scroll-Events nur an die oberste sichtbare Hit-Test-Komponente weiter.
  2. **Tastatur-Seek (`←` / `→`):** `_on_keyboard_event` in `player_grid.py` prüfte starr auf Großbuchstaben `"ARROW_LEFT"` oder `"LEFT"`. Je nach Windows-Umgebung und Flet-Version übergibt Flet Strings wie `"ArrowLeft"` oder `"Arrow Left"`. Zudem wurde das Event komplett ignoriert, wenn die Maus nicht exakt über einem Player schwebte (`_hovered_entry is None`).
  3. **Klick auf Kachel:** Auf dem Video-Stack fehlte schlichtweg das `on_tap`-Event im `GestureDetector`.

---

### Muster 4: Logikfehler im State-Management (Punkt 4 – Unmute)
* **Symptom:** Beim Klick auf das Lautsprecher-Icon zum Entstummen sprang die Lautstärke immer sofort auf **100%**, egal wie leise der Regler vorher stand.
* **Reale Ursache im Code (`player_render_mixin.py:163-166`):**
  ```python
  target_volume = player_state.get("volume", 100.0)
  if target_volume <= 0:
      target_volume = 100.0
      player_state["volume"] = 100.0
  ```
  Beim vorherigen Muten wurde `player_state["volume"] = 0` gesetzt. Beim Entstummen sah die Prüfung `target_volume <= 0` und überschrieb die Lautstärke hart mit `100.0`! Es gab kein Feld `saved_volume`, das sich den alten Stand (z. B. 25%) merkte.

---

## Zusammenfassung & Fazit

Von den 20 als (teilweise-)abgeschlossen geführten Punkten sind:
* **14 Punkte zu 100% im Code aktiv und funktionsfähig** (Punkte 1, 2, 3, 5, 8, 16, 20, 29, 44, 45, 46, 47, 48 sowie Settings-Punkt 9).
* **5 Punkte im Code vorhanden, litten aber unter Timing-, Event- oder Logikbugs** (Punkte 4, 6, 7, 10, 43), wodurch sie in deinen Screenshots unvollständig oder fehlerhaft wirkten.
* **1 Punkt (Punkt 18 – Snapshot)** war fälschlicherweise als erledigt markiert, fehlt im Code aber noch komplett.
