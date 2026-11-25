# Designabgleich — Download-Panel und Roomcards-Web-UI

**Stand: 2026-08-18** · Zielbild: `docs/reference/player_grid_final.png`

Diese Datei war ursprünglich ein Änderungsprotokoll („Umgesetzte Änderungen").
Sie ist jetzt ein Abgleich zwischen Zielentwurf und Code, weil der Entwurf
nicht vollständig umgesetzt war.

---

## Umgesetzt

| Element | Umgesetzt am | Fundstelle |
|---|---|---|
| Custom Tab-Buttons statt `SegmentedButton`, Underline unter dem aktiven Tab | 2026-07 | `player_grid.py` — `tab_active_button` ff. |
| `_on_tab_click()` + Aktualisierung von Text, Rahmen und Farbe je Tab | 2026-07 | `player_download_mixin.py` — `refresh_downloads()` |
| Statistik-Text von `size=9` auf `size=11` | 2026-07 | `player_grid.py` — `download_stats_text` |
| **Tabs in eigener Zeile unter der Kopfzeile, linksbündig** | 2026-08-18 | `player_grid.py` — `download_tabs_row` |
| **Spaltenköpfe in Großbuchstaben** (ROOM / TYP / GELADEN / DATEI) | 2026-08-18 | `player_download_mixin.py` — `_download_cell(bold=True)` |
| **Dateiname als blauer Chip** | 2026-08-18 | `player_download_mixin.py` — `_download_file_cell()` |
| **„Geladen"-Wert grün** | 2026-08-18 | `player_download_mixin.py` — `color=ft.Colors.GREEN_400` |
| **Statusanzeige als grüne Pille mit Punkt** | 2026-08-18 | `player_grid.py` — `status_pill` |

Die Tab-Zeile belegt zusätzlichen Platz; `download_tabs_row_height` (26) geht
deshalb in `_update_download_panel_height()` ein.

---

## Bewusst abweichend

**Aktiv-Tab hat 9 statt 4 Spalten.** Das Zielbild zeigt für „Aktiv" nur
ROOM / TYP / GELADEN / DATEI. Der Code hat dort zusätzlich `#`, Status, Start,
Dauer und Rate — Laufzeitinformationen, die das Mockup nicht vorsah, die bei
laufenden Downloads aber gebraucht werden. Die Tabs „Behalten" und „Gelöscht"
entsprechen dem Entwurf exakt (4 Spalten).

**Keine „leer"-Platzhalter, keine zustandsabhängigen Kartenrahmen.**
Im Zielbild vorhanden, per Nutzerentscheidung (2026-08-18) nicht gewünscht.

---

## Offen: Schriftgrößen

Der Entwurf entstand in **Claude Design** (HTML-Artboard, also CSS-Pixel).
Flet rechnet ebenfalls in logischen Pixeln — laut `flet/controls/text_style.py:250`:
„The size of glyphs (in logical pixels)". Ein Umrechnungsfaktor zwischen pt und
px entfällt damit.

**Der Maßstab des Entwurfs ist trotzdem unklar.** Gemessen:

| Messung | Wert |
|---|---|
| Bilddatei | 1472 × 1104 px |
| Fenster im Bild | 1472 × 1040 px → Seitenverhältnis **1,415** |
| Tab-Beschriftung im Entwurf | 20 px |
| Tab-Beschriftung im echten Screenshot (Code: `size=11`) | 11 px |

Das Seitenverhältnis ist weder 16:9 (1,778) noch 4:3 — der Entwurf ist also
keine maßstabsgetreue Bildschirmvorlage, sondern eine proportionale Skizze.
Auf 1920 px Breite hochgerechnet ergäbe die Tab-Beschriftung 26 px, auf 2560 px
sogar 35 px, gegenüber aktuell 11.

**Deshalb wurden keine Größenwerte aus dem Entwurf übernommen.** Wer das
nachholen will, braucht die Artboard-Breite, für die der Entwurf gedacht war —
dann ist der Faktor `zielbreite / 1472`.


---

# Roomcards-Web-UI

**Stand: 2026-08-18** · Zielbild: `docs/archive/roomcards_design.png`

Der Entwurf war ursprünglich für die **Flet**-Oberfläche gedacht
(`roomcards_aenderungen.md` nennt ausschließlich `browser.py` und
`browser_render.py`) und dort vollständig umgesetzt. Die Web-UI entstand in den
Lanes RCW2/RCW4 auf Funktionsparität hin und folgte dem Entwurf nie. Am
2026-08-18 wurde sie nachgezogen.

## Umgesetzt

| Element | Fundstelle |
|---|---|
| Werkzeugleiste mit segmentierten Schaltflächen „Ansicht" / „Einstellungen" | `web/index.html` — `.seg-group` |
| Beschriftete Auswahlfelder „Tag-Modus" / „Bild" / „Limit" | `web/index.html` — `.field` |
| Status rechtsbündig in der Werkzeugleiste statt über dem Raster | `style.css` — `.status { margin-left: auto }` |
| Suchzeile mit vorangestellter Beschriftung „Suche" / „Tags" | `.search-field` + `.search-label` |
| Tag-Chips als Pillen, ausgewählt in Blau | `.tag-chip.active` |
| Vier große abgerundete Registerkarten | `.tab-btn` |
| Karte: LIVE-Kennzeichen oben links | `app.js` — `roomcard-live-badge` |
| Karte: Zuschauerzahl unten rechts im Bild | `app.js` — `roomcard-viewers` |
| Karte: Metazeile „Zuschauer · Ort" | `app.js` — `roomcard-meta` |
| Karte: Stern als Überlagerung im Bild statt über der Karte | `.btn-favorite` |
| Tab-Beschriftungen an den Entwurf angeglichen | „Downloads & Live", „Favoriten offline" |
| Limit-Auswahl an die Anfrage gebunden (war fest auf 90) | `app.js` — `currentFilters.fetchLimit` |

## Dabei gefundene Fehler

Die Web-UI war **nicht lauffähig**, unabhängig vom Design:

1. `web_server.py` rief `app.send_file(...)` auf — `send_file` ist eine Funktion
   aus `flask`, keine Methode am App-Objekt. Die Startseite lieferte einen
   `AttributeError`.
2. `Flask(__name__)` setzt den Standard-Statikordner auf
   `src/roomcards/static` — dieses Verzeichnis existiert nicht, die Assets
   liegen in `src/roomcards/web/static`. `/static/style.css` und
   `/static/app.js` lieferten dauerhaft 404; die Seite hatte weder Gestaltung
   noch Logik.

Beides behoben und durch zwei Regressionstests abgesichert
(`web_ui: Startseite und Assets werden ausgeliefert`,
`web_ui: index.html enthaelt alle von app.js benoetigten IDs`).

## Größen

Wie beim Download-Panel nicht aus dem Entwurf übernommen. Beide Artboards sind
1472 px breit; für 16:9 müsste die Höhe 828 px betragen, tatsächlich sind es
716 px (Roomcards, auf den Inhalt beschnitten) und 1040 px (Player-Grid). Für
die Web-UI ist das ohne Belang, weil das Raster fließend ist
(`repeat(auto-fill, minmax(300px, 1fr))`) und sich jeder Fensterbreite anpasst.
