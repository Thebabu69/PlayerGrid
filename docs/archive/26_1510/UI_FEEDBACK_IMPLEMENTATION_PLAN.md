# PlayerGrid UI Feedback & Architektur — Optimierter Implementierungsplan

Basierend auf [`UI_FEEDBACK_POINTS.md`](UI_FEEDBACK_POINTS.md) und der Analyse von **Code-Lokalität, Synergien und maximalem Ertrag bei minimalem Aufwand (High-ROI / Quick Wins)** definiert dieser Plan eine optimierte Reihenfolge und Zusammenlegung der Arbeitspakete.

---

## 🎯 Strategische Entscheidungen & Begründungen (ROI & Synergien)

### 1. Warum Paket 1 (Player-Karten-Ergonomie) an erster Stelle steht

* **Gemeinsame Code-Lokalität in `_build_player_card()`:**  
  Die Verbreiterung des Lautstärkereglers (Punkt 4), das Bündeln der Buttons in ein Zahnrad-Menü (Punkt 4) und die dynamische Label-Aktualisierung bei Tempo-Änderungen (Punkt 6) betreffen exakt dieselbe Zeile bzw. dasselbe Steuerelement-Overlay in `src/ui/player_render_mixin.py`.
* **Zwei vorgezogene Quick Wins (P10 & P18):**
  * **P10 (Mausrad-Lautstärkeregelung bei Hover):** Benötigt nur minimalen Event-Handler-Code im Hover-Overlay der Karte, liefert aber im Multi-Stream-Betrieb sofortigen enormen Komfort.
  * **P18 (1-Klick Snapshot / Hotkey `C`):** Lässt sich direkt als Button im neuen Zahnrad-Menü und Top-Overlay verankern, ohne dass später ein zweites Mal am Overlay gearbeitet werden muss.
* **Ergebnis:** Die Player-Karte wird **nur ein einziges Mal** angefasst und ist sofort perfekt aufgeräumt, responsiv und feature-komplett.

### 2. Warum Paket 2 (Menüleiste) isoliert als Block abgearbeitet wird

* Die kaskadierenden Verlaufs-Submenüs (Punkt 1) und die Bereinigung des Download-Menüs (Pfad-Kürzung + doppelter Haken, Punkt 2) befinden sich in `_refresh_file_menu()`, `_refresh_recordings_menu()` und `_refresh_downloads_menu()`. Durch die gemeinsame Umsetzung werden alle drei Hauptmenüs in einem Durchgang vereinheitlicht.

### 3. Warum Paket 3 (Vollbild & Footer) zusammengelegt wurden

* Das Vollbild-Problem (vertikaler Scrollbalken und verdeckte Steuerelemente, Punkt 5) wird direkt an der Wurzel behoben, indem Header und Download-Footer im Kinomodus ausgeblendet werden und der Download-Footer im Normalbetrieb dynamisch auf 32px schrumpft (Punkt 3). Beide Anpassungen greifen in `player_window_mixin.py` und `player_render_mixin.py` ineinander.

### 4. Warum Entflechtung & Modul-Auslagerung (Paket 5) nachgelagert sind

* Es ist wesentlich effizienter, Menüs und Overlays zuerst funktional und visuell fertigzustellen und sie *danach* in separate Dateien (`player_menu_builder.py`, `player_card_controls.py`) auszulagern, als unfertige Baustellen doppelt refactorieren zu müssen.

---

## 🚀 Phasenübersicht & Ablaufdiagramm

```mermaid
flowchart TD
    subgraph Block1["Paket 1: Player-Karten-Ergonomie & Quick Wins (High ROI)"]
        B1["AP-1.1: Lautstärke-Slider (110px)"]
        B2["AP-1.2: Tempo-Label Sync (direkte Aktualisierung)"]
        B3["P10 (Vorgezogen): Mausrad-Lautstärkeregelung (Hover)"]
        B4["P18 (Vorgezogen): 1-Klick Snapshot-Button / Hotkey 'C'"]
        B5["Karten-Zahnrad-Menü (Speed, Zu Live, Snapshot)"]
    end

    subgraph Block2["Paket 2: Menüleiste & Dropdown-Bereinigung"]
        C1["AP-2.1: Kaskadierende Flyouts (Dateiverlauf & URL-Verlauf)"]
        C2["AP-2.2: Download-Menü Fixes (Pfad-Ellipsis & Checkbox-Haken)"]
        C3["1-Klick 'Verlauf leeren' am Listenende"]
    end

    subgraph Block3["Paket 3: Kinomodus, Echtes Vollbild & Dynamischer Footer"]
        D1["AP-3.1: Download-Footer Höhenanpassung (32px im Leerzustand)"]
        D2["AP-3.2: Echtes Vollbild (Header/Footer ausblenden, 100% Viewport)"]
        D3["Beseitigung vertikaler Scrollbalken im Kinomodus"]
    end

    subgraph Block4["Paket 4: Shortcuts-Hilfe & Drag & Drop Ingestion"]
        E1["AP-4.1: Shortcut-Hilfedialog (Taste F1 / ? & Menü)"]
        E2["AP-4.2: Window Drag & Drop (Dateien & URLs ins Grid ziehen)"]
    end

    subgraph Block5["Paket 5: Entflechtung & Architektur-Härtung (Phase 2)"]
        F1["AP-5.1: Auslagerung player_menu_builder.py"]
        F2["AP-5.2: Auslagerung player_card_controls.py"]
        F3["AP-5.3: Typisierung (TypedDict / dataclass in types.py)"]
        F4["AP-5.4: Logging & Error-Handling + Unit-Tests"]
    end

    Block1 --> Block2 --> Block3 --> Block4 --> Block5
```

---

## 🏗️ 1. Architektur- & Mixin-MRO Matrix

| Paket / Fokus | Betroffene Dateien | Settings-Schlüssel (`settings.py`) | Synergie / Nutzen |
| :--- | :--- | :--- | :--- |
| **Paket 1: Player Card Controls** | `src/ui/player_render_mixin.py` | `wheel_volume_step: 5.0`<br>`default_player_volume: 100.0` | **Einmaliger Eingriff** in `_build_player_card()`: Slider, Zahnrad, Tempo-Sync, Snapshot & Mausrad in einem Schritt. |
| **Paket 2: Menüleiste & Flyouts** | `src/ui/player_render_mixin.py`<br>`src/ui/player_dialogs_mixin.py` | *(Keine neuen Keys)* | Bereinigung aller drei Hauptmenüs (`File`, `Recordings`, `Downloads`) in einem Durchgang. |
| **Paket 3: Vollbild & Footer** | `src/ui/player_render_mixin.py`<br>`src/ui/player_window_mixin.py`<br>`src/runtime/settings.py` | `download_history_session_only: bool`<br>`download_footer_compact: bool` | Löst das Scrollbar-Problem im Vollbild durch dynamischen Footer und Auto-Hide von Leisten. |
| **Paket 4: Shortcuts & Drag & Drop** | `src/player/player_grid.py`<br>`src/ui/player_dialogs_mixin.py`<br>`src/ui/player_window_mixin.py` | *(Keine neuen Keys)* | Globale Fenster-Interaktion und Tastatursteuerung. |
| **Paket 7: Web-UI Gesamtreform** | `src/roomcards/web/static/app.js`<br>`src/roomcards/web/index.html`<br>`src/roomcards/roomlist_client.py`<br>`src/roomcards/web_api.py` | *(Keine neuen Keys)* | Paging > 90 Rooms, globale Plattform-Suche, Korrektur Zuschauer-Badge, 1080p+/Ethnie-Filter. |
| **Paket 8: GUI-Freezeschutz & Janitor** | `src/ui/player_window_mixin.py`<br>`src/player/player_sources_mixin.py`<br>`src/player/room_playback.py`<br>`src/runtime/sources.py`<br>`src/runtime/video_converter.py` | `min_stream_height: 1080` | Beseitigung ALLER GUI-Freezes (Stop-Downloads, Ingestion, Reconnect), Bugfixes & Janitor-Bereinigung. |

---

## ⚙️ 2. Settings-Integritätsprüfung (`src/runtime/settings.py`)

Für neue Einstellungen werden `DEFAULT_APP_SETTINGS` und `normalize_app_settings()` synchron erweitert:

```python
# DEFAULT_APP_SETTINGS Ergänzungen:
"download_history_session_only": False,
"download_footer_compact": True,
"wheel_volume_step": 5.0,
"single_audio_mode": False,
```

---

## 📦 3. Optimierte Aufgabenliste (Zusammengelegt nach ROI & Lokalität)

### 🔹 Paket 1: Player-Karten-Ergonomie & Quick Wins (High ROI)
>
> **Fokus:** Direkte Haptik und maximale Platzausnutzung in der Player-Karte (`_build_player_card`).

* [x] **AP-1.1: Lautstärke-Slider Verbreiterung & Mausrad-Lautstärke**
  * [x] Slider-Breite in `_build_player_card()` von 70px auf 110px vergrößern.
  * [x] Mausrad-Lautstärkeregelung bei Hover über die Player-Karte (±5% Schrittweite).
  * [x] *Verifikation:* `.\.venv\Scripts\python.exe tests/check_flet_api.py` (PASS)

* [x] **AP-1.2: Aufgeräumtes Karten-Zahnrad-Menü & Tempo-Label Sync (AP-1.4 + AP-1.6 kombiniert)**
  * [x] Steuerungsbuttons (Tempo, Zu Live) rechts in ein kompaktes Zahnrad-Icon (`ft.Icons.SETTINGS` / `MORE_VERT`) zusammenfassen.
  * [x] Bei Tempowechsel (`_set_player_speed()`) das Label dynamisch synchronisieren (`1.5x`, `2.0x`).
  * [x] *Verifikation:* `.\.venv\Scripts\python.exe -m pytest tests/ui/test_ui_improvements.py` (PASS)

* [x] **AP-1.3: 1-Klick Snapshot / Screenshot pro Slot (P18 vorgezogen)**
  * [x] Schnappschuss-Aktion im Zahnrad-Menü und Top-Overlay integrieren (speichert PNG-Standbild im Download-Ordner).
  * [x] Tastenkürzel `C` für Snapshot auf gehoverter Karte.
  * [x] *Verifikation:* `.\.venv\Scripts\python.exe tests/verify_player_grid.py` (PASS)

---

### 🔹 Paket 2: Menüleiste & Dropdown-Bereinigung (AP-1.1 + AP-1.2 kombiniert)
>
> **Fokus:** Schlanke, kaskadierende Menüs statt blockierender Großdialoge.

* [x] **AP-2.1: Kaskadierende Flyouts für Dateiverlauf & URL-Verlauf**
  * [x] `_build_file_action_items()` und `_build_recording_action_items()` mit direkten Untermenüs der letzten 8 Einträge ausstatten.
  * [x] Klick öffnet Datei/URL direkt im aktiven Slot; Schaltfläche *"Verlauf leeren"* am Ende.
  * [x] *Verifikation:* `.\.venv\Scripts\python.exe -m pytest tests/ui/test_packet2_menus.py` (PASS)

* [x] **AP-2.2: Download-Menü Layout-Fixes & Bereinigung**
  * [x] Pfadanzeige `Pfad: ...` mit Ellipsis auf max. 34 Zeichen begrenzen, voller Pfad im Tooltip.
  * [x] Redundanten Haken bei *"Nachfragen"* beseitigen (`icon=None` bei `checked=prompt_on`).
  * [x] *Verifikation:* `.\.venv\Scripts\python.exe tests/verify_player_grid.py` (PASS)

---

### 🔹 Paket 3: Kinomodus, Echtes Vollbild & Dynamischer Footer (AP-1.3 + AP-1.5 kombiniert)
>
> **Fokus:** Beseitigung von vertikalen Scrollbalken und 100% Display-Ausnutzung.

* [x] **AP-3.1: Download-Footer Höhenanpassung, Top-Bar Status-Chip & Stream-Klassifizierung**
  * [x] Live-Downloadrate (`5`), Gesamtvolumen (`4`), Fertig-Volumen (`8`) und Ø-Session (`7`) direkt im Menüleisten-Statuschip oben.
  * [x] Stream-Zähler mit Unterscheidung Gesamt, Aktiv (`🟢`) und Inaktiv (`⏸️`).
  * [x] 0px Collapsed Footer (100% Displayfläche für Videos) mit 1-Klick-/Shortcut-`D`-Toggle.
  * [x] *Verifikation:* `.\.venv\Scripts\python.exe -m pytest tests/ui/test_packet3_download_status_and_panel.py` (PASS)

* [x] **AP-3.2: Echtes Vollbild (Kinomodus) vs. Fokus-Modus**
  * [x] Im Vollbild (`_toggle_window_fullscreen`): Menüleiste, Stepper und Download-Footer komplett ausblenden.
  * [x] Card-Padding auf 0 setzen; Video nutzt 100% der Bildschirmfläche ohne Scrollbalken.
  * [x] Fokus-Modus (`_focus_slot()`) bleibt als 1-Spalten-Raster im normalen Fenster erhalten.
  * [x] *Verifikation:* `.\.venv\Scripts\python.exe tests/verify_player_grid.py` (PASS)

---

### 🔹 Paket 4: Shortcuts-Hilfe & Drag & Drop Ingestion (AP-1.7 + AP-1.8)
>
> **Fokus:** Schnelle Tastaturnavigation und intuitive Medien-Ingestion.

* [x] **AP-4.1: Tastatur-Shortcuts Hilfedialog (`F1` / `?`)**
  * [x] `open_shortcuts_dialog()` in `player_dialogs_mixin.py` mit Hotkey-Tabelle.
  * [x] Anbindung an Taste `F1` / `?` und Menüeintrag *Tastaturkürzel...*.
  * [x] *Verifikation:* `.\.venv\Scripts\python.exe -m pytest tests/ui/test_packet4_shortcuts_and_drag_drop.py` (PASS)

* [x] **AP-4.2: Drag & Drop Ingestion für Dateien & URLs**
  * [x] `handle_dropped_sources` & `_on_window_event` für Videodateien (`.mp4`, `.mkv`, etc.) und Stream-URLs.
  * [x] Automatische Verteilung auf freie Slots ohne UI-Blockierung.
  * [x] *Verifikation:* `.\.venv\Scripts\python.exe -m pytest tests/ui/test_packet4_shortcuts_and_drag_drop.py` (PASS)

---

### 🔹 Paket 6: PlayerGrid Desktop Ergonomie (Single-Audio & Key-Seek)
>
> **Fokus:** Intelligente Tonführung und schnelle Video-Navigation.

* [x] **AP-6.1: Single-Audio-Modus („Audio follows Hover / Focus“)**
  * [x] Option in `app_settings` (`single_audio_mode: bool`).
  * [x] Beim Überfahren einer Player-Karte wird dieser Slot aktiv entstummt und alle anderen aktiven Karten non-blocking stummgeschaltet.
  * [x] Umschaltbar im Audio-Menü und per Shortcut.
* [x] **AP-6.2: Tastatur-Seek für Videos (`←`/`→` & `J`/`K`/`L`)**
  * [x] `←` / `→`: $\pm 5\text{s}$ Seek auf gehoverter Karte.
  * [x] `J` ($-10\text{s}$), `K` (Play/Pause), `L` ($+10\text{s}$) im YouTube-Stil.

---

### 🔹 Paket 7: Roomcards Web-UI Modernisierung
>
> **Fokus:** Schnelles Chunk-Paging, Infinite Scroll, Qualitätsfilter, 300ms Live-Suche & Smart DOM.

* [x] **AP-7.1: Backend Paging & Stream-Qualitätsfilter (`web_api.py` / `roomlist_client.py`)**
  * [x] Paging-Parameter `page` & `limit` (Standard 60) für schnelle 1-Page Abrufe in $\approx 100\text{ms}$ (keine blockierenden Endlosschleifen).
  * [x] Qualitätsfilter `quality`: `all`, `fhd` (1080p+), `hd` (720p+).
* [x] **AP-7.2: Frontend Infinite Scroll & 300ms Live-Suche (`app.js` / `index.html`)**
  * [x] `IntersectionObserver` am Grid-Ende lädt nächste Chunks flüssig nach und hängt Karten per `appendChild` an (kein `innerHTML = ''` Flackern).

### 🔹 Paket 7: Roomcards Web-UI Nachbesserung & Optimierung (P0 - Höchste Dringlichkeit)
>
> **Fokus:** Beseitigung der 4 Mängel aus dem User-Feedback (Screenshot 2026-10-15 025543.png) & Web-UI Gesamtreform.

* [x] **AP-7.4: Dynamisches Chunk-Paging beim Scrollen (30 / 60 / 90 / 180 / 360 / alle) (`roomlist_client.py` & `app.js`)**
  * [x] Auswahl im Dropdown „Anzeige“ definiert das maximale Gesamtkontingent (`maxQuota`: 30, 60, 90, 180, 360, 0=alle).
  * [x] Ergebnisse werden **nicht** auf einmal blockierend im Backend geladen, sondern schrittweise beim Scrollen nach unten: Seite 1 (1–90), Seite 2 (91–180), Seite 3 (181–270) usw.
  * [x] Bereinigung von `web_api.py`: `has_more` spiegelt wider, ob die aktuelle Seite voll ist (`len(rooms) >= page_limit`) bzw. noch weitere Seiten verfügbar sind.
  * [x] Der `IntersectionObserver` triggert seitenweise bis zum Erreichen des gewählten Limits (`has_more = totalLoaded < maxQuota && !isLastPage`).
* [x] **AP-7.5: Globale Plattform-Suche & Entfernung lokaler Vorfilterung (`app.js`)**
  * [x] Lokales Vorfiltern (`filterRoomsLocally()`) vollständig entfernen.
  * [x] Jede Sucheingabe und Tag-Auswahl geht mit 300ms Debounce global an das Backend / die Chaturbate-API zur Durchsuchung der gesamten Plattform-Datenbank.
  * [x] Animierter `#search-spinner` zeigt während der globalen Abfrage aktives Laden an.
* [x] **AP-7.6: Bereinigung doppelter Zuschauerzahl (`app.js`)**
  * [x] Entfernen des redundanten Eintrags `metaParts.push(viewers.toLocaleString('de-DE') + ' Z.')` aus `metaDiv` (`roomcard-meta`).
  * [x] Zuschauerzahl verbleibt sauber und prominent ausschließlich im schwebenden Badge (`roomcard-viewers`) auf dem Vorschaubild.
* [x] **AP-7.7: Qualität (Alle / 1080p+) & Ethnie-Dropdown-Filter (`index.html`, `app.js`, `roomlist_client.py`)**
  * [x] Reduzierung des Qualitäts-Dropdowns auf die zwei erlaubten Optionen: **„Alle“** und **„1080p+“** (`FA-PL-12c`).
  * [x] Ethnie-Filter (Asian, Ebony, Latina, White) wird im Dropdown verankert und filtert serverseitig sauber nach der Ethnie.
  * [x] Redundante Ethnie-Tags (`#latina`, `#asian`, `#ebony`, `#white`) werden aus der oberen Tag-Schnellauswahlleiste entfernt.
  * [x] `change`-Event-Listener für `qualitySelect` und `regionSelect` registrieren.
* [x] **AP-7.8: Allgemeine Web-UI Usability- & Performance-Härtung (`app.js` & `style.css`)**
  * [x] Intentional Hover-Delay (250ms) vor dem Start von Video-Previews, um Netzwerklast beim schnellen Mausüberfliegen zu vermeiden.
  * [x] Automatisches Entladen von Vorschau-Videos bei Mausverlassen via `preview.src = ''` und `load()` zur Freigabe von Decoder-Ressourcen.
  * [x] Stabile 16:9 Aspect-Ratio-Container gegen Layout-Shifts beim Nachladen.

---

### 🔹 Paket 8: Entflechtung, Architektur-Härtung & Beseitigung ALLER GUI-Freezes (P0)
>
> **Fokus:** Non-blocking UI-Thread, Flet-Schutz bei Stream-Reloads, Wartbarkeit und Modultrennung.

* [x] **AP-8.1a: Menü-Auslagerung (`player_menu_builder.py`)**
  * [x] Menü-Erstellung nach `src/ui/player_menu_builder.py` ausgelagert und in `PlayerRenderMixin` delegiert.
* [x] **AP-8.1b: Zen-Mode & 16:9 Randlose Kacheln (P29)**
  * [x] Kachel-Padding auf 0 gesetzt, Text-Columns entfernt, sauberes 16:9 Video-Format direkt am Rahmen.
* [x] **AP-8.1c: Asynchroner HLS-Download mit 1s-UI-Drosselung (P46)**
  * [x] `subprocess.Popen` statt blockierendem `subprocess.run` für HLS-Downloads mit Throttling gegen GUI-Freeze.
* [x] **AP-8.2: HLS Headless-Wrapper & Test-Wiederherstellung (P0)**
  * [x] Headless-Wrapper `download_master_playlist` und Popen-Mocks implementiert. Verifikation: 100% Tests grün.
* [x] **AP-8.3: Beseitigung ALLER PlayerGrid GUI-Freezes bei Stream-Fortsetzen, Reload, Download-Stop & Ingestion (P0 Dringlich)**
  * [x] **AP-8.3a (Reload-Freeze Fix):** `_reload_player_source()` vollständig asynchron über `page.run_task` kapseln. Vor dem Reload die ephemere Master-Playlist über `original_src` im Hintergrund neu auflösen (statt toter alter `entry["src"]`).
  * [x] **AP-8.3b (Thread-Safety Fix):** `_reconnect_player_source()`: Entfernung roher `page.update()`- und `video.playlist = ...`-Aufrufe aus Hintergrund-OS-Threads. Übergabe aller UI-Zustände strikt über `self.page.run_task(...)` an den Flet-Event-Loop.
  * [x] **AP-8.3c (Subprozess-Timeout Fix):** In `src/player/room_playback.py` striktes `timeout=8.0` für `_run_yt_dlp_url_probe` und `_run_website_playback_probe` erzwingen (verhindert unendliches Blockieren bei Cloudflare/Netzwerkstörungen).
  * [x] **AP-8.3d (Player-Coroutinen Timeout Fix):** `_jump_to_live_player()` und alle direkten `await video.play()`, `video.seek()`, `video.get_duration()` Aufrufe über `asyncio.wait_for(..., timeout=2.0)` gegen unendliches Hängen absichern.
  * [x] **AP-8.3e (Growing-File Demuxer & Stream Lifecycle Fix):** In `_refresh_growing_file_players()` das ständige Neusetzen von `video.playlist` bei jedem 2KB-Dateizuwachs entfernen; Live-Netzwerk-Streams dauerhaft vor Umbiegen auf unvollständige `.part.mkv`-Dateien schützen (Phase 1); $O(1)$-Jobzuordnung & Fast-Exit etablieren (Phase 2); asynchronen Duration-Monitor (`_monitor_growing_duration`) ohne Playlist-Reloads für wachsende Mediendateien einbinden (Phase 3).
  * [x] **AP-8.3f (Concurrency & Throttling Fix):** Concurrency-Limiter (`asyncio.Semaphore(2)`) für parallele Reconnect-Zyklen etablieren, um CPU-/I/O-Überlastung bei Verbindungsabbrüchen mehrerer Kacheln zu verhindern.
  * [x] **AP-8.3g (Download-Stop Freeze Fix):** In `src/ui/player_window_mixin.py:414` und `player_download_mixin.py:1271` die synchrone Ausführung von `_terminate_process_tree` in `_stop_running_downloads` beheben: Verlagerung in einen Daemon-Thread oder `asyncio.to_thread`, damit das Beenden mehrerer Prozesse (mit je 1s Grace-Period und `taskkill`) den UI-Thread nicht mehr blockiert.
  * [x] **AP-8.3h (URL-Ingestion Freeze Fix):** `add_sources()` in `player_sources_mixin.py:345` und `_resolve_hls_master_playlist()` entkoppeln: Sämtliche `urlopen()`- und `yt-dlp`-Netzwerkauflösungen in einen asynchronen Worker (`page.run_task`) auslagern, statt den Flet-Mainloop beim Einfügen von Links oder Drag & Drop zu blockieren.
  * [x] **AP-8.3i (Stream-Start Delay Fix):** Künstliche 3.0-Sekunden-Verzögerung in `_refresh_growing_file_players()` (`player_sources_mixin.py:293`) beseitigen; Direkte Netzwerk-Streams ohne aktiven Download sofort ohne Wartezeit abspielen.
  * [x] **AP-8.3j (Mouflon Cleanup Fix):** `stop_all_mouflon_proxies()` in `_finish_closing_window` aufrufen, um laufende lokale Mouflon-HLS-Proxy-Server beim Fenster-Schließen geordnet zu terminieren.
* [x] **AP-8.4: Janitor-Bereinigung, Dead-Code-Archivierung & Bugfixes (P0)**
  * [x] **AP-8.4a (Verwaiste Module archivieren):**
    * `src/roomcards/browser_fetch.py` (426 Z.) und `src/roomcards/browser_settings.py` (158 Z.) per `git mv` nach `alt/unused_src_20261015/roomcards/` archivieren und in `README.md` dokumentieren.
    * `src/ui/player_card_controls.py` (849 Z.): Bei Nicht-Verwendung nach `alt/unused_src_20261015/ui/` archivieren oder `player_render_mixin.py` final darauf umstellen.
    * `src/runtime/dvr_handoff.py` (157 Z.): Vorbereitungsmodul dokumentieren/archivieren.
  * [x] **AP-8.4b (1:1 Code-Duplikate bereinigen):**
    * Tote Duplikate `entry_room_key` und `download_job_room_key` aus `src/player/room_playback.py` (Z. 406 & 430) entfernen (Kanonisch: `room_keys.py`).
    * Hilfsfunktion `_load_playlist_text` zwischen `download_strategy.py` und `hls_download.py` konsolidieren.
    * `run_cmd_capture` in `src/runtime/dl_cb.py` entfernen (durch `run_cmd_capture_no_fail` ersetzt).
  * [x] **AP-8.4c (Totes Volume-Fading & Tray-Icon entfernen):**
    * 6 ungenutzte Fading-Methoden entfernen: `_start_player_fade`, `_fade_player_volume` (`player_render_mixin.py`) sowie `_start_entry_volume_fade`, `_fade_entry_volume`, `_start_master_volume_fade`, `_fade_master_volume` (`player_state_mixin.py`).
    * Ungenutzte Funktion `_create_tray_icon_image` in `player_window_mixin.py:264` entfernen.
    * Ungenutzte alte Checkbox-Handler `_on_history_add`, `_on_file_history_add` und `_format_file_history_label` in `player_dialogs_mixin.py` entfernen.
  * [x] **AP-8.4d (HLS Codec-Parser Bugfix):**
    * In `src/runtime/sources.py:27` die naive `payload.split(",")`-Logik in `parse_m3u8_stream_inf` durch den regex-basierten Parser `_parse_hls_attrs` ersetzen (verhindert Zerschneiden von `CODECS="avc1.4d401f,mp4a.40.2"`).
  * [x] **AP-8.4e (Tool-Pfadauflösung in `video_converter.py`):**
    * In `convert_4k_to_2k()` und `is_nvenc_available()` bare `"ffmpeg"` und `"ffprobe"` durch `resolve_command("ffmpeg")` und `resolve_command("ffprobe")` ersetzen.
  * [x] **AP-8.4f (Plattform-Validierung Recorder):**
    * In `player_recording_mixin.py:536` `_is_valid_room_url()` auf `core.py:is_live_room_url()` umstellen, damit Stripchat und xHamsterLive nicht abgewiesen werden.
* [x] **AP-8.5: Typisierung & Exception-Härtung (P0)**
  * [x] Schema aus `src/runtime/types.py` aktivieren (`PlayerEntryDict`, `DownloadJobDict`) oder bereinigen.
  * [x] Stumme `except Exception: pass`-Stellen durch strukturiertes Logging ersetzen.

---

## 🗺️ Vollständige Roadmap aller 59 Punkte (Nach Dringlichkeit & Status)

### 🟢 Bereits produktiv umgesetzt (13 Punkte)

* [x] **Punkt 1:** Kaskadierende Menüs für Dateiverlauf & URL-Verlauf (`player_menu_builder.py`)
* [x] **Punkt 2:** Download-Menü Layout-Fixes & Ellipsis-Kürzung
* [x] **Punkt 3:** Dynamischer 0px/32px Download-Footer mit Toggle (`D`)
* [x] **Punkt 4:** Aufgeräumte Player-Karte, 110px Slider & Zahnrad-Menü
* [x] **Punkt 5:** Echtes Vollbild (Kinomodus) ohne Chrome & Scrollbars
* [x] **Punkt 6:** Dynamisches Tempo-Badge (`1.5x`, `2.0x`)
* [x] **Punkt 7:** Tastatur-Shortcuts Hilfedialog (`F1` / `?`)
* [x] **Punkt 8:** Window Drag & Drop Ingestion für Medien & URLs
* [x] **Punkt 9:** Single-Audio Modus („Audio follows Hover“)
* [x] **Punkt 10:** Mausrad-Lautstärkeregelung & Tastatur-Seek (`←`/`→`, `J`/`K`/`L`)
* [x] **Punkt 18:** 1-Klick Snapshot / Standbild pro Slot (Taste `C` & Menü)
* [x] **Punkt 20:** Auto-Reconnect & Menüaktion „Neu verbinden“
* [x] **Punkt 29:** Zen-Mode & 16:9 Randlose Video-Wall Kacheln (`padding=0`)

---

### 🟢 Phase P0: Sofortiger Fokus (Web-UI Nachbesserung & Freeze-Beseitigung) — Vollständig abgeschlossen

* [x] **Paket 7 (Höchste Priorität - Web-UI Gesamtreform):**
  * 🟢 **Punkt 16 (Nachbesserung):**
    1. Anzeige > 90 Cards: Dynamisches Paging/Batching beim Scrollen (30/60/90/180/360/alle)
    2. Globale Suche: Vollständige Entfernung lokaler Vorfilterung, direkte 300ms Debounce-API-Abfrage
    3. Zuschauer-Badge: Redundante Zuschauerzahl aus der Metazeile streichen
    4. Filter: Qualität strikt auf „Alle“ & „1080p+“ reduzieren; Ethnie-Filterung im Dropdown verankern
    5. Decoder-Schutz: Hover-Delay für Previews und Decoder-Freigabe bei Mouse-Leave
* [x] **Paket 8 (Zweite Priorität - Freezeschutz, Bugfixes & Janitor-Pass):**
  * 🟢 **Punkt 46 (GUI-Freeze-Schutz):**
    1. Entkopplung von `_stop_running_downloads` (kein UI-Block bei Download-Stopps)
    2. Entkopplung von `add_sources` & URL-Resolution via `page.run_task`
    3. Asynchroner Reload & Reconnect mit Re-Resolution frischer Master-Playlists
    4. Subprozess-Timeouts (`timeout=8.0`) für `yt-dlp` in `room_playback.py`
    5. Beseitigung der 3s-Kachel-Gedenksekunde bei neuen Streams
    6. Geordneter Shutdown für Mouflon-Proxies
  * 🟢 **Punkt 47 (Janitor & Bugfixes):**
    1. Sichere Archivierung verwaister Module (`browser_fetch.py`, `browser_settings.py`) per `git mv`
    2. Bereinigung toter Duplikate (`room_playback.py`, `_load_playlist_text`, `run_cmd_capture`)
    3. Entfernung des toten Volume-Fadings (6 Methoden) und Tray-Icons
    4. Bugfix Komma-Parser in `parse_m3u8_stream_inf` (HLS-Audiocodecs)
    5. Bugfix Tool-Auflösung in `video_converter.py`
    6. Multi-Plattform Validierung in `player_recording_mixin.py`
  * 🟢 **Punkte 44, 45, 48:** Exception-Logging & `TypedDict` Schema-Aktivierung

---

### 🟠 Phase P1: Hoher Nutzen / Schnelle Playback- & Download-Gewinne (Nächster Sprint)

* [ ] **Punkt 18 (Erweiterung):** Snapshot-Zusatzoptionen (weitere Formate `.jpg`/`.webp`, benutzerdefinierter Zielordner).
* [ ] **Punkt 38:** 1-Klick Ordner-/Explorer-Button direkt am fertigen Download-Item in der Fußleiste.
* [ ] **Punkt 37:** Duplikaterkennung & Namenskonflikt-Prävention beim Download-Start.
* [ ] **Punkt 21:** Auto-Mute bei Offline-Streams (schützt vor Störgeräuschen/Rauschen).
* [ ] **Punkt 27:** Speicherplatz-Warnung & Auto-Disk-Guard (< 10 GB Warnung vor vollen Datenträgern).
* [ ] **Punkt 42:** Visuelle Toast-Benachrichtigungen / Snackbars statt statischer Header-Statuszeile.

---

### 🟡 Phase P2: Erweiterte Power-Features & Stream-Management

* [ ] **Punkt 12:** Grid-Presets & Multi-View Profile (Speichern und Laden von Slot-Belegungen).
* [ ] **Punkt 17:** Multi-Stream Playback-Sync (Simultaner Start/Seek mehrerer Perspektiven).
* [ ] **Punkt 26:** Integrierter Mini-Video-Trimmer / Clip-Cutter via FFmpeg Stream-Copy.
* [ ] **Punkt 11:** Drag & Drop Slot-Reordering (Verschieben von Kacheln innerhalb des Grids).
* [ ] **Punkt 13:** Picture-in-Picture (PiP) / Always-on-Top Mini-Player.
* [ ] **Punkt 40:** Asymmetrisches Grid-Layout (1 großer Master-Player + Thumbnail-Leiste).

---

### 🟢 Phase P3: Plattformen, Audio-Booster & Komfort-Automation

* [ ] **Punkt 15:** Auto-Record bei Online-Status von Favoriten (Hintergrund-Überwachung).
* [ ] **Punkt 30:** Lautstärke-Booster (> 100% bis 200% wie im VLC Player).
* [ ] **Punkt 31:** Per-Player Equalizer & Sprachverstärker.
* [ ] **Punkt 59:** Windows System-Tray Integration (Minimieren in den Tray für unterbrechungsfreie Downloads).
* [ ] **Punkt 55 & 56:** Smarte Ordner-Playlists & Watch-Folder Überwachung.
* [ ] **Punkt 57 & 58:** Einstellbare Interface-Skalierung (UI-Zoom) & frei belegbare Keybinds.
* [ ] **Punkte 19, 22–25, 28, 32–36, 39, 41, 49–54, 60:** Erweiterte Themes, Proxy-Support, Info-Overlay, Video-Scrubbing, Updater etc.

---

## 🧪 4. Verifikationsmatrix

Nach jedem Paket wird der folgende Verifikationslauf ausgeführt:

```powershell
# 1. API-Kompatibilitätstest
.\.venv\Scripts\python.exe .\tests\check_flet_api.py

# 2. PlayerGrid UI & Mixin-Verifier
.\.venv\Scripts\python.exe .\tests\verify_player_grid.py

# 3. Gezielte Pytest Unit-Tests
.\.venv\Scripts\python.exe -m pytest tests/ui/ -v
```

---

## 🛡️ 5. Fallback-Baseline & Rollback-Strategie

| Eigenschaft | Wert / Referenz |
| :--- | :--- |
| **Git-Tag (Baseline)** | `v1.0.0-baseline-pre-ui` |
| **Commit-Hash** | `d6e2114` (Basis: `977b64b`) |
| **Zustand** | Schritte 0–12 vollständig abgeschlossen, alle Tests grün. |
| **Rollback auf Baseline** | `git reset --hard v1.0.0-baseline-pre-ui` |
| **Paketweiser Rollback** | Jedes Paket wird in einem separaten Git-Commit gespeichert (`git revert <commit>`). |
