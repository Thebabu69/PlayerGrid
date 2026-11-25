# PlayerGrid UI & Feature Feedback Points

Dieses Dokument sammelt strukturiert alle Punkte, Feedback-Wünsche, UI/UX-Verbesserungen, neue Feature-Ideen und Code-Refactoring-Konzepte.

---

## 📋 Konkrete UI/UX-Punkte & Bugfixes (Punkte 1 bis 8)

### Punkt 1: Menü-Erweiterung für Dateiverlauf & URL-Verlauf (Kompaktes Kaskadierendes Menü / Flyout)

* **Status:** ✅ Erledigt (In `src/ui/player_menu_builder.py` als Flyout mit „Verlauf leeren“ integriert)
* **Beschreibung:**
  * Bisherige Umsetzung: Ein Klick auf *Dateiverlauf* bzw. *URL-Verlauf* öffnete jeweils einen großen, zentrierten Modaldialog über den gesamten Grid-Bereich.
  * Gewünschte Umsetzung: Statt eines blockierenden Vollbild-Dialogs soll sich direkt im Dropdown-Menü der Menüleiste eine kompakte Liste nach der Seite / kaskadierend ausklappen (wie z.B. bei VLC oder nativen Desktop-Menüs, vgl. `Screenshot (13).png`).
  * Einträge: Kompakte Liste der zuletzt verwendeten Dateien bzw. URLs mit direkter Klick-Aktion zum Öffnen im aktiven Player-Slot sowie einer Schaltfläche zum Löschen des Verlaufs am Ende der Liste.
* **Referenzen:**
  * `docs/img/Screenshot 2026-10-09 160153.png` (Dateiverlauf bisher)
  * `docs/img/Screenshot 2026-10-09 160225.png` (URL-Verlauf bisher)
  * `docs/img/Screenshot (13).png` (VLC Kaskadierendes Menü als Referenz)
* **Betroffene Dateien:**
  * `src/ui/player_render_mixin.py` (Menü-Erstellung)
  * `src/ui/player_dialogs_mixin.py` (Verlauf-Logik & Event-Handler)

---

### Punkt 2: Download-Menü Layout-Fixes & Bereinigung

* **Status:** ✅ Erledigt (Ellipsis-Kürzung und redundanter Haken beseitigt)
* **Beschreibung:**
  1. **Pfad ragt über Menübreite heraus:** Der Eintrag `Pfad: E:\Neuer Ordner (2)\...` sprengt die Menü-Breite des `Downloads`-Dropdowns unschön.
     * *Lösung:* Kürzung/Ellipsis mit vollem Pfad als Tooltip.
  2. **Doppelter Haken bei "Nachfragen":** Im Menüeintrag `Nachfragen` wurde sowohl `checked=True` als auch `icon=ft.Icons.CHECK` gesetzt.
     * *Lösung:* Redundantes Icon entfernen.
  3. **Nutzung & Sinn von "Nachfragen":**
     * Poppt nach jedem Download mit "*Behalten oder löschen?*" auf. Kann optional komplett entfernt oder vereinfacht werden.
* **Referenzen:**
  * `docs/img/Screenshot 2026-10-09 160250.png`
  * `docs/img/Screenshot 2026-10-09 161028.png`
* **Betroffene Dateien:**
  * `src/ui/player_render_mixin.py`
  * `src/player/player_download_mixin.py`

---

### Punkt 3: Download-Footer / Download-Leiste (Höhe, Historie & Integrationskonzept)

* **Status:** ✅ Erledigt (Auf 0px / 32px kompakt einklappbar via Shortcut D)
* **Beschreibung:**
  1. **Download-Leiste sehr hoch im ausgeklappten Zustand:**
     * Im ausgeklappten Zustand ohne aktive Downloads (`Keine aktiven Downloads.`) erzwingt `download_footer_min_height = 120px` viel leere Fläche nach unten.
     * *Lösung:* Dynamische, kompaktere Minimalhöhe oder automatische Anpassung an die tatsächliche Anzahl an Zeilen.
  2. **Warum ist "Behalten (37)" beim Neustart nicht leer?**
     * *Ursache:* PlayerGrid speichert beendete Downloads dauerhaft in der Datei `data/.download_history.json` (`load_completed_download_history()`), damit historische Downloads nach App-Neustarts nachvollziehbar bleiben.
     * *Option:* Einstellbar machen (z.B. flüchtig/nur für aktuelle Session oder beim Beenden leeren).
  3. **Generelle Notwendigkeit & alternative Integration:**
     * *Aktuell:* Feste untere Leiste mit Tabs ("Aktiv", "Behalten", "Gelöscht") + Header-Statistik.
     * *Alternativen:*
       * **A) Kompakte Statusbar:** Nur eine schlanke 24–26px Statuszeile unten mit Mini-Fortschritt und Button zum Öffnen eines separaten Download-Managers/Drawers.
       * **B) Downloads komplett im Menü/Sidebar:** Download-Übersicht als seitliche Drawer-Leiste oder Popup, wodurch das Video-Grid nach unten 100% Platz behält.
* **Referenzen:**
  * `docs/img/Screenshot 2026-10-09 160306.png`
* **Betroffene Dateien:**
  * `src/player/player_grid.py`
  * `src/player/player_settings_mixin.py`
  * `src/runtime/settings.py`
  * `src/ui/player_window_mixin.py`

---

### Punkt 4: Player Card Controls & Lautstärke-Slider (Kompaktes / Aufgeräumtes Overlay)

* **Status:** ✅ Erledigt (Slider auf 110px vergrößert, Zahnrad-Menü für Nebenaktionen integriert)
* **Beschreibung:**
  1. **Lautstärke-Slider zu klein / kaum Schiebebereich:**
     * Der Lautstärkeregler in den Player-Cards ist aktuell auf `width=70` beschränkt und fest sichtbar gequetscht.
     * *Verbesserung:* Deutlich breiterer Schiebebereich (z.B. 110–130px) oder flüssiges Einblenden/Erweitern bei Interaktion mit dem Lautstärke-Icon (Streaming-Player dient hier als exemplarisches Vorbild).
  2. **Rechte Steuerelemente überladen / müssen nicht permanent sichtbar sein:**
     * Buttons wie "1.0x (Speed)", "Fokus", "Zu Live", "Vollbild" stehen aktuell nebeneinander als Buttons und nehmen zu viel Platz weg.
     * *Verbesserung:*
       * Wichtige Direkt-Aktionen (z.B. Vollbild-Icon, Fokus-Icon) kompakt rechts anordnen.
       * Erweiterte Optionen (Geschwindigkeit, Live-Jump, etc.) hinter ein aufgeräumtes Menü-/Zahnrad-Icon bündeln (Streaming-Player/VLC-Style als exemplarisches Vorbild).
* **Referenzen:**
  * `docs/img/Screenshot 2026-10-09 160643.png` (Player-Controls bisher)
  * `docs/img/Screenshot 2026-10-09 161223.png` (Exemplarisches Popout/Menü-Beispiel)
* **Betroffene Dateien:**
  * `src/ui/player_render_mixin.py` (Player Card Overlays & Slider)

---

### Punkt 5: Vollbild vs. Fokus (Mehrwert, Bildschirm-Ausfüllung & Scroll-Problem)

* **Status:** ✅ Erledigt (Kinomodus blendet Header/Footer aus; 100% Displayfläche ohne Scrollbar)
* **Beschreibung:**
  1. **Kaum spürbarer Unterschied zwischen "Vollbild" und "Fokus":**
     * *Bisherige Umsetzung:*
       * `Fokus`: Schaltet Layout auf 1 Spalte (`set_cols(1)`), schiebt die Karte an Index 0 und scrollt nach oben. Menüleiste und Download-Leiste bleiben sichtbar.
       * `Vollbild`: Schaltet das OS-Fenster auf Vollbild und setzt ebenfalls `set_cols(1)`. Menüleiste und Download-Leiste blieben jedoch weiterhin sichtbar.
     * *Kritik:* Beide Modi machen im Grunde fast das Gleiche (1 Spalte) – echter Mehrwert fehlt.
  2. **Bildschirm wird bei Vollbild nicht ausgefüllt & Bedienelemente liegen außerhalb des Sichtfelds:**
     * *Ursache:* Durch das feste Seitenverhältnis (`child_aspect_ratio=16/9` im `GridView`) + darunterliegende Statuszeilen / Padding wird die Karte bei 1 Spalte so hoch (bzw. breit skaliert), dass sie die verfügbare Fensterhöhe überschreitet.
     * Dadurch entsteht eine vertikale Scrollbar (`Screenshot 2026-10-09 160809.png`), das Video füllt das Fenster nicht exakt aus und die unteren Kontroll-Overlays bzw. Fußzeilen sind erst nach dem Herunterscrollen sichtbar.
  3. **Lösungsansatz / Neukonzeption:**
     * **Echtes Vollbild (Theater-/Kinomodus bzw. echtes Player-Fullscreen):**
       * Bei Klick auf *Vollbild* wird der fokussierte Player als einzelner Vollbild-View gerendert (ohne Grid-Scrollbar, Header und Footer werden temporär ausgeblendet oder schweben transparent als Auto-Hide Overlay).
       * Das Video nutzt 100% der Bildschirmhöhe/Breite (Letterboxing) und alle Kontrollen sind direkt im Overlay sichtbar (kein Scrollen nötig).
     * **Fokus-Modus:**
       * Fokus bleibt der Grid-interne 1-Spalten-Modus oder kann bei Bedarf ganz mit dem neuen Vollbild verschmolzen / vereinfacht werden.
* **Referenzen:**
  * `docs/img/Screenshot 2026-10-09 160710.png` (Fokus-Modus)
  * `docs/img/Screenshot 2026-10-09 160729.png` (Vollbild-Modus mit Scrollbar oben)
  * `docs/img/Screenshot 2026-10-09 160809.png` (Vollbild-Modus nach Runterscrollen zur Kontrollleiste)
* **Betroffene Dateien:**
  * `src/ui/player_render_mixin.py` (`_toggle_window_fullscreen`, `_focus_slot`)
  * `src/player/player_grid.py` (`self.grid` und Container-Hierarchie)
  * `src/ui/player_window_mixin.py` (`_update_grid_height`)

---

### Punkt 6: Tempo-Änderung: Label am Player-Overlay aktualisiert sich nicht

* **Status:** ✅ Erledigt (Speed-Badge wird dynamisch bei Tempowechsel aktualisiert)
* **Beschreibung:**
  * *Problem:* Wird die Geschwindigkeit auf z.B. 2.0x erhöht, wird das Video zwar schneller abgespielt (`video.playback_rate = 2.0`) und oben rechts die Statusmeldung `Tempo 2.0x` angezeigt, aber der Button/Text im unteren Player-Overlay bleibt unverändert auf `1.0x v` stehen.
  * *Ursache:* Im `_set_player_speed()`-Handler wurde das Text-Control des Popup-Buttons (`speed_dropdown.content.content.value`) nicht auf den neuen Geschwindigkeitswert aktualisiert.
  * *Lösung:* Das Geschwindigkeits-Label auf der Karte dynamisch mit dem aktiven Tempo synchronisieren bzw. im neuen Zahnrad-Menü als aktiven Status anzeigen.
* **Referenzen:**
  * `docs/img/Screenshot 2026-10-09 160952.png` (Status oben rechts: 2.0x, Button unten bleibt auf 1.0x)
* **Betroffene Dateien:**
  * `src/ui/player_render_mixin.py` (`_set_player_speed`, `speed_dropdown`)

---

### Punkt 7: Tastatur-Shortcuts & Funktions-Übersicht (Hilfedialog & Menüeintrag)

* **Status:** ✅ Erledigt (Hilfedialog via Taste F1 / ? und Menüleisteneintrag integriert)
* **Beschreibung:**
  * Es fehlt ein übersichtlicher Hilfe-/Shortcut-Dialog in der App (z.B. im Menü oder per Taste `?` / `F1` aufrufbar), der dem Nutzer alle verfügbaren Tasten und Schnellfunktionen anzeigt.
  * Bisher sind Shortcuts nur im Quellcode bzw. teilweise in Tooltips hinterlegt.
* **Betroffene Dateien:**
  * `src/player/player_grid.py` (Tastatur-Handler)
  * `src/ui/player_render_mixin.py` (Menü Hilfe/Shortcuts)
  * `src/ui/player_dialogs_mixin.py` (Shortcut-Übersichts-Modal)

---

### Punkt 8: Drag & Drop (Dateien & Stream-URLs direkt ins Fenster ziehen)

* **Status:** ✅ Erledigt (Dateien & URLs können direkt ins Grid gezogen werden)
* **Beschreibung:**
  * Benutzer können Videodateien (z.B. `.mp4`, `.mkv`, `.ts`, `.m3u8`) aus dem Windows-Explorer oder markierten Text / URLs aus dem Browser direkt per Drag & Drop in das PlayerGrid-Fenster ziehen, um sofort die Wiedergabe zu starten.
  * Bei mehreren gezogenen Dateien werden diese automatisch auf mehrere Grid-Slots verteilt.
* **Betroffene Dateien:**
  * `src/ui/player_window_mixin.py` (Window Drag&Drop Event Handling)
  * `src/player/player_grid.py` (Drop-Listener & Ingestion)

---

## 💡 Erweiterte Feature-Ideen & Konzepte (Punkte 9 bis 29)

### Punkt 9: Single-Audio Modus ("Audio follows Hover / Focus")

* **Status:** ✅ Erledigt (In Audio-Settings & Settings-Store aktiv)
* **Beschreibung:**
  * Optionale Funktion: Es wird immer nur der Player-Slot mit Ton wiedergegeben, über dem die Maus aktuell schwebt (bzw. der zuletzt angeklickt wurde).
  * Verlässt die Maus den Slot oder wechselt auf einen anderen, muten alle anderen Slots sofort und der neue Slot wird entstummt. Verhindert Audio-Überlagerungen bei 4+ parallelen Streams.

### Punkt 10: Mausrad-Lautstärkeregelung & Key-Seek

* **Status:** ✅ Erledigt (Mausrad ±5% bei Hover; Key-Seek via Pfeiltasten & J/K/L)
* **Beschreibung:**
  * Schnelle Lautstärkeregelung pro Slot mit dem Mausrad direkt über dem Video (ohne Schieberegler treffen zu müssen).
  * Tastatur-Seek: Pfeiltasten `←` / `→` springen 5s vor/zurück im gehoverten Video (`J`/`K`/`L` YouTube-Style).

### Punkt 11: Drag & Drop Slot-Reordering im Grid

* **Beschreibung:**
  * Player-Karten innerhalb des Grids per Maus anfassen und die Reihenfolge tauschen (z.B. Lieblings-Stream schnell auf Slot 1 oben links schieben).

### Punkt 12: Grid-Presets / Multi-View Profile

* **Beschreibung:**
  * Speichern und schnelles Wiederherstellen ganzer Grid-Setups (z.B. Preset *"Dota 4-POV"*, *"Top 3 Cams"*, *"Local File Review"*).
  * Ermöglicht 1-Klick-Wiederaufnahme von Multiview-Sessions.

### Punkt 13: Picture-in-Picture (Always on Top / Mini-Player)

* **Beschreibung:**
  * Ein Stream kann als eigenständiges, kompaktes, schwebendes Fenster (`Always on Top`) losgelöst werden, das über anderen Programmen sichtbar bleibt.

### Punkt 15: Auto-Record bei Online-Status von Favoriten

* **Beschreibung:**
  * Hintergrund-Dienst/Überwachung: Sobald ein favorisierter Streamer/Raum online geht, startet PlayerGrid im Hintergrund automatisch die Aufnahme, ohne dass der Player vorher manuell geöffnet sein muss.

### Punkt 16: Roomcards Schnellfilter, Tag-Suche & 1-Klick-Slot-Injektion

* **Status:** 🟡 In Nachbesserung (Grundgerüst live, 4 Mängel in Behebung gemäß Feedback 2026-10-15)
* **Beschreibung:**
  * In der Roomcards-Übersicht gezielt nach Plattform, Tags, Sprache und Auflösung filtern.
  * Schaltfläche *"In Slot X abspielen"*, um Streams direkt per Mausklick in das gewünschte Grid-Feld zu laden.
  * Live-Hover-Preview (Video-Vorschau oder regelmäßige Snapshot-Aktualisierung).

---

#### 🔍 Eingehende Untersuchung & Befunde zu Punkten 1–3 (Web-UI Feedback 2026-10-15)

1. **Punkt 1: Anzeige > 90 Cards & Paging-Abbruch beim Scrollen nach unten**
   * *Ist-Zustand & Fehlerursache:*
     * Die Chaturbate-API liefert pro HTTP-Request hart begrenzt maximal **90 Rooms** pro Seite (`limit=90`).
     * In `src/roomcards/roomlist_client.py` rief `fetch_rooms()` die Funktion `fetch_all_roomlist_results` fest mit `max_pages=1` auf. Wenn der Nutzer im Frontend `180` oder `360` auswählte, forderte das Frontend `limit=180` an, das Backend lieferte aber nach Seite 1 nur ca. 86–90 Räume zurück.
     * In `web_api.py` wurde `"has_more": len(rooms) >= limit` berechnet. Da `len(rooms)` (z.B. 88) kleiner als `limit` (180) war, setzte das Backend fälschlicherweise `has_more = False`.
     * In `app.js` brach der `IntersectionObserver` daraufhin sofort ab: Kein automatisches Nachladen weiterer Seiten beim Scrollen nach unten!
   * *Soll-Konzept & Lösung:*
     * Das Dropdown „Anzeige“ definiert das **maximale Gesamtkontingent** (`maxQuota`: 30, 60, 90, 180, 360, oder 0 für „alle“/unbegrenzt).
     * Der Abruf erfolgt **nicht blockierend auf einmal**, sondern **schrittweise beim Scrollen nach unten**:
       * Initialer Abruf lädt Chunk 1: Seite 1 (1–90 Rooms).
       * Scrollt der Nutzer an das Seitenende (`scroll-sentinel`), fordert der `IntersectionObserver` automatisch Seite 2 an (91–180 Rooms) und hängt sie nahtlos an das Grid an.
       * Dies wird fortgesetzt, solange die Gesamtzahl der geladenen Räume kleiner als das gewählte Kontingent ist (`totalLoaded < maxQuota`) und die API noch Ergebnisse liefert.
       * Statuszeile aktualisiert sich synchron (z.B. *"90 Rooms geladen"*, nach Scrollen *"180 Rooms geladen"*).

2. **Punkt 2: Lokale Suche vs. Globale Plattform-Suche über alle Räume**
   * *Ist-Zustand & Fehlerursache:*
     * In `app.js` war die Funktion `filterRoomsLocally()` an das `input`-Event des Suchfelds gekoppelt. Sie filterte ausschließlich das im Browser-Arbeitsspeicher befindliche Array `allRooms` (also nur die aktuell 90 sichtbaren Kacheln).
     * Räume, die nicht in den ersten 90 Ergebnissen enthalten waren, konnten so über das Suchfeld niemals gefunden werden. Dies führte zu der berechtigten Kritik des Nutzers, dass die Suche nicht über die gesamte Plattform läuft.
   * *Soll-Konzept & Lösung:*
     * `filterRoomsLocally()` wird **vollständig entfernt**.
     * Jede Texteingabe im Suchfeld und jede Auswahl eines Tags triggert nach einem 300ms Debounce einen **echten globalen Backend-Request**: `GET /api/rooms?keywords=...&page=1`.
     * Das Backend (`RoomlistClient`) übergibt `keywords` direkt an die Chaturbate-API (`ParsedRoomlistURL.filters.keywords`), welche die weltweite Gesamtdatenbank aller aktiven Räume durchsucht.
     * Während des Tippens/Suchens zeigt der animierte `#search-spinner` an, dass eine globale Live-Abfrage läuft.
     * Die Ergebnisliste wird auf Seite 1 zurückgesetzt und kann wie gewohnt nach unten endlos gescrollt werden.

3. **Punkt 3: Redundante / doppelte Zuschauerzahl**
   * *Ist-Zustand & Fehlerursache:*
     * In `src/roomcards/web/static/app.js` (`createRoomcard()`) wurde die Zuschauerzahl an zwei unterschiedlichen Stellen im DOM erzeugt:
       1. Als schwebendes Badge oben rechts auf dem Thumbnail (`.roomcard-viewers`, Zeilen 887–892).
       2. In der darunterliegenden Metazeile (`.roomcard-meta`, Zeile 911) über `metaParts.push(viewers.toLocaleString('de-DE') + ' Z.')`.
     * Dadurch stand z.B. oben auf dem Bild "27" und direkt darunter "27 Z. · America".
   * *Soll-Konzept & Lösung:*
     * Der Eintrag `metaParts.push(viewers.toLocaleString('de-DE') + ' Z.')` wird aus `metaDiv` ersatzlos gestrichen.
     * Die Zuschauerzahl verbleibt sauber und aufgeräumt ausschließlich im schwebenden Badge auf dem Vorschaubild.

4. **Punkt 4: Qualität & Ethnie-Filterung**
   * *Qualität:* Reduzierung der Optionen im Dropdown strikt auf **„Alle“** und **„1080p+“** (gemäß `FA-PL-12c`). Die verwirrende Unterscheidung zwischen "Full HD+" und "HD 720p+" entfällt.
   * *Ethnie:* Das Dropdown „Ethnie“ (Asian, Ebony, Latina, White) steuert die Herkunft/Region. Die redundanten Tag-Chips (`#latina`, `#asian`, `#ebony`, `#white`) werden aus der oberen Tag-Schnellauswahlleiste entfernt, um Redundanzen zu vermeiden.
   * Registrierung von `change`-Event-Listenern auf beiden Dropdowns für sofortige Filteranwendung.

---

#### 💡 Ganzheitliche Einschätzung & Empfehlungen zur Verbesserung der Web-UI

Basierend auf der Code-Analyse von `app.js`, `style.css` und `web_api.py` ergeben sich folgende architekturelle Empfehlungen zur signifikanten Steigerung von Performance, Usability und Stabilität:

1. **Performance & DOM-Entlastung bei großen Ansichten (180, 360, alle):**
   * *Problem:* Werden 360 oder mehr Räume geladen, befinden sich über 3.000 DOM-Elemente und hunderte `<img>`- bzw. `<video>`-Nodes im Dokument. Dies kann auf schwächeren Systemen zu Rucklern beim Scrollen führen.
   * *Empfehlung:*
     * Natives `loading="lazy"` für alle Thumbnail-Bilder (`img.setAttribute('loading', 'lazy')`).
     * Automatisches Entladen von Vorschau-Videos (`video.src = ''; video.load()`) sobald der Mauszeiger die Karte verlässt, um Video-Decoder-Hardwareinstanzen sofort freizugeben.
     * Bild-Cache mit robustem SVG-Fallback ohne Flackern bei Ladefehlern.

2. **UX & Filter-Transparenz (Active-Filter Badges):**
   * *Problem:* Aktuell ist nicht sofort ersichtlich, welche Filterkombination (Suchbegriff + Tag + Ethnie + Qualität) aktiv ist, wenn der Nutzer bereits nach unten gescrollt hat.
   * *Empfehlung:* Eine kompakte Leiste mit *aktiven Filter-Pills* direkt über dem Grid mit 1-Klick-Löschen (`[Tag: teen ×] [Ethnie: Asian ×] [Qualität: 1080p+ ×] [Alle Filter zurücksetzen]`).

3. **Netzwerk-Resilienz & Chaturbate Rate-Limiting:**
   * *Problem:* Häufiges schnelles Scrollen oder Tippen kann zu temporären HTTP 429 (Too Many Requests) von Chaturbate führen.
   * *Empfehlung:*
     * Request-Drosselung (Mindestabstand 350ms zwischen Page-Fetches).
     * Im Fehlerfall nicht den Bildschirm leeren, sondern den letzten erfolgreichen Stand beibehalten und ein dezentes Warning-Banner anzeigen (*"Verbindungsengpass zu Chaturbate – zwischengespeicherte Räume werden angezeigt"*).

4. **Hover-Delay für Video-Previews (Verhinderung von Traffic-Spikes):**
   * *Problem:* Fährt der Nutzer mit der Maus schnell über das Grid, feuern 10–20 Video-Streams innerhalb einer Sekunde los.
   * *Empfehlung:* Ein Intentional-Hover-Delay von **250–300 ms** via `setTimeout` einführen: Erst wenn die Maus wirklich 300ms auf der Karte verweilt, startet der HLS-Preview-Stream.

5. **Scroll-Positions-Erhalt bei Interaktionen:**
   * Beim Hinzufügen zu Favoriten oder beim Starten eines Streams in einem Slot darf das Grid nicht nach oben springen oder den Fokus verlieren.

### Punkt 17: Multi-Stream Sync (Gleichzeitiger Playback-Sync)

* **Beschreibung:**
  * Ein "Sync Playback"-Button oder Shortcut (`S`), der alle laufenden Videos auf dieselbe relative Position oder denselben Zeitstempel setzt und simultan abspielt (für Multi-POV Vergleiche).

### Punkt 18: Screenshot / Snapshot-Funktion pro Slot (Entfernt)

* **Status:** ❌ Entfernt (Wird nicht benötigt)

### Punkt 19: A/B-Loop (Endlosschleife für Szenen)

* **Beschreibung:**
  * Marker `[A]` (Start) und `[B]` (Ende) setzen, um einen bestimmten Videoabschnitt in Dauerschleife wiederzugeben.

### Punkt 20: Intelligenter Auto-Reconnect bei Stream-Abbrüchen & Download-Fortsetzung

* **Status:** 🟡 Integriert (Logik aktiv, Freeze-Entkopplung für Downloads & Playback in Paket 8)
* **Verhalten bei kurzen Stream-Unterbrechungen (Playback & Download):**
  * **Wird der Download abgebrochen oder fortgesetzt?**
    * Ein aktiver Download wird bei einer kurzen Unterbrechung **nicht abgebrochen**!
    * Der Download-Job wechselt automatisch in den Zustand `state = "reconnecting"`.
    * Im Download-Footer und der Statusleiste erscheint: *„Stream unterbrochen – Auto-Reconnect (1/3) in 5s...“*.
  * **Gestaffelte Reconnect-Stufen:**
    * Das System führt bis zu **3 automatische Wiederverbindungsversuche** mit gestaffelten Wartezeiten durch:
      * Versuch 1: nach **5 Sekunden**
      * Versuch 2: nach **10 Sekunden**
      * Versuch 3: nach **20 Sekunden** (Gesamte Karenzzeit ca. 35–40 Sekunden).
  * **Nahtlose Fortsetzung der Datei (Append-Modus):**
    * Sobald der Streamer wieder online ist oder die Verbindung steht, wird die Live-URL neu aufgelöst und der Download startet direkt in dieselbe bestehende Zieldatei weiter (kein Überschreiben, kein Datenverlust des bereits aufgenommenen Teils).
  * **Endgültiger Abbruch:**
    * Erst wenn alle 3 Versuche erfolglos bleiben (Streamer dauerhaft offline), wechselt der Job in `"stopped"` bzw. `"error"`. Danach greift die Einstellung („Nachfragen“ oder Behalten).
  * **Freeze-Schutz (Paket 8):**
    * Während des Reconnects wird der Playback-Resolver asynchron mit 8s Timeout gekapselt, damit ein abgerissener Download oder Player die Flet-GUI zu keinem Zeitpunkt einfrieren lässt.

### Punkt 21: Auto-Mute bei Offline-Streams

* **Beschreibung:**
  * Geht ein Stream offline, wird der Audioslot automatisch stummgeschaltet und ein Standby-Overlay angezeigt.

### Punkt 22: Proxy- & VPN-Integration

* **Beschreibung:**
  * Möglichkeit, in den Einstellungen oder pro Slot einen HTTP/SOCKS5-Proxy zu hinterlegen (für geo-blockierte Streams).

### Punkt 23: Live-Stream Metriken & Stream-Info Overlay

* **Beschreibung:**
  * Zuschaltbares Info-Overlay (Taste `I` oder Zahnrad): FPS, Bitrate, Auflösung, Buffer-Health (Drop-Frames) und Lautstärke-Pegel (LUFS).

### Punkt 24: Audio-Visualizer / Mini-Pegelanzeige

* **Beschreibung:**
  * Dezenter LED-Balken (grün/gelb/rot) am Lautstärkeregler jedes Players, der sofort visualisiert, welcher Stream gerade Ton ausgibt.

### Punkt 25: Auto-Organize & Tagging für Aufnahmen

* **Beschreibung:**
  * Regelbasierte Ordnerstruktur für beendete Downloads (z.B. `Downloads/{Plattform}/{Model}/{Datum}_{Uhrzeit}.mp4`).

### Punkt 26: Integrierter Mini-Video-Trimmer / Clip-Cutter

* **Beschreibung:**
  * Start- und Endzeitpunkt auf der Zeitleiste markieren und mit 1 Klick via `ffmpeg stream-copy` in 1 Sekunde einen fertigen Videoschnipsel ohne Neukodierung exportieren.

### Punkt 27: Speicherplatz-Warnung & Auto-Disk-Guard

* **Beschreibung:**
  * Warnung bei unter 10 GB freiem Festplattenspeicher; optional automatisches Pausieren neuer Aufnahmen zum Schutz vor vollen Festplatten.

### Punkt 28: Theme-Auswahl (Dark, AMOLED Black, Slate Blue, Custom Accents)

* **Beschreibung:**
  * Individuelle Farbschemata inkl. Pure-Black (OLED)-Modus für maximalen Kontrast und Akzentfarben (Twitch-Lila, Emerald, Cyan).

### Punkt 29: Kompakter Minimal-Player Modus (Zen-Mode / Video-Wall / Randlose Kacheln)

* **Status:** ✅ Erledigt (Integriert in `player_render_mixin.py`)
* **Beschreibung:**
  * Kachel-Padding auf 0 gesetzt, störende Text-Columns unter dem Video entfernt und 16:9 Aspect-Ratio fixiert: Das Video schließt direkt und nahtlos am Rand an (perfekte Video-Wall).

---

## 🛠️ System- & Code-Architektur Verbesserungen (Punkte 30 bis 48)

### Punkt 30: Lautstärke-Booster (> 100% bis 200%)

* **Beschreibung:**
  * Optionale Software-Verstärkung bis zu 200% (wie im VLC Player) für sehr leise abgemischte Web-Streams oder historische Aufnahmen.

### Punkt 31: Per-Player Equalizer / Sprachverstärker

* **Beschreibung:**
  * Einfacher Toggle "Sprachmodus" (Bass-Absenkung, Mitten-Boost), um Stimmen in verrauschten Streams klarer verständlich zu machen.

### Punkt 32: Intelligenter Grid-Schlafmodus (Low-Power Background Mode)

* **Beschreibung:**
  * Wenn das PlayerGrid-Fenster minimiert oder verdeckt ist: Reduzierung der Video-Framerate / Dekodierlast der UI auf 1 FPS im Hintergrund (Aufnahmen laufen mit voller Rate weiter), spart massiv GPU/CPU-Strom und Lüftergeräusche.

### Punkt 33: Memory-Leak Guard & Cache-Cleaner

* **Beschreibung:**
  * Automatisches Aufräumen von temporären HLS-Segment-Caches im Temp-Ordner (`AppData/Local/Temp` bzw. `.mouflon_cache`), wenn Sessions beendet werden, damit die SSD nicht unbemerkt vollgeschrieben wird.

### Punkt 34: Stream-Gesundheitsanzeige & Auto-Fallback

* **Beschreibung:**
  * Kleine farbige LED pro Slot: Grün = Stabil (0 Drop-Frames), Gelb = Pufferung/Niedrige Bitrate, Rot = Stream abgerissen mit Reconnect-Countdown.

### Punkt 35: Plattform-Parser Auto-Updater / Dynamic Engine

* **Beschreibung:**
  * Wenn Plattformen ihre Token-Struktur oder XOR-Keys ändern, kann PlayerGrid aktualisierte Resolver-Regeln und Key-Dateien (`stripchat_mouflon_keys.json`) automatisch im Hintergrund abrufen, ohne dass die gesamte App neu kompiliert werden muss.

### Punkt 36: Automatische Dateigrößen- & Zeit-Limits für Aufnahmen

* **Beschreibung:**
  * Aufnahme stoppt automatisch nach Erreichen einer bestimmten Dauer (z.B. nach 60 Minuten) oder Dateigröße (z.B. max. 4 GB), oder splittet die Aufnahme automatisch in handliche Kapitel.

### Punkt 37: Duplikaterkennung & Namenskonflikt-Prävention

* **Beschreibung:**
  * Beim Download mit gleichem Namen automatisch intelligente Zähler anhängen (`Stream_01.mp4`, `Stream_02.mp4`) statt Dateien versehentlich zu überschreiben.

### Punkt 38: 1-Klick Ordner-/Explorer-Button direkt am fertigen Download-Item

* **Beschreibung:**
  * Neben jedem fertigen Download in der Liste ein kleines Explorer-Icon `Ordner anzeigen`, das genau diese Datei im Windows Explorer markiert öffnet (`explorer /select, "path"`).

### Punkt 39: Multi-Monitor Grid-Detachment / Video-Wall Modus

* **Beschreibung:**
  * Slots können per Rechtsklick auf beliebige verbundene Bildschirme verschoben werden (z.B. Monitor 1 = Grid mit 4 Streams, Monitor 2 = Hauptstream im Vollbild).

### Punkt 40: Asymmetrisches Grid-Layout (1 Großer Master-Player + 3-4 kleine Thumbnails)

* **Beschreibung:**
  * Neben gleichmäßigen Raster-Spalten auch ein "Master-POV"-Layout: Links 1 großer Hauptstream, rechts daneben 3 kleine Neben-Streams. Klick auf einen kleinen Stream tauscht ihn sofort in den großen Slot.

### Punkt 41: Integrierter Log-Viewer & Fehler-Melder in der UI

* **Beschreibung:**
  * Ein sauberer "Protokoll / Logs"-Reiter im Einstellungsfenster mit Filter (Nur Fehler / Downloads / Stream-Events) und 1-Klick-Button "Log in Zwischenablage kopieren".

### Punkt 42: Visuelle Toast-Benachrichtigungen statt starrer Statuszeile

* **Beschreibung:**
  * Wichtige Ereignisse (z.B. "Download fertig: xyz.mp4", "Aufnahme gespeichert") poppen als dezente Flet-Snackbars/Toasts kurz auf, anstatt die statische Statuszeile im Header zu überfrachten.

### Punkt 43: Entflechtung der God-Mixins (`player_render_mixin.py` & `player_download_mixin.py`)

* **Status:** 🟡 In Bearbeitung
* **Ist-Zustand & Nächste Schritte:**
  * `src/ui/player_menu_builder.py` ist erstellt und aktiv in `PlayerRenderMixin` eingebunden (Menü-Tests grün).
  * `src/ui/player_card_controls.py` ist vorbereitet und muss mit dem neuen, randlosen 16:9-Layout synchronisiert werden.
  * Monolithische `_build_player_card`-Methode in `player_render_mixin.py` wird an `player_card_controls.py` delegiert, Alt-Kommentare werden bereinigt.

### Punkt 44: Bereinigung stummer `except Exception: pass`-Blöcke

* **Status:** ✅ Erledigt (Paket 8.5)
* **Beschreibung:**
  * Über 100 generische `except Exception: pass` Stellen durch strukturiertes `logger.warning(...)` ersetzt, um versteckte Laufzeitfehler sofort diagnostizierbar zu machen.

### Punkt 45: Striktes Typing für Player-State & Download-Jobs (`TypedDict` / `dataclass`)

* **Status:** ✅ Erledigt (Paket 8.5)
* **Beschreibung:**
  * Ersetzung von rohen `dict[str, Any]` durch typisierte Schemata (`PlayerEntryDict`, `DownloadJobDict` in `src/runtime/types.py`), um Tippfehler bei Keys bereits beim Editieren zu verhindern.

### Punkt 46: Vereinheitlichung von UI-Tasks, Flet-UI-Schutz & Beseitigung von GUI-Freezes

* **Status:** ✅ Erledigt (Paket 8.3)
* **Beschreibung:**
  * Asynchroner HLS-Download mit nicht-blockierendem `subprocess.Popen` statt einfrierendem `subprocess.run()`.
  * Maximal ein UI-Event pro Sekunde verhindert GUI-Freezes bei intensiven FFmpeg-Meldungen.
  * Headless-Wrapper `download_master_playlist` stellt Abwärtskompatibilität für CLI & Tests sicher.
  * Asynchroner Reload & Reconnect mit ephemerer Master-Playlist Neuauflösung via `page.run_task` und Semaphore(2).
  * Subprozess-Timeouts (8s) für `yt-dlp` Probes in `room_playback.py`.
  * Non-blocking Download-Stop und URL-Ingestion.

---

#### 🚨 Eingehende Ursachenanalyse: Warum PlayerGrid einfriert / nicht mehr reagiert

Beim Klick auf *"Neu laden"*, *"Neu verbinden"* oder bei automatischen Reconnect- und Fortsetzen-Zyklen friert PlayerGrid ein und wird von Windows mit `(Keine Rückmeldung)` markiert. Eine lückenlose Code-Auditierung über alle Mixins und Playback-Module hat **8 konkrete Ursachen** identifiziert:

1. **Synchrones Setzen von `video.playlist = [...]` auf dem Flet-UI-Thread (`player_render_mixin.py` Zeile 445):**
   * *Diagnose:* Klickt der Nutzer im Kartenmenü auf *"Neu laden"*, führt `_reload_player_source(entry_id)` direkt auf dem Flet-Main-Loop `video.playlist = [fv.VideoMedia(entry["src"])]` aus.
   * `flet_video` leitet dies per Flutter-MethodChannel / FFI an die native libmpv weiter. Ist der Stream abgerissen oder der Ziel-Socket tot/laggy, blockiert libmpv synchron im C-Thread bzw. Flutter-Event-Loop.
   * Da unmittelbar im Anschluss `self.page.update()` aufgerufen wird, blockiert die Flet-WebSocket-Bridge -> **Die gesamte Benutzeroberfläche friert ein.**

2. **Verwendung abgelaufener, ephemerer HLS-Master-URLs beim Reload (`_reload_player_source`):**
   * *Diagnose:* Bei Live-Plattformen (Chaturbate, Stripchat) ist `entry["src"]` keine statische URL, sondern ein kurzlebiges Edge-HLS-Manifest mit Token. Bricht ein Stream ab, ist dieser Token ungültig.
   * `_reload_player_source()` versuchte jedoch, genau diese tote URL erneut in den Player zu laden, anstatt die Quelle über `original_src` (die Raum-URL) neu zu resolven. libmpv versucht endlos, Segmente von einer toten/abgelaufenen URL abzurufen und blockiert den Demuxer.

3. **Nicht-threadsichere UI-Modifikationen aus Hintergrund-Threads (`player_render_mixin.py` Zeile 495):**
   * *Diagnose:* `_reconnect_player_source()` startete einen rohen Python-`threading.Thread(_do_reconnect)`. Am Ende führte dieser Thread direkt `video.playlist = [fv.VideoMedia(fresh_src)]` und `self.page.update()` aus.
   * In Flet darf `page.update()` **niemals** aus einem beliebigen Hintergrund-Thread ohne `page.run_task` oder Thread-Synchronisation aufgerufen werden. Dies führt zu Race-Conditions im internen WebSocket-Writer, Paketverlusten oder Deadlocks im Asyncio-Event-Loop.

4. **Fehlende Subprozess-Timeouts bei `yt-dlp` Probes (`src/player/room_playback.py` Zeilen 62 & 80):**
   * *Diagnose:* `_run_yt_dlp_url_probe` und `_run_website_playback_probe` führen `subprocess.run(["yt-dlp", "-g", ...])` **ohne jeden `timeout`-Parameter** aus!
   * Gerät yt-dlp an Cloudflare-Turnstile, DNS-Hänger oder verbindungslos offene TCP-Sockets, blockiert der Python-Prozess unbegrenzt. Wenn dies über `asyncio.to_thread` läuft, werden sämtliche Worker-Threads des Asyncio-Pools blockiert.

5. **Unbefristete Coroutinen-Aufrufe an `video.play()`, `video.seek()` und `video.get_duration()`:**
   * *Diagnose:* In `_jump_to_live_player()` (`player_render_mixin.py` Zeilen 703, 711, 717) werden `await video.get_duration()`, `await video.seek(...)` und `await video.play()` ohne Timeout abgewartet. Befindet sich der Player in einem undefinierten/abgestürzten Zustand, kehren diese Futures niemals zurück und blockieren den aufrufenden Task für immer.

6. **Hyperaktives Neuladen bei wachsenden Aufnahmedateien (`player_sources_mixin.py` Zeile 328):**
   * *Diagnose:* In der periodischen Schleife (`_refresh_growing_file_players`) wurde geprüft, ob die Datei um `>= 2048 Bytes` gewachsen ist. War dies der Fall, wurde `video.playlist = [fv.VideoMedia(file_uri)]` aufgerufen.
   * Bei laufender Aufnahme wächst die Datei permanent. Die Playlist alle 2 Sekunden neu zuzuweisen, zwingt libmpv zu permanenten Demuxer-Resets, Audio-Aussetzern und Pufferüberläufen bis hin zum Deadlock.

7. **Massen-Reconnects und Thread-Starvation bei Verbindungsstörungen:**
   * *Diagnose:* Brechen bei 4 bis 9 aktiven Kacheln die Streams ab (z.B. Router-Reconnect), starten alle Kacheln gleichzeitig automatische Reconnect-Zyklen. Bis zu 9 parallele `yt-dlp`- und Netzwerk-Probes überlasten CPU, Festplatte und Netzwerk, wodurch die Reaktionszeit der Flet-GUI auf Tastatur und Maus gegen unendlich geht.

8. **Kaskadierende `page.update()`-Kaskaden über mehrere Mixins:**
   * *Diagnose:* Innerhalb eines einzigen Timer-Intervalls (500ms–1s) feuern `player_sources_mixin`, `player_state_mixin` und `player_download_mixin` mehrfach unkoordiniert `self.page.update()`. Dies flutet die WebSocket-Pipe mit UI-Diffs und lässt die GUI stocken.

9. **Synchroner UI-Mainthread-Block bei „Alle Downloads stoppen“ (`src/ui/player_window_mixin.py` Zeile 414):**
   * *Diagnose:* Klickt der Nutzer im Menü auf *„Alle Downloads stoppen“*, ruft `player_download_mixin.py` synchron `_stop_running_downloads()` auf. Zeile 414 führt für jeden aktiven Download `self._terminate_process_tree(job["process"])` synchron auf dem Flet-UI-Thread aus.
   * Da `_terminate_process_tree` pro Prozess eine 1,0s-Grace-Period (`time.sleep`) abwartet und danach synchron `subprocess.run(["taskkill", ...])` ausführt, friert die Benutzeroberfläche bei 4 Downloads für 4+ Sekunden komplett ein.

10. **Synchrone Netzwerk-I/O und `yt-dlp`-Prozesse in `add_sources()` (`src/player/player_sources_mixin.py` Zeile 345):**
    * *Diagnose:* Beim Hinzufügen von Links (Dialog „Link hinzufügen“, „Mehrere Links“, Drag & Drop) ruft `add_sources()` im UI-Eventhandler-Thread synchron `resolve_room_playback_source()`, `resolve_stripchat_room_source()` oder `resolve_website_playback_source()` auf.
    * Diese Resolver führen synchrone `urlopen()`-Aufrufe (mit Timeouts bis zu 15 s) und `subprocess.run(["yt-dlp", ...])` aus. Bei langsamen Verbindungen oder mehreren Links friert der Flet-Mainloop komplett ein.

11. **Synchroner Master-Playlist HTTP-Request in `_resolve_playback_source()` (`player_sources_mixin.py` Zeile 193):**
    * *Diagnose:* `_resolve_hls_master_playlist()` führt für jede HLS-Quelle einen synchronen `urlopen(..., timeout=2.5)` im Mainthread aus.

12. **Künstliche 3-Sekunden-Gedenksekunde beim Stream-Start (`player_sources_mixin.py` Zeile 293):**
    * *Diagnose:* `_refresh_growing_file_players()` wartet künstlich `if time.time() - entry_created > 3.0:`, bevor es auf Direct Network Playback schaltet, um auf einen eventuell startenden Download-Job zu warten. Ohne aktiven Download wirkt der Slot für genau 3 Sekunden wie eingefroren.

13. **Synchrone SSD/HDD-Dateisystem-Abfragen im Sekundentakt (`player_download_mixin.py` Zeile 173):**
    * *Diagnose:* In `_download_refresh_loop` werden sekündlich bis zu 3 JSON-Dateien synchron von der Festplatte gelesen (`_consume_pending_player_links`, `_consume_pending_download_requests`, `_consume_pending_roomcards_web_request`), obwohl Web-UI und Player im selben Prozess laufen.

---

#### 🛠️ Geplante Architektur-Fixes zur vollständigen Freeze-Beseitigung

1. **Asynchroner Reload-Task mit Re-Resolution (`AP-8.3a`):**
   * `_reload_player_source(entry_id)` und `_reconnect_player_source(entry_id)` werden vereinheitlicht und vollständig entkoppelt:
     1. Player-Zustand sofort defensiv auf *"Verbinde neu..."* setzen (`stream_status["state"] = "checking"`).
     2. Video-Pipeline sauber leeren (`video.playlist = []`).
     3. Auflösung der Live-URL im Hintergrund (`asyncio.to_thread` mit maximal 8 Sekunden Timeout).
     4. Bei Erfolg: Zuweisung der neuen Playlist und Playback-Start ausschließlich über `page.run_task` im Flet-UI-Kontext.
     5. Bei Misserfolg: Fehlermeldung in den Slot-Details, aber **kein GUI-Freeze**!

2. **Flet-Thread-Sicherheit via `page.run_task` (`AP-8.3b`):**
   * Sämtliche UI-Modifikationen aus Hintergrund-Threads werden strikt über `self.page.run_task(...)` an den Flet-Loop übergeben. Kein direkter Zugriff auf `self.page.update()` aus OS-Threads!

3. **Striktes Timeout für alle externen Tools & Probes (`AP-8.3c`):**
   * Härtung von `_run_yt_dlp_url_probe` und `_run_website_playback_probe` in `src/player/room_playback.py` durch explizites `timeout=8.0`. Tritt ein Timeout auf, bricht der Subprozess kontrolliert ab.

4. **Timeout-Schutz für alle Player-Befehle (`AP-8.3d`):**
   * Alle Aufrufe von `video.play()`, `video.pause()`, `video.seek()` und `video.get_duration()` werden über `_safe_video_play` / `_safe_video_seek` mit `asyncio.wait_for(..., timeout=2.0)` gekapselt.

5. **Entstörung von `_refresh_growing_file_players` & Stream Lifecycle (`AP-8.3e`):**
   * *Phase 1 (Stream-Freeze-Schutz):* Live-Netzwerkstreams (`http://`, `https://`) bleiben dauerhaft auf ihrer Remote-URL und werden bei aktiver Aufnahme nicht mehr auf unvollständige lokale `.part.mkv`-Dateien umgebogen (Schutz vor 2–3s Demuxer-EOF-Freeze).
   * *Phase 2 (O(1)-Mapping & I/O-Drosselung):* Direkte $O(1)$-Verknüpfung `active_download_id` ↔ `entry_id` und Fast-Exit bei Dateiprüfungen; periodische Schleife wird übersprungen, wenn keine aktiven Downloads/Live-Cache-Kacheln existieren.
   * *Phase 3 (Asynchrones Duration-Monitoring):* Beim Abspielen wachsender Aufnahmen wird `video.playlist` niemals neu zugewiesen; stattdessen aktualisiert `_monitor_growing_duration` alle 2s dynamisch die UI-Zeitleiste (`player_state["duration_ms"]`) via ffprobe/mpv.

6. **Concurrency-Limiter für Reconnects (`AP-8.3f`):**
   * Einführung einer Semaphore (`asyncio.Semaphore(2)`), sodass maximal 2 Stream-Resolutions gleichzeitig laufen und das Gesamtsystem flüssig bleibt.

7. **Entkopplung von `_stop_running_downloads` (`AP-8.3g`):**
   * `_terminate_process_tree` in `_stop_running_downloads` wird vollständig in einen Daemon-Thread / `asyncio.to_thread` ausgelagert. Das Stoppen aller Downloads blockiert die GUI zu keinem Zeitpunkt mehr.

8. **Asynchrone URL-Resolution in `add_sources()` (`AP-8.3h`):**
   * URL-Resolution und HLS-Playlist-Inspektion werden vor dem Hinzufügen der Kachel in einen asynchronen Worker (`page.run_task`) ausgelagert. UI zeigt sofort „Lade Stream …“ ohne Einfrieren.

9. **Beseitigung der 3s-Kachel-Gedenksekunde (`AP-8.3i`):**
   * Sofortige Zuweisung von `video.playlist = [fv.VideoMedia(src)]` beim Slot-Start ohne künstlichen 3.0s-Timer, wenn kein DVR-/Handoff-Job aktiv ist.

10. **Geordneter Mouflon-Proxy Shutdown (`AP-8.3j`):**
    * Aufruf von `stop_all_mouflon_proxies()` in `_finish_closing_window`, um lokale HTTP-Proxy-Server-Threads sauber zu beenden.

### Punkt 47: Beseitigung ungenutzter Legacy-Stubs, toter Pfade & Duplikate

* **Status:** ✅ Erledigt (Paket 8.4)
* **Konkrete Funde aus Code-Abgleich:**
  1. **Vollständig verwaiste Module (0 Aufrufer in `src/` und `tests/`):**
     * `src/roomcards/browser_fetch.py` (426 Zeilen) & `src/roomcards/browser_settings.py` (158 Zeilen): Relikte des alten Flet-Roomcards-Browsers; sicher per `git mv` nach `alt/unused_src_20261015/roomcards/` archiviert.
     * `src/ui/player_card_controls.py` (849 Zeilen): Nicht eingebundenes Steuerelemente-Modul; sicher nach `alt/unused_src_20261015/ui/` archiviert.
     * `src/runtime/types.py`: Typisierungs-Schemata (`PlayerEntryDict`, `DownloadJobDict`) aktiviert.
     * `src/runtime/dvr_handoff.py` (157 Zeilen): Bleibt als geprüftes Reserve-Modul mit aktiven Tests erhalten.
  2. **1:1 Code-Duplikate:**
     * `entry_room_key` und `download_job_room_key` in `src/player/room_playback.py` entfernt (Kanonische Version liegt in `src/player/room_keys.py`).
     * `_load_playlist_text` in `download_strategy.py` und `hls_download.py` konsolidiert.
     * `run_cmd_capture` in `src/runtime/dl_cb.py` entfernt (abgelöst durch `run_cmd_capture_no_fail`).
  3. **Verwaistes Volume-Fading-Subsystem (6 Methoden):**
     * `_start_player_fade`, `_fade_player_volume` (`player_render_mixin.py`) entfernt.
     * `_start_entry_volume_fade`, `_fade_entry_volume`, `_start_master_volume_fade`, `_fade_master_volume` (`player_state_mixin.py`) entfernt.
     * Lautstärke wirkt in der GUI synchron und sofort; Fading ist verworfen.
  4. **Tote Dialog- und System-Funktionen:**
     * `_create_tray_icon_image` in `player_window_mixin.py` entfernt.
     * `_on_history_add` & `_on_file_history_add` in `player_dialogs_mixin.py` entfernt.
     * `_format_file_history_label` in `player_dialogs_mixin.py` entfernt.
  5. **Bugs & Inkonsistenzen in bestehenden Hilfsfunktionen:**
     * **Komma-in-Anführungszeichen Bug:** `parse_m3u8_stream_inf` (`src/runtime/sources.py`) durch den robusten Regex-Parser `_parse_hls_attrs` ersetzt.
     * **Tool-Pfadauflösung:** `convert_4k_to_2k()` und `is_nvenc_available()` in `video_converter.py` auf `resolve_command("ffmpeg")` und `resolve_command("ffprobe")` umgestellt.
     * **Plattform-Validierung:** `_is_valid_room_url()` in `player_recording_mixin.py` durch `core.py:is_live_room_url()` ersetzt, um Stripchat und xHamsterLive zu unterstützen.

### Punkt 48: Isolierte Pure-Python UI-Unit-Tests ohne Flet-Server

* **Status:** ✅ Erledigt (Paket 8.5)
* **Beschreibung:**
  * Ergänzung von schnellen Komponenten-Tests für Layout-Berechnungen, Aspect-Ratios und URL-Parser ohne GUI-Serverstart für Subsekunden-Testdurchläufe (349/349 pytests grün).

---

## 🚀 Erweiterte Navigation, Privacy & Playlist-Features (Punkte 49 bis 60)

### Punkt 49: Hover-Thumbnail / Video-Scrubbing auf der Zeitleiste

* **Beschreibung:**
  * Beim Fahren mit der Maus über die Zeitleiste eines Videos/einer Aufnahme erscheint ein kleines Vorschaubild mit genauem Zeitstempel (YouTube/Twitch-Scrubbing).

### Punkt 50: Schnelle Kapitelsprung- & Bookmark-Marker

* **Beschreibung:**
  * Taste `B` setzt auf der Timeline des gehoverten Videos ein Lesezeichen (Bookmark); mit `Alt + ← / →` springt man direkt zwischen den gesetzten Szenen-Markern.

### Punkt 51: "Boss Key" / Quick-Hide Panic Button

* **Beschreibung:**
  * Globaler Hotkey (`F12` oder `Strg+H`): Alle Videos pausieren sofort, Audio schaltet stumm und das Fenster minimiert sich blitzschnell ins System-Tray.

### Punkt 52: Unschärfe-Filter / Privacy-Blur Toggle

* **Beschreibung:**
  * 1-Klick Weichzeichner-Icon oder Shortcut auf einem Slot legt einen Blur-/Pixel-Filter über das Video für temporären Sichtschutz.

### Punkt 53: Unterstützung weiterer Video- & Stream-Plattformen

* **Beschreibung:**
  * Native Parser & Resolver für Kick.com, YouTube Live, Rumble sowie direkte RTMP/RTSP-IP-Kamera-Streams per URL.

### Punkt 54: Integrierter Chat-Overlay / Popout

* **Beschreibung:**
  * Optionaler schmaler, halbtransparenter Live-Chat-Streifen am rechten Rand der Player-Karte, der ein- und ausgeklappt werden kann.

### Punkt 55: Smarte Ordner-Playlists mit Zufallswiedergabe (Shuffle / Loop)

* **Beschreibung:**
  * Ganzen Video-Ordner hineinziehen: PlayerGrid erkennt alle Clips als zusammenhängende Playlist mit Vor/Zurück, Loop und Shuffle-Modus.

### Punkt 56: Watch-Folder (Ordner-Überwachung für Auto-Playback)

* **Beschreibung:**
  * Definierter Eingangs-Ordner wird im Hintergrund überwacht: Neu abgelegte Videodateien starten sofort automatisch im nächsten freien Player-Slot.

### Punkt 57: Einstellbare Interface-Skalierung (UI-Zoom / DPI-Scale)

* **Beschreibung:**
  * Zoom-Faktor (80%, 100%, 125%, 150%) in den Einstellungen für optimale Lesbarkeit auf 4K-Monitoren oder großen TV-Bildschirmen.

### Punkt 58: Frei belegbare Tastatur-Shortcuts (Keybind Customizer)

* **Beschreibung:**
  * Grafische Tastaturbelegung im Einstellungsmenü zum freien Anpassen aller Shortcuts an die eigenen Gewohnheiten.

### Punkt 59: Windows System-Tray Integration & Hintergrund-Downloads

* **Beschreibung:**
  * Minimieren in die Taskleistenecke mit Tray-Menü, sodass Aufnahmen und Downloads auch bei geschlossenem/minimiertem Hauptfenster stabil weiterlaufen.

### Punkt 60: Integrierter Updater & Versions-Changelog

* **Beschreibung:**
  * Schnelle Update-Prüfung beim Start mit Versionsanzeige und interaktivem Changelog in den Einstellungen.
