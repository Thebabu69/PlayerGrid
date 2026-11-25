# Design-Master & Spezifikation: PlayerGrid UI-Modernisierung

**Status**: Entwurf & Planung  
**Datum**: 2026-10-16  
**Ziel**: Transformation von PlayerGrid (Menü, Header, Untermenüs, Download-Panel und Dialoge) in eine moderne, elegante Desktop-Oberfläche im **Dark-Slate / Cyber-Glass Look & Feel**.

---

## 1. Design-System & Globale Tokens

### 1.1 Farbpalette (Dark Slate Palette)

| Token-Name | Hex-Wert | Verwendung |
| :--- | :--- | :--- |
| **`BG_CANVAS`** | `#0B0F19` | Extrem dunkler Basishintergrund der gesamten Anwendung |
| **`BG_HEADER`** | `#0F172A` | Kopfzeile (Menüleiste, Branding) |
| **`BG_PANEL`** | `#1E293B` | Download-Panel, Dialoge, Menü-Popups, Kachelrahmen |
| **`BG_SURFACE_HOVER`** | `#334155` | Hover-Status für Menüeinträge, Buttons, Download-Zeilen |
| **`BG_SURFACE_ACTIVE`**| `#475569` | Gedrückte / aktive Tabs und Buttons |
| **`BORDER_SUBTLE`** | `#1E293B` | Dezente Trennlinien (0.5px bis 1px) |
| **`BORDER_FOCUS`** | `#38BDF8` | Fokus-Ränder und aktive Selektoren (Sky-400) |
| **`ACCENT_PRIMARY`** | `#10B981` | Emerald-Grün (Audio aktiv, Play, Erfolg, Erledigt) |
| **`ACCENT_DOWNLOAD`** | `#0EA5E9` | Sky-Blau (Download-Fortschritt, Netzwerk, HLS) |
| **`ACCENT_RECORD`** | `#EF4444` | Live-Aufnahme, Warnung, Löschen |
| **`ACCENT_WARNING`** | `#F59E0B` | Reconnect, Buffer-Warnung, Wartend |
| **`TEXT_PRIMARY`** | `#F8FAFC` | Haupttexte, Titel, aktive Menüpunkte |
| **`TEXT_SECONDARY`** | `#94A3B8` | Metadaten, Tastatur-Kürzel, Tooltips, Nebentexte |
| **`TEXT_MUTED`** | `#64748B` | Deaktivierte Elemente, Zeitstempel, Platzhalter |

### 1.2 Geometrie & Typografie
- **Border-Radius**:
  - Pill-Buttons / Badges: `999` (Vollständig rund)
  - Cards & Dialoge: `8` bis `10`
  - Menü-Popups & Tooltips: `6`
- **Schriftgrößen (Flet / Inter / Roboto)**:
  - App-Titel / Branding: `12px`, Bold (`W_700`)
  - Menütitel & Tab-Beschriftung: `11px`, Medium (`W_500` / `W_600`)
  - Menü-Inhalte & Buttons: `11px`, Regular
  - Metadaten / ETA / Shortcuts: `9.5px` bis `10px`, Monospace-Feeling

---

## 2. Kopfzeile (Header & Menüleiste)

```
┌────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ [PG]  Datei ▾  Aufnahmen ▾  Downloads ▾  Roomcards ▾ │ [ 1 ][ 2 ][ 3 ][ 4 ] │ 🔊 [──●──] 100% │ ● REC 00:14:22 │ ⚡ 4.2 MB/s ▾ │
└────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 2.1 Visuelle Gliederung (Links nach Rechts)

1. **Branding-Badge ganz links:**
   * Abgerundete kleine Kapsel: `[PG]` (Dunkelblau `#1E293B`, Text Weiß, grüner Live-Dot `width=4, height=4`).
   * Tooltip: *"PlayerGrid Desktop v2.4"*
2. **Menü-Pill-Buttons (`Datei`, `Aufnahmen`, `Downloads`, `Roomcards`):**
   * Kein nackter Text mehr! Kompakte Buttons mit Padding (`horizontal=8, vertical=4`).
   * Hover-Effekt: Hinterleuchtung mit `#1E293B` und weicher Rahmen.
   * Dezentes Chevron-Down (`▾`, 10px) zeigt an, dass es ein Dropdown-Menü ist.
3. **Schnellwähler für Spalten (Grid-Columns):**
   * Integrierte 4-teilige Segment-Pill: `[ 1 ] [ 2 ] [ 3 ] [ 4 ]`.
   * Die aktuell ausgewählte Spaltenzahl ist hervorgehoben (Blauer/Grüner Hintergrund), Klick schaltet ohne Umweg über Menüs sofort um.
4. **Master-Volume-Pill:**
   * Kapsel mit Lautsprecher-Icon, schlankem Mini-Slider (Breite 70px) und Live-Prozent-Anzeige (`100%`).
   * Klick auf das Lautsprecher-Icon schaltet global stumm (`Strg+M`).
5. **Live-Recording Status-Pill (Nur sichtbar, wenn Aufnahmen laufen):**
   * Signal-Roter Hintergrund (`#EF4444` mit Opacity), roter pulsierender Punkt, Text: `● REC (2 aktiv)`.
   * Klick öffnet direkt das Download-Panel im Tab *Aufnahmen*.
6. **Download-Quick-Chip (Ganz rechts):**
   * Zeigt kompakte Echtzeit-Werte: `⚡ 4.2 MB/s  |  📦 1.4 GB  |  📺 3 Streams  ▾`.
   * Klick klappt das untere Download-Panel ein oder aus (Shortcut `D`).

---

## 3. Detailliertes Menü- und Untermenü-Design

Alle Popup-Menüs erhalten einheitlich:
- Hintergrund: `#0F172A` mit `border=ft.Border.all(1, "#334155")` und `border_radius=8`.
- Einheitliche Zeilenhöhe: 32px pro Menüpunkt.
- **Linke Spalte**: Buntes Icon (15px) mit thematischer Akzentfarbe.
- **Mitte**: Deutscher Beschriftungstext (`11.5px`, `#F8FAFC`).
- **Rechte Spalte**: Tastatur-Kürzel in dezentem Grau (`#94A3B8`, z. B. `Strg+O`).

### 3.1 Menü „Datei“
```
[ 📂 Datei öffnen...                  Strg+O ]
[ 🔗 URL / Stream hinzufügen...       Strg+N ]
[ 📋 URL aus Zwischenablage öffnen    Strg+V ]
─────────────────────────────────────────────
[ 🪟 In neuem Einzelfenster öffnen    Strg+W ]
[ ⛶ Vollbild umschalten                   F11 ]
─────────────────────────────────────────────
[ 🧹 Alle Streams beenden              Strg+Q ]
[ ❌ Beenden                           Alt+F4 ]
```

### 3.2 Menü „Aufnahmen“
```
[ 🔴 Alle aktiven Streams aufnehmen   Strg+R ]
[ ⏹ Alle Aufnahmen stoppen           Strg+Shift+R ]
─────────────────────────────────────────────
[ ✂ Video manuell trimmen...         Strg+T ]
[ 📁 Aufnahme-Ordner im Explorer      Strg+E ]
─────────────────────────────────────────────
[ Letzte Aufnahmen (Untermenü)             ▸ ]
   ├── lana_lee__20261016_214343.mkv  (1.2 GB)
   ├── sweet_maya__20261016_201201.mkv (450 MB)
   └── Mehr anzeigen...
```

### 3.3 Menü „Downloads“
```
[ 📥 Neues Download-Ziel wählen...           ]
[ 📊 Download-Panel ein-/ausklappen        D ]
─────────────────────────────────────────────
[ ⚙ Auto-Concat für Mehrfachparts     [✓ AN] ]
[ ❓ Beim Schließen nach Behalten fragen [✓ AN] ]
─────────────────────────────────────────────
[ 🗑 Abgeschlossene aus Liste leeren          ]
```

### 3.4 Menü „Roomcards“
```
[ 🌐 Roomcards im Browser öffnen      Strg+B ]
[ 🔄 Raumliste neu laden                  F5 ]
─────────────────────────────────────────────
[ ⭐ Nur Favoriten anzeigen            [  AUS] ]
[ 🏷 Tags & Filter konfigurieren...          ]
```

---

## 4. Download-Panel (Unten)

```
┌────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 📥 Downloads & Aufnahmen (2 aktiv)  •  Gesamt: ⚡ 3.8 MB/s  📦 2.4 GB                       [—] Einklappen │
├────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ [ Alle (5) ]  [ Aktiv (2) ]  [ Aufnahmen (2) ]  [ Fertig (3) ]  [ Fehler (0) ]    [⚙ Ziel: E:\Downloads] │
├────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ┌────────────────────────────────────────────────────────────────────────────────────────────────────┐ │
│ │ 🔴 lana_lee (Live-Stream)                                                                           │ │
│ │    [████████████████████████████░░░░░░░░░░░░░░░░░░░░] 65%  •  2.1 MB/s  •  842 MB  •  01:14:22    │ │
│ │    Status: Aufnahme läuft (.part2)                  [📁 Ordner] [✂ Schnitt] [⏹ Stopp & Behalten]   │ │
│ └────────────────────────────────────────────────────────────────────────────────────────────────────┘ │
│ ┌────────────────────────────────────────────────────────────────────────────────────────────────────┐ │
│ │ 🔵 sweet_maya (HLS Download)                                                                        │ │
│ │    [████████████████████████████████████████████████] 100%  •  Fertiggestellt  •  1.1 GB            │ │
│ │    Status: Normalisiert & gespeichert               [▶ Im Player öffnen] [📁 Ordner] [🗑 Entfernen] │ │
│ └────────────────────────────────────────────────────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 4.1 Die 3 Schichten des Download-Panels

1. **Interaktiver Accordion-Header (Höhe: 26px):**
   * Klick auf die gesamte Leiste klappt auf/zu.
   * Zeigt links Icon + Titel `Downloads & Aufnahmen`, in der Mitte aggregierten Speed und Traffic, rechts den Einklapp-Button mit Pfeil (`▲ / ▼`).
2. **Filter-Tabs mit dynamischen Zählern:**
   * Moderne Sub-Tabs als zusammenhängende Button-Leiste:
     * `Alle (N)`
     * `Aktiv (N)` (mit blauem Punkt)
     * `Aufnahmen (N)` (mit rotem Punkt)
     * `Fertig (N)` (mit grünem Häkchen)
   * Rechtsbündig: Button `[📁 Zielordner ändern]`.
3. **Karten-Ansicht pro Download (Card-Row-Design):**
   * Statt nackter Tabelle erhält jeder Eintrag einen eigenen Container mit:
     * **Linkes Badge**: Roter Punkt für `Aufnahme`, Blauer Punkt für `HLS-Download`, Grüner Haken für `Fertig`.
     * **Zweistufiger Name**: Titel in fett (`lana_lee`), darunter Subline mit Dateiname oder Segment-Info (`.part2.mkv`).
     * **Schlanker ProgressBar (`height=4`, `border_radius=2`)**:
       * Farbe: Blau (`#0EA5E9`) für normale Downloads, Rot (`#EF4444`) für Live-Aufnahmen, Grün (`#10B981`) bei 100%.
     * **Metadaten-Reihe**: `2.1 MB/s • 842 MB • Laufzeit 01:14:22` in aufgeräumter Monospace-Optik.
     * **Schnell-Aktionsbuttons**:
       * `[▶ Play]` (startet Wiedergabe sofort in einer Kachel)
       * `[📁 Ordner]` (öffnet Explorer mit Markierung)
       * `[✂ Trim]` (öffnet Schnitt-Dialog)
       * `[⏹ Stopp]` / `[🗑 Aus Liste entfernen]`

---

## 5. Technische Architektur & Umsetzungsphasen

### Phase 1: Header- & Menü-Modernisierung
* **Dateien**: `src/player/player_grid.py`, `src/ui/player_window_mixin.py`
* **Inhalt**:
  * Implementierung der Pill-Buttons für Menüs mit konsistenten Icons und Shortcuts.
  * Einbau der Spalten-Wahl-Pill `[ 1 ][ 2 ][ 3 ][ 4 ]`.
  * Einbau der Master-Volume-Kapsel mit Prozentwert.
  * Einbau der pulsierenden `REC`-Pill.

### Phase 2: Download-Panel Card-Style & Tabs
* **Dateien**: `src/player/player_download_mixin.py`, `src/player/player_grid.py`
* **Inhalt**:
  * Umbau von `_build_download_row` auf das neue Kachel-/Card-Format.
  * Modernisierung der Tabs mit Zähl-Badges.
  * Accordion-Klick auf den gesamten Header.

### Phase 3: Menü-Popups & Kontextmenüs
* **Dateien**: `src/ui/player_render_mixin.py`, `src/ui/player_card_builder.py`
* **Inhalt**:
  * Styling der Flet-PopupMenus mit Icons, Tastatur-Kürzeln und Hover-Farben.
  * Angleichung der Einstellungs- und Schnitt-Dialoge an das Dark-Slate-Design.

---

## 6. Verifikations- und Testkriterien

1. **Flet API Stabilität**: Alle Icons und Themes müssen Flet 0.85/0.86 kompatibel sein (`tests/check_flet_api.py`).
2. **Nicht-blockierende UI**: Alle neuen Schnellwähler (Cols, Volume, Tabs) müssen verzögerungsfrei und non-blocking reagieren.
3. **Regressionstests**: `tests/verify_player_grid.py` und `pytest tests/player/` müssen weiterhin 100% PASS liefern.
4. **Deutschsprachige Benutzeroberfläche**: Alle Labels, Tooltips und Statusmeldungen bleiben strikt auf Deutsch.
