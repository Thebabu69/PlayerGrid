# Implementierungsplan: UX-, Tastatur-, Reconnect- & Dialog-Optimierungen

Basierend auf den Screenshots (`Screenshot 2026-10-16 213528.png` bis `220123.png`), Logs (`dl_cb_20261016_214343.log`) und dem User-Feedback werden 7 gezielte Verbesserungen umgesetzt:

---

## 1. Tempo-Einstellung im Popup-Menü (`...`) & Kachel
- **Problem**: Bei Klick auf `+` / `-` im Popup-Menü `...` ändert sich der angezeigte Wert und die Geschwindigkeit nicht sofort live im geöffneten Menü, sondern erst nach dem Schließen (und dann nur um einen Schritt).
- **Ursache**: `ft.PopupMenuItem` friert den Inhalt des Menüs in Flet während der Anzeige ein; Klicks auf Kind-Buttons (`ft.IconButton`) in Menü-Items aktualisieren das geöffnete Overlay nicht dynamisch, sondern erst beim Neuzeichnen der Page nach Menü-Schluss.
- **Lösung**:
  - Im Menü `...` direkte Preset-Auswahl (z. B. Submenü oder klare Items `0.5x`, `1.0x (Normal)`, `1.25x`, `1.5x`, `2.0x`), die beim Klick sofort das Menü schließen, das Tempo setzen und den Status aktualisieren.
  - Zusätzlich: Die Tempo-Buttons `[-]` und `[+]` können auch mit Tasten `[` und `]` geregelt werden (bereits vorhanden) und das interaktive Kachel-Badge (`speed_badge`) reagiert sofort direkt per Klick (Cycle `1.0x -> 1.25x -> 1.5x -> 2.0x -> 0.5x`).
  - Für das Menü `...` wird ein kompakter Speed-Wähler mit Sofort-Effekt implementiert.

---

## 2. Vollbild-Button in der Steuerleiste
- **Problem**: Der Vollbild-Button hat die Beschriftung "Vollbild", was Platz wegnimmt.
- **Wunsch**: Keine Textbeschriftung, stattdessen ein größeres Symbol (Icon).
- **Lösung in `src/ui/player_card_builder.py`**:
  - `fullscreen_btn`: Text `"Vollbild"` entfernen.
  - Icon auf `ft.Icons.FULLSCREEN` bzw. `ft.Icons.FULLSCREEN_EXIT` mit `size=16` (statt 12) und `padding=ft.Padding.all(4)`.
  - Tooltip `"Vollbild umschalten (F11)"` bleibt erhalten.

---

## 3. "In neuem Player öffnen" -> Schwarzbild beheben
- **Problem**: Klick auf "In neuem Player öffnen" öffnet ein neues Fenster, aber das Bild bleibt schwarz.
- **Ursache**: In `open_source_in_separate_window(self, src: str)` wurde `src` an den Subprozess mit `--cols 1 --player-only --no-record <src>` übergeben.
  1. Wenn `src` eine Raum-URL (z. B. `https://chaturbate.com/lana_lee_/`) war und in `player_only`-Modus gestartet wurde, wurde die Quelle nicht voraufgelöst bzw. als rohe URL übergeben.
  2. Wenn `src` eine abgelaufene Edge-HLS URL war, schlug das Abspielen fehl.
  3. `PlayerGridFlet` im `--player-only`-Modus benötigt eine saubere Auflösung der Original-Quelle (`original_src`), falls vorhanden.
- **Lösung**:
  - In `_build_player_action_menu_items` wird für "In neuem Player öffnen" bevorzugt `original_src` (die Raum-URL oder der echte Dateipfad) übergeben.
  - In `open_source_in_separate_window` wird sichergestellt, dass die Quelle sicher an den CLI-Befehl übergeben wird.
  - Im neuen Fenster (`PlayerGridFlet`) wird im `player_only_mode` sichergestellt, dass Live-Streams aufgelöst und mit `autoplay=True` gestartet werden.

---

## 4. `Strg + 0` und Mausrad-Lautstärke
- **Problem**:
  1. `Strg + 0` funktioniert nicht.
  2. Lautstärke mit dem Mausrad funktioniert nicht.
- **Ursachen & Lösungen**:
  - **`Strg + 0`**: In `src/player/player_grid.py` (`_on_keyboard_event`) fehlt die Behandlung von `key == "0"` bei gedrücktem `ctrl`.
    - Funktion: `Strg + 0` setzt die Master-Lautstärke sowie die gehoverte Kachel auf 100% zurück und setzt die Spaltenansicht auf Standard (2 Spalten).
  - **Mausrad-Lautstärke**:
    - In `player_card_builder.py` liegt `hover_layer` (mit `on_scroll`) unter anderen Overlays, bzw. Flet leitet `on_scroll` nicht zuverlässig an das innere Container-Element weiter.
    - Lösung: `on_scroll` direkt auf der `card` und den Overlays registrieren, sodass jedes Scrollen über der Kachel die Lautstärke anpasst.

---

## 5. Medienart oben links in der Kachel
- **Wunsch**: Oben links auf der Kachel die Medienart anzeigen (z. B. `Stream` / `Aufnahme` / `Datei`).
- **Lösung in `player_card_builder.py`**:
  - Vor dem Titel-Label im `top_overlay` wird ein Badge/Chip eingefügt:
    - **Aufnahme**: Roter Dot + Text `"AUFNAHME"` (bei aktivem Download/Aufnahme).
    - **Stream**: Blauer Dot + Text `"STREAM"` (bei Online-Live-Stream).
    - **Datei / Lokal**: Grüner Dot + Text `"DATEI"` (für lokale Medien).

---

## 6. Reconnect nach Netzwerktrennung / Internet-Wiederherstellung
- **Problem**: Nach Netzwerktrennung und Reaktivierung des Internets bleibt der Stream pausiert / das Bild schwarz, selbst bei Klick auf "Neu verbinden".
- **Lösung**:
  - In `_async_reconnect_source_task` und `_sync_reconnect_player_source`:
    - Video-Zustand explizit zurücksetzen (`video.pause()`, neue Playlist zuweisen, `video.play()` explizit aufrufen).
    - Status sauber aktualisieren.

---

## 7. Bestätigungsabfrage beim Schließen einer Kachel oder des gesamten Players
- **Problem**: Beim Schließen einer Kachel mit laufender Aufnahme oder beim Schließen des Fensters erschien keine Abfrage ("Behalten oder Löschen").
- **Ursache**:
  - Wenn `output_file` während des Abbruchs noch als Part-Datei vorliegt (`.part1.mkv`), lieferte `_find_recording_files` teilweise keine finale Datei, wodurch `_prepare_keep_or_delete_prompt_data` `None` zurückgab und der Dialog übersprungen wurde.
- **Lösung**:
  - Auch unfertige Part-Dateien und Zielordner-Präfixe berücksichtigen, sodass der Dialog verlässlich angezeigt wird.
