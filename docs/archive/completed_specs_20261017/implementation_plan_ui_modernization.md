# Implementierungsplan: UI-Modernisierung von PlayerGrid (Menü & Download-Panel)

## 1. Goal Description

Die Benutzeroberfläche von PlayerGrid außerhalb der Video-Kacheln soll von einer rein zweckmäßigen Tabelle/Leiste in ein modernes, elegantes Desktop-Erlebnis im **Dark-Slate / Cyber-Glass Look** transformiert werden.

Wichtige Ziele:

1. **Modernisierte Kopfzeile**:
   * App-Branding-Kapsel `[PG]` mit Statuspunkt.
   * Dezente Pill-Buttons für Hauptmenüs (`Datei ▾`, `Aufnahmen ▾`, `Downloads ▾`, `Roomcards ▾`).
   * Schneller Spaltenwähler `[ 1 ][ 2 ][ 3 ][ 4 ]` (Direkt-Umschaltung des Grids ohne Menü-Umweg).
   * Elegante Master-Lautstärke-Kapsel mit Slider und Live-%-Anzeige.
   * Pulsierende rote `REC`-Pill bei aktiven Aufnahmen.
   * Echtzeit-Traffic-Chip (`⚡ 3.8 MB/s | 📦 2.4 GB ▾`).
2. **Aufgeräumte Untermenüs**:
   * Jedes Menü erhält bunte Icons, saubere Trennlinien und rechtsbündige Tastenkombinationen (`Strg+O`, `Strg+R`, etc.).
3. **Card-Style Download-Panel**:
   * Ersatz der starren Texttabelle durch moderne Mini-Karten mit farbigen Status-Badges, Fortschrittsbalken und Direkt-Aktionen (`[Play]`, `[Ordner]`, `[Trim]`, `[Stopp]`).
   * Interaktiver Accordion-Header zum bequemen Ein- und Ausklappen.

---

## 2. Visuelle Voransicht (Designmuster / Mockup)

### A. Kopfzeile & Menüleiste (Aktuell vs. Ziel-Design)

```
[IST-ZUSTAND]:
┌───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ Datei  Aufnahmen  Downloads  Roomcards │ Spalten: [-] 2 [+] │ 🔊 [─────] │ ⚡ 0 B/s | 📦 0 B | 📺 0 ▾ │ [Alle beenden] │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

[ZIEL-DESIGN (MODERN DARK SLATE)]:
┌───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ [PG] │  Datei ▾   Aufnahmen ▾   Downloads ▾   Roomcards ▾  │  [ 1 ][ 2 ][ 3 ][ 4 ]  │  🔊 [──●──] 100%  │  ● REC (2)  │  ⚡ 4.2 MB/s ▾  │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### B. Menü- & Untermenü-Designmuster (Beispiel: „Datei“ & „Aufnahmen“)

```
┌─ Datei ───────────────────────────────────┐     ┌─ Aufnahmen ────────────────────────────────┐
│  📂 Datei öffnen...                Strg+O │     │  🔴 Alle Streams aufnehmen          Strg+R │
│  🔗 URL hinzufügen...              Strg+N │     │  ⏹ Alle Aufnahmen stoppen    Strg+Shift+R │
│  📋 Aus Zwischenablage             Strg+V │     ├────────────────────────────────────────────┤
├───────────────────────────────────────────┤     │  ✂ Video manuell trimmen...        Strg+T │
│  🪟 In neuem Einzelfenster         Strg+W │     │  📁 Aufnahme-Ordner öffnen         Strg+E │
│  ⛶ Vollbild umschalten                F11 │     ├────────────────────────────────────────────┤
├───────────────────────────────────────────┤     │  Letzte Aufnahmen                       ▸  │
│  🧹 Alle Streams beenden           Strg+Q │     │    ├── lana_lee__20261016_214343.mkv (1.2GB)│
│  ❌ Beenden                        Alt+F4 │     │    └── sweet_maya__20261016.mkv     (450MB)│
└───────────────────────────────────────────┘     └────────────────────────────────────────────┘
```

### C. Download-Panel: Kachel-/Card-Ansicht (Statt Tabellen-Text)

```
┌───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 📥 Downloads & Aufnahmen (2 aktiv)  •  Gesamt: ⚡ 3.8 MB/s  📦 2.4 GB                                     [▲] Einklappen │
├───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ [ Alle (5) ]  [ Aktiv (2) ]  [ Aufnahmen (2) ]  [ Fertig (3) ]                       [ 📁 Ziel: E:\Downloads ]        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐ │
│ │ 🔴 lana_lee (Live-Aufnahme)                                                       Gestartet: 21:43 (Dauer: 01:14) │ │
│ │    [████████████████████████████████████░░░░░░░░░░░░░░░░] 68% • 2.1 MB/s • 842 MB                                 │ │
│ │    Datei: lana_lee__20261016_214343.part2.mkv                  [ ▶ Im Grid ]  [ 📁 Ordner ]  [ ✂ Trim ]  [ ⏹ Stopp ] │ │
│ └───────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘ │
│ ┌───────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐ │
│ │ 🟢 sweet_maya (Fertiggestellt)                                                    Beendet um 21:30 (Größe: 1.1 GB)│ │
│ │    [████████████████████████████████████████████████████] 100% • Fertig & Normalisiert                              │ │
│ │    Datei: sweet_maya__20261016_201201.mkv                      [ ▶ Abspielen ]  [ 📁 Ordner ]  [ 🗑 Aus Liste ]      │ │
│ └───────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. User Review Required

> [!IMPORTANT]
> **Spalten-Umschaltung**: Der neue Segmented Button `[ 1 ][ 2 ][ 3 ][ 4 ]` ersetzt das bisherige `[-] 2 [+]` Textfeld. Dies spart Platz und erlaubt das Umschalten mit exakt einem Klick. Der Spaltenwert wird wie gewohnt sofort im Fenster und in den App-Settings persistiert.

> [!TIP]
> **Karten-Layout im Download-Panel**: Die Zeilenhöhe wächst leicht von ca. 30px auf ca. 56px pro Download, bietet dafür aber sofort lesbare Fortschrittsbalken, Thumbnail/Icon und große, fingertaugliche Aktionsschaltflächen, ohne horizontales Scrollen zu erzwingen.

---

## 4. Proposed Changes & Vorgehensweise

Wir teilen die Umsetzung in **3 überschaubare, testbare Schritte**:

### Schritt 1: Header- & Menüleisten-Modernisierung (`src/player/player_grid.py`)

* **Branding-Badge**: `[PG]` Kapsel links.

* **Pill-Button Styling**: Menü-Buttons erhalten weiches Hover-Highlighting und einheitliche Schriften.
* **Segmented Column Selector**: `[ 1 ][ 2 ][ 3 ][ 4 ]` Pill-Gruppe.
* **Master-Volume-Kapsel**: Kompakter Slider mit integrierter Live-%-Anzeige und Klick-Mute.
* **Pulsierende REC-Pill**: Zeigt Anzahl aktiver Aufnahmen.

### Schritt 2: Menü-Popups & Tastenkombinationen (`src/ui/player_render_mixin.py` & `src/player/player_grid.py`)

* Dropdown-Menüs mit thematischen Icons und einheitlicher Rechtsbündigkeit der Shortcuts.

### Schritt 3: Download-Panel Card-Style (`src/ui/download_panel_builder.py`)

* Umbau von `build_download_rows()` auf das Card-Layout mit farbigem Status-Badge, zweistufigem Text, schlankem ProgressBar und Quick-Action-Buttons.

* Accordion-Klick auf den gesamten Header zum Ein-/Ausklappen.

---

## 5. Verification Plan

### Automated Tests

1. **Targeted Pytest**:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_player_gestures.py tests/player/test_audio_focus_contracts.py
   ```

2. **Gesamt-Verifier**:

   ```powershell
   .\.venv\Scripts\python.exe tests/verify_player_grid.py
   ```

3. **Flet API Prüfung**:

   ```powershell
   .\.venv\Scripts\python.exe tests/check_flet_api.py
   ```

### Manual Verification

1. App über PowerShell starten:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1
   ```

2. Optik der Menüleiste prüfen:
   * Hover über `Datei`, `Aufnahmen`, etc.
   * Klick auf Spalten `[ 1 ]`, `[ 2 ]`, `[ 3 ]`, `[ 4 ]` -> Kacheln ordnen sich sofort um.
   * Master-Volume-Slider bewegen -> Prozentwert aktualisiert sich flüssig.
3. Stream starten & Aufnahme aktivieren:
   * Prüfen, ob `● REC (1)` im Header rot aufleuchtet.
   * Klick auf `⚡ Traffic-Chip` -> Download-Panel klappt auf und zeigt die neue Download-Karte mit Live-Balken.
