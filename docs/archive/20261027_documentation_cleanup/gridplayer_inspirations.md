# Analyse & Anregungen aus `gridplayer` (vzhd1701/gridplayer) für PlayerGrid

Das Open-Source-Projekt **GridPlayer** (Python / PyQt / libVLC / yt-dlp) hat einen sehr ähnlichen Kernfokus wie PlayerGrid: das parallele Abspielen und Verwalten vieler gleichzeitiger Video-Feeds in einem flexiblen Raster.

Beim Vergleich der Architekturen und Features ergeben sich folgende **sehr wertvolle Ideen und Lösungsansätze**, die wir für PlayerGrid übernehmen oder adaptieren können:

---

## 1. Top-Anregungen für PlayerGrid

### 1.1 Kacheln per Drag-and-Drop tauschen (Tile Swapping)

* **Wie GridPlayer es macht:** Man kann ein Video-Fenster einfach per Maus anfassen und auf eine andere Kachel ziehen, um die beiden Plätze zu vertauschen.
* **Nutzen für PlayerGrid:** Wenn man z. B. 6 Streams offen hat und den spannendsten Stream nach oben links auf Slot 1 setzen will, muss man ihn heute schließen und neu öffnen.
* **Umsetzung in Flet:** Flet unterstützt `ft.DragTarget` und `ft.Draggable` (bzw. `ft.ReorderableListView` oder `ReorderableDragHandle`). Damit lässt sich ein Kachel-Tausch oder freies Umsortieren der Player-Slots intuitiv umsetzen.

### 1.2 Multi-Process Decoder-Isolation (Lösung gegen Multi-Stream-Freezes)

* **Wie GridPlayer es macht:** GridPlayer stieß genau wie wir auf das Problem, dass ab 4–6 gleichzeitigen Streams im selben Prozess die Hardware-/Software-Decoder den Haupt-Event-Loop einfrieren lassen. GridPlayer hat daher eine Option: **„N Videos per Decoder-Prozess“** (Multi-Process-Architektur).
* **Nutzen für PlayerGrid:** Bestätigt genau unsere Beobachtung aus den Logs: Wenn mehrere `yt-dlp`/`ffmpeg`-Prozesse gleichzeitig im Hintergrund laufen oder Streams dekodiert werden, darf die Last den Flet-UI-Prozess nicht blockieren.
* **Für uns wichtig:** Download-Jobs und Stream-Probing laufen strikt über `subprocess.Popen` / Worker-Threads mit begrenzter Concurrency (Semaphore) und dürfen niemals ungedrosselt spawnen.

### 1.3 Globaler vs. Fokussierter Steuerungsmodus (Space / Shortcuts)

* **Wie GridPlayer es macht:**
  * Ist eine Kachel per Klick **aktiviert/fokussiert** (z. B. feiner Rahmen drumherum), gelten Tastaturkürzel (`Leertaste`, Pfeiltasten für Lautstärke, `J`/`L` für Seek) **nur für diesen einen Stream**.
  * Ist **keine Kachel fokussiert**, schaltet `Leertaste` das gesamte Grid synchron auf Pause bzw. Play.
* **Nutzen für PlayerGrid:** Bislang steuert man Kacheln meist einzeln mit der Maus. Ein visueller Fokus-Rahmen (z. B. dezenter cyan/gelber Rand um die aktive Kachel) plus Leertaste/Pfeiltasten macht die Bedienung extrem schnell.

### 1.4 Master-Timeline & Synchrone Wiedergabesteuerung (Sync Play/Pause/Seek)

* **Wie GridPlayer es macht:** Ermöglicht es, Play/Pause und Playback-Speed global für alle offenen Videos synchron zu schalten.
* **Nutzen für PlayerGrid:** Bei Multi-Cam-Szenen oder parallelen Streams: Ein einziger „Alle Pausieren“ / „Alle Fortsetzen“-Button in der Toolbar.

### 1.5 Grid-Setups / Playlists speichern und wiederherstellen

* **Wie GridPlayer es macht:** Speichert das aktuelle Raster inklusive URLs, Lautstärken und Positionen als Playlist-Datei (`.gpls` / JSON).
* **Nutzen für PlayerGrid:** Wir haben bereits Favoriten und Raumkarten. Ein Feature „Aktuelles Grid als Favoriten-Gruppe speichern“ (z. B. `Kanal 1, Kanal 2, Kanal 3 im 3-Spalten-Modus`) erlaubt es, das exakte Setup mit 1 Klick wiederherzustellen.

### 1.6 Schneller Frame-Screenshot

* **Wie GridPlayer es macht:** Ein Tastendruck oder Klick auf der Kachel erzeugt sofort einen Screenshot des aktuellen Frames im Download-Ordner.
* **Nutzen für PlayerGrid:** Sehr nützlich beim Monitoring oder Sichten von Aufnahmen (z. B. für Thumbnails).

---

## 2. Wo PlayerGrid GridPlayer bereits überlegen ist

* **Integrierter Avidemux-Style Trimmer:** GridPlayer kann Videos nur abspielen/loopen, aber nicht schneiden.
* **Automatisierter Stream-Downloader & Transcoder:** GridPlayer ist ein reiner Player; PlayerGrid hat eine vollwertige Download-Pipeline mit Auto-Retry, Format-Erkennung und Multi-Worker.
* **Web-UI / Roomcards-Kopplung:** PlayerGrid hat ein integriertes Web-Dashboard für Roomlists und Previews.

---

## 3. Empfohlene Übernahme in unsere Roadmap

Wir können diese Erkenntnisse direkt in unsere nächsten Phasen einfließen lassen:

1. **Sofort für Phase 2 & 3 (UI & Bedienung):**
   * **Kachel-Fokus & globale Tastaturkürzel:** Klick auf Kachel fokussiert sie -> `Leertaste` pausiert diesen Stream, Pfeiltasten regeln Lautstärke.
   * **Toolbar-Button:** „Alle Streams pausieren / fortsetzen“.
2. **Für Phase 3 (Grid):**
   * Vorbereitung für Kachel-Tausch (Drag & Drop via Flet `Draggable`/`DragTarget`).
