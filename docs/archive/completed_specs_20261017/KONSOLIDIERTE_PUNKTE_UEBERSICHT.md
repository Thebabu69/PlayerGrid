# PlayerGrid – Konsolidierte Übersicht der (teilweise-)abgeschlossenen Punkte

**Datum:** 16. Oktober 2026  
**Status:** Konsolidiert, auditiert & bereinigt  
**Hinweis:** Punkt 18 (*Snapshot / Screenshot*) wurde gemäß Vorgabe ersatzlos gestrichen (wird nicht benötigt).

---

## 1. Statusübersicht aller relevanten Punkte

| Nr. | Thema | Bisheriger Doku-Status | Realer Code-Befund | Bewertung & nächste Schritte |
| :---: | :--- | :--- | :--- | :--- |
| **1** | Dateiverlauf & URL-Verlauf Flyout | ✅ Erledigt | **100% Vorhanden** | Kaskadierendes Menü mit „Verlauf leeren“ in `player_menu_builder.py` aktiv. |
| **2** | Download-Menü Layout & Haken | ✅ Erledigt | **100% Vorhanden** | Pfadkürzung via Ellipsis und redundante Checkmarks bereinigt. |
| **3** | Download-Footer Höhe & Einklappen | ✅ Erledigt | **100% Vorhanden** | Auf 0px einklappbar (`toggle_download_panel`, Shortcut `D`). |
| **4** | Controls & Lautstärke-Slider | ✅ Erledigt | **100% Erledigt** | Breitenanpassung (120px) aktiv; Unmute behält vorherigen Stand (`saved_volume`); proportionale Slider-Skalierung aktiv. |
| **5** | Vollbild vs. Kinomodus | ✅ Erledigt | **100% Vorhanden** | `_toggle_window_fullscreen` (`F11`) blendet Header/Footer aus, 100% Bildfläche. |
| **6** | Tempo-Änderung & Label-Refresh | ✅ Erledigt | **100% Erledigt** | Umschaltung und dynamische Anzeige `Tempo umschalten (1.25x)` vollständig in das Kontextmenü `...` verlagert. |
| **7** | Tastatur-Shortcuts Hilfedialog | ✅ Erledigt | **100% Erledigt** | Dialog existiert (`F1`); Taste `K` und Pfeiltasten normalisiert. |
| **8** | Drag & Drop für Dateien & URLs | ✅ Erledigt | **100% Vorhanden** | `handle_dropped_sources` in `player_window_mixin.py` verarbeitet Drops direkt. |
| **9** | Single-Audio Modus ("Audio follows Hover") | ✅ Erledigt | **100% Vorhanden** | Logik in `player_sources_mixin.py:109` aktiv. Funktioniert sofort nach Einschalten in den Audio-Settings. |
| **10** | Mausrad-Lautstärke & Key-Seek | ✅ Erledigt | **100% Erledigt** | `on_scroll` via `hover_layer` reaktiv; Klick auf Kachel für Play/Pause aktiv; Hover-Flackern behoben (Grace-Period). |
| **16** | Roomcards Paging & globale Suche | ✅ Erledigt | **100% Vorhanden** | Endloses Scrollen, Tag-Quickbar (kompakt) und alphabetische Dropdown-Sortierung aktiv. |
| **20** | Intelligenter Auto-Reconnect (Paket 8) | ✅ Erledigt | **100% Vorhanden** | Gestaffelte Reconnects (5s, 10s, 20s) und nahtlose Datei-Fortsetzung in `dl_cb.py` & `player_state_mixin.py`. |
| **29** | Minimal-Player (Zen-Mode / Randlos) | ✅ Erledigt | **100% Vorhanden** | Kachel-Padding 0, störende Text-Columns unter dem Video entfernt. |
| **38** | Explorer-Button für Downloads | ✅ Erledigt | **100% Erledigt** | Neuer Ordner-Button in den Tabellen „Behalten“ und „Historie“ öffnet Datei im Windows Explorer. |
| **43** | Entflechtung der God-Mixins | ✅ Erledigt | **100% Erledigt** | `player_menu_builder.py` und `player_card_builder.py` sind vollständig separiert; ~540 Zeilen Kachelbau aus `player_render_mixin.py` ausgelagert. |
| **44** | Bereinigung stummer `except pass` | ✅ Erledigt | **100% Vorhanden** | Über 100 Stellen durch strukturierte Logger ersetzt (Paket 8.5). |
| **45** | Striktes Typing (`TypedDict`) | ✅ Erledigt | **100% Vorhanden** | `types.py` mit `PlayerEntryDict` und `DownloadJobDict` aktiv (Paket 8.5). |
| **46** | UI-Task-Schutz & Anti-Freeze | ✅ Erledigt | **100% Vorhanden** | Asynchroner HLS-Download, Timeout-Schutz und Semaphoren (Paket 8.3). |
| **47** | Bereinigung toter Legacy-Pfade | ✅ Erledigt | **100% Vorhanden** | Veralteter Code nach `alt/` archiviert (Paket 8.4). |
| **48** | Isolierte UI-Unit-Tests | ✅ Erledigt | **100% Vorhanden** | Headless-Tests ohne Flet-Server ausführbar (Paket 8.5). |
| **Pull->Push** | Reaktiver Prozess-Watcher & Loop-Entlastung | ✅ Erledigt | **100% Erledigt** | `proc.wait()` Daemon-Thread für Downloads; Entlastung des 1-s-Loops von redundanten Platten-Scans. |

*(Punkt 18: Snapshot wurde gemäß Anweisung gestrichen.)*

---

## 2. Abgeschlossene Maßnahmen in dieser Session

1. **Kontextmenü `...` vollständig repariert & aufgeräumt:**
   - Parameter `src` und `original_src` werden direkt an `_build_player_action_menu_items` übergeben. „In separatem Fenster öffnen“ und „Ordner öffnen“ sind immer verlässlich vorhanden.
   - Tempo-Umschaltung samt dynamischer Anzeige und bidirektionaler Regelung (`+` / `–` in 0.25x Schritten) vollständig ins Menü integriert; zusätzlich Hotkeys `[` und `]`.
2. **Lautstärkeregelung & Unmute-Preserve:**
   - `saved_volume` in `player_state` integriert: Beim Entstummen springt die Lautstärke exakt auf den zuvor gewählten Wert zurück statt auf 100%.
3. **Kachel-Bedienung & Hover-Stabilität:**
   - Klick auf die Kachel schaltet Play/Pause um (`on_tap`). Behoben: Status-Overlay fing bei Pause Klicks ab; nun schaltet erneuter Klick zuverlässig wieder auf Play.
   - Hover-Flackern eliminiert: `bottom_overlay` erhielt einen eigenen `on_hover`-Handler und eine 350-ms-Entprellung (Grace-Period).
4. **Header-Menü komprimiert & `stop_all` repariert:**
   - Im Menü „Aktive Player“ wurde das redundante „Schließen: “ entfernt; schlankes Format mit `×` zum Schließen.
   - Schaltfläche „Alle Streams beenden“ (`stop_all`) sperrt die Menüs der App nicht mehr fälschlicherweise dauerhaft (kein Shutdown-Flag mehr).
5. **Explorer-Button (Punkt 38):**
   - 1-Klick-Button in den Tabellen „Behalten“ und „Historie“ öffnet die Zieldatei markiert im Windows Explorer (`explorer /select, <Pfad>`) inklusive Unterstützung relativer Pfade und segmentierter `.part`-Dateien.
6. **Web-UI Tag-Leiste & Autocomplete:**
   - Tag-Quickbar auf maximal 7 kompakte Top-Tags reduziert; `+ Mehr` entfernt.
   - Tag-Vorschläge im Dropdown werden strikt alphabetisch sortiert.
7. **Reaktive Push-Architektur (Phasen 3 & 4):**
   - Thread-basierter Prozess-Terminierungs-Watcher (`proc.wait()`), der Downloads sofort bei Prozessende abschließt.
   - `_download_refresh_loop` führt Plattenprüfungen nur noch bei aktiven Downloads/Puffern durch.
8. **Punkt 43 abgeschlossen (Kachelbau entflochten):**
   - Kachelbau und responsive Skalierung (~540 Zeilen) aus `player_render_mixin.py` in `src/ui/player_card_builder.py` ausgelagert.
   - Dedizierter Unit-Test `test_player_card_builder.py` (`3 passed`).
   - 100% API- und Testkompatibilität gewahrt.
9. **Core-Mixin-Modularisierung (Pakete A, B, C, D & E):**
   - **Paket A (`src/ui/download_panel_builder.py`):** Tabellen- und Zellen-UI aus `player_download_mixin.py` extrahiert (`5/5 passed`).
   - **Paket B (`src/player/growing_file_manager.py`):** Growing-File Prefetching, Handoff & Kachel-Refresh aus `player_sources_mixin.py` extrahiert (`5/5 passed`).
   - **Paket C (`src/player/hls_stream_resolver.py`):** Master-Playlist Parsing & 1080p-Variantenwahl aus `player_sources_mixin.py` extrahiert (`4/4 passed`).
   - **Paket D (`src/downloader/download_process_launcher.py`):** Fensterloser Prozess-Start (`dl_cb`, `hls_download`, `video_dl`) aus `player_download_mixin.py` extrahiert (`3/3 passed`).
   - **Paket E (`src/player/stream_reconnect_manager.py`):** Reconnect-Task Dispatching, Concurrency-Semaphor & Offline-Countdown aus `player_state_mixin.py` extrahiert (`3/3 passed`).
   - Alle Mixins delegieren abwärtskompatibel über Lazy-Properties; alle Verifizierer und Test-Suites laufen 100% fehlerfrei.


