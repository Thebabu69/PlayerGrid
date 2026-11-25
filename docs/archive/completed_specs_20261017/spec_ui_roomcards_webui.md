# Spezifikation & UI-Design Master: Roomcards Web-UI

**Dokument-Typ**: Modul-Spezifikation Roomcards Web-Interface  
**Verwandtes Dokument**: `docs/active/spec_ui_playergrid_desktop.md` (Desktop Player)  
**Status**: Umgesetzt & Verifiziert (100% Pass)  
**Datum**: 2026-10-17  

---

## 1. Übersicht & Zielsetzung

Die Roomcards Web-UI (`src/roomcards/web/`) dient als Stream-Discovery und Schnellstart-Zentrale.
Die Oberfläche wird auf maximale Übersichtlichkeit, Informationsdichte und unterbrechungsfreie Stream-Vorschau optimiert.
Kernziele:
1. **Drastisch kompaktere Kacheln (180px)**: Mehr als doppelt so viele Streams auf einen Blick sichtbar (-35% Breite, -40% Höhe).
2. **Freie Vorschau (Clean Preview)**: Das Vorschaubild und der flüssige Hover-Videostream bleiben zu 100% frei von überlagernden Buttons.
3. **Prominente Stream-On Zeit**: Direkte Anzeige der Uptime (z. B. `⏱ 14m`) als Badge oben links neben `● LIVE`.
4. **Klare Aktionsleiste unter der Karte**:
   - `[📥 Aufnahme]`: Startet den Stream-Download im Hintergrund.
   - `[↗ Tab]`: Öffnet den Stream in HD in einem neuen Browser-Tab.
   - `[Ähnliche]`: Filtert auf ähnliche Models.
   - Klick auf das Bild: Öffnet den Stream direkt im PlayerGrid.
5. **Prominente "Aktive Tags"-Leiste**: Eindeutige Leiste direkt unter der Suchleiste mit 1-Klick-Entfernen `[×]` und `Alle Filter zurücksetzen`.

---

## 2. Visuelles Layout & Komponenten

### 2.1 Kopfleiste & Filterung
* **Dateien**: `src/roomcards/web/index.html`, `src/roomcards/web/static/style.css`, `src/roomcards/web/static/app.js`
* **Obere Zeile**:
  - **Omnibox**: Zentrales Suchfeld für Text, Stichwörter oder `#tags`.
  - **Filter-Pills**: Kompakte Auswahlelemente für `Ethnie: Alle ▾` und `Sortierung: Gerade gestartet (Uptime ↑) ▾`.
* **Aktive Filter & Tags Leiste**:
  - Eigene Zeile direkt unter der Omnibox:
    ```html
    <div class="active-filter-bar">
      <span class="filter-label">🏷️ Aktive Tags:</span>
      <div class="tag-badge">#dancing <button class="btn-close">×</button></div>
      <div class="tag-badge">#latina <button class="btn-close">×</button></div>
      <button class="btn-clear-all">Alle Filter zurücksetzen</button>
    </div>
    ```

### 2.2 Kompakte Roomcard (180px)
* **Kachel-Raster**: `grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));` mit `gap: 12px;`
* **Vorschaubereich (16:10)**:
  - Vollflächiges Thumbnail / bei Maus-Hover flüssiger MP4/MJPEG-Videostream.
  - **Keine störenden Hover-Buttons im Bild!**
  - **Badges oben links**:
    - `● LIVE` (rot)
    - `⏱ Uptime` (cyan, z. B. `⏱ 2m`, `⏱ 14m`, `⏱ 1h 25m`)
  - **Badges unten / oben rechts**:
    - `✔ Im Grid` (grün, wenn bereits im PlayerGrid aktiv)
    - `👥 Zuschauer` (unten rechts)
    - `★ Favorit` (oben rechts)
* **Kartenkörper (Info)**:
  - Zeile 1: Name (`12px`, Bold) und Alter (`10px`).
  - Zeile 2: Thema / Room-Subject (`10px`, dezent, 1 Zeile Ellipsis).
  - Zeile 3: Mini-Tags (`9px`, z. B. `#latina`, `#dancing`).
* **Karten-Aktionen (Footer)**:
  - `[📥 Aufnahme]` (Blauer Haupt-Button): Startet `action="download"` via `/api/open-room`.
  - `[↗ Tab]` (Dezenter Button): Öffnet `/preview-video/<username>?quality=max` im Browser.
  - `[Ähnliche]` (Dezenter Button): Zeigt thematisch verwandte Rooms.

---

## 3. Technische Umsetzung & API-Integration

### 3.1 JavaScript (`src/roomcards/web/static/app.js`)
* `createRoomcard(room)`:
  - Einbindung des `badge-uptime` Elements oben links im Bildcontainer unter Verwendung von `formatUptime(getRoomUptimeSeconds(room))`.
  - Hinzufügen des Klick-Handlers auf den Bildcontainer: `handleLiveStart(room, div)` (öffnet Stream im Grid).
  - Umgestaltung der `roomcard-actions`:
    - Button 1: `btn-action-rec` (`[📥 Aufnahme]`), ruft `handleDownloadStart(room)` auf (`action="download"`).
    - Button 2: `btn-preview-tab` (`[↗ Tab]`), öffnet Stream in neuem Tab.
    - Button 3: `btn-similar` (`[Ähnliche]`), ruft `showSimilarRooms(room)` auf.
* `renderActiveFilterBar()`:
  - Dynamisches Rendern der aktiven Filter und Tags mit `[×]` Buttons.

### 3.2 Stylesheet (`src/roomcards/web/static/style.css`)
* Entfernen der alten CSS-Klassen `.hover-actions` und `.roomcard-actions .btn-play`.
* Ergänzung der Klassen:
  - `.active-filter-bar`, `.tag-badge`, `.btn-close`, `.btn-clear-all`.
  - `.badge-uptime`.
  - `.card-footer`, `.btn-action-rec`, `.btn-action-subtle`.

---

## 4. Verifikationsplan (Roomcards Web-UI)

1. `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py` (Playwright-Tests für Filter, Autocomplete, Kachel-Klicks).
2. Automatisierter Screenshot-Check: Rendern der echten Web-Oberfläche via Playwright und optischer Abgleich.
3. Volle Suite: `pwsh -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1`.
