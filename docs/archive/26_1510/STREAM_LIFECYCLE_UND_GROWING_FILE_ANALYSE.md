# Analyse & Optimierungskonzept: Stream-Lifecycle & Growing-File-Architektur

Dieses Dokument fasst die Analyse des Video-Lifecycles vom Link-Einfügen bis zur Wiedergabe zusammen, dokumentiert die identifizierten Schwachstellen im aktuellen Playback- und Recording-Prozess, klärt Missverständnisse bezüglich File-Locks und Latenz auf und stellt konkrete Lösungsansätze vor.

---

## 1. Kernfrage: „Wieso wird nicht direkt die lokale Datei abgespielt?“

Wenn ein Stream mit aktiver Aufnahme gestartet wird, stellt sich intuitiv die Frage:  
*Warum spielt der Player das Video nicht einfach von der lokalen Datei ab, die FFmpeg ohnehin auf die Festplatte schreibt, anstatt parallel über das Internet zu streamen?*

### 1.1 Initial-Latenz: Warum dauert es aktuell gefühlt länger bis zum ersten Frame?

* **Theorie vs. Praxis:** Ein direkter Medienaufruf an `libmpv` könnte in < 500 ms starten. In PlayerGrid dauert es jedoch in der Praxis **2 bis 6 Sekunden**, bis ein Bild erscheint.
* **Die Ursache in PlayerGrid:**  
  Bevor das Video-Control überhaupt instanziiert wird, läuft eine Kaskade synchroner Python-Schritte ab:
  1. **HTTP-Vorauflösung:** In `_pre_resolve_sources()` wird per Ajax (`get_edge_hls_url_ajax/` bei Chaturbate) oder per HTML-Download (`urlopen` bei Stripchat mit bis zu 15s Timeout) die Stream-Adresse ermittelt.
  2. **Vollständiger Master-Playlist-Download:** In `_resolve_hls_master_playlist()` wird die `.m3u8`-Playlist nochmals komplett per HTTP heruntergeladen und Zeile für Zeile nach Auflösungen und Bitraten geparst.
  3. **Flet-IPC & Puffer:** Erst dann übergibt Flet das Control an die Flutter-Engine, welche die Textur aufbaut und die ersten HLS-Segmente puffert.
* **Vergleich mit lokalem File-Play:** Müsste der Player zusätzlich warten, bis FFmpeg gestartet ist, die Streams verbunden, Chunks geschrieben und geflusht hat, würde sich diese Latenz verdoppeln.

---

### 1.2 Warum spielt VLC die wachsende Datei parallel problemlos ab, PlayerGrid aber nicht?

* **VLC-Architektur:** VLC besitzt einen integrierten Demuxer für *Growing Files* (Live-Tailing). Erreicht VLC das vorläufige Dateiende einer wachsenden Aufnahme, schließt er den Stream nicht, sondern wartet kurz und liest kontinuierlich weiter.
* **Der Fehler in PlayerGrid (Der Playlist-Reset-Loop):**  
  Das Problem in PlayerGrid ist **nicht** `libmpv` an sich, sondern Zeile 346 in `player_sources_mixin.py`:

  ```python
  video.playlist = [fv.VideoMedia(file_uri)]
  ```

  VLC öffnen Sie **einmal**. PlayerGrid hingegen **überschreibt die Playlist des Players im Sekundentakt neu**! Bei jeder Zuweisung von `video.playlist = [...]` initialisiert Flet/Flutter das Player-Control von vorne, springt auf Sekunde 00:00 zurück, verwirft alle Puffer oder bleibt im Re-Buffering hängen.

---

### 1.3 Richtigstellung: Windows NTFS File-Locks & Ruckler

* Windows NTFS unterstützt mit seinen Datei-Sharing-Flags (`FILE_SHARE_READ | FILE_SHARE_WRITE`) das gleichzeitige Schreiben und Lesen völlig problemlos – genau deshalb kann VLC die Datei parallel abspielen.
* Ruckler oder Hänger in PlayerGrid sind **hausgemacht**:  
  Weil `_refresh_growing_file_players()` jede Sekunde über alle Kacheln iteriert, den gesamten Ordner mit `iterdir()` scannt, Dateigrößen per `os.stat` pollt und dem Player ständig neue Playlist-Objekte aufzwingt, blockiert sich der Flet-UI-Eventloop selbst.

---

### 1.4 Festplattenverschleiß: Was bedeutet das in der Praxis?

* **Datenrate eines 1080p60-Streams:** ca. 6 bis 8 Mbit/s = rund **2,5 bis 3,5 Gigabyte pro Stunde und Stream**.
* **Praxisbeispiel Multi-Grid:**
  * 4 Streams gleichzeitig = **~10 bis 14 GB pro Stunde** auf die Festplatte geschrieben.
  * 3 Stunden passives Zusehen = **~35 bis 40 GB** Daten, die auf die Platte geschrieben und wieder gelöscht werden müssen.
  * Auf einen Monat hochgerechnet = **ca. 1 bis 1,2 Terabyte** Schreiblast nur für passives Anschauen ohne Archivierungsabsicht.
* **Bedeutung:** Moderne SSDs (TBW 150–600 TB) gehen davon nicht sofort kaputt, aber es erzeugt unnötige *Write Amplification*, Fragmentierung und füllt die Festplatte bei Abstürzen mit temporärem Müll. Beim direkten Netzwerk-Stream fließen diese Daten dagegen durch das RAM – **mit exakt 0 Bytes Disk-Verschleiß**.

---

### 1.5 Warum spielt man nicht einfach die Datei ab und aktualisiert die Metadaten laufend?

Die Frage liegt nahe: *„Wenn FFmpeg ohnehin kontinuierlich in die Datei schreibt, warum spielt man sie nicht ab und aktualisiert einfach im Hintergrund die Metadaten (Länge, Dateigröße)?“*

Dass dies in PlayerGrid nicht trivial umsetzbar ist, hat drei technische Ursachen:

1. **Fehlende API in Flet:**  
   In Flet (`flet_video` / Flutter `media_kit`) gibt es **keine Schnittstelle**, um einem laufenden Player von außen mitzuteilen: *„Die Datei ist jetzt 10 Sekunden länger geworden, lies bitte weiter.“*  
   Flet bietet nur Grobbefehle (`play()`, `pause()`, `seek()`, `playlist = [...]`). Der bisherige Versuch in PlayerGrid, Metadaten über `video.playlist = [fv.VideoMedia(file_uri)]` zu „aktualisieren“, bewirkt das Gegenteil: Er zerstört die Player-Instanz und erzwingt einen kompletten Neustart ab Minute 0.
2. **Überwachung außerhalb von Flet (z. B. via `dl_cb_*.log`):**  
   * **Was Python weiß:** Die Logdateien von FFmpeg/dl_cb (z. B. `logs/dl_cb_20261015_045424.log`) listen sekundengenau das Wachstum auf:  
     `frame= 730 fps=31 size=15104KiB time=00:00:24.20 bitrate=5112.9kbits/s ...`  
     Python kann diesen Fortschritt (Frames, Laufzeit, Dateigröße) also jederzeit außerhalb von Flet mitlesen.
   * **Wo der Flaschenhals liegt:** Das Problem ist nicht das *Wissen* in Python, sondern der *Übertragungsweg* zum Player. Der Mediaplayer (`libmpv` im Flutter-Prozess) öffnet die Datei selbstständig über das Betriebssystem. Selbst wenn Python aus dem Log weiß, dass die Datei jetzt 24 Sekunden lang ist, fragt `libmpv` nicht bei Python nach, sondern verlässt sich auf seinen internen C-Demuxer. Und dieser liest die Datei schneller ein, als FFmpeg schreibt, läuft ins Dateiende (`EOF`) und stoppt.
3. **Asymmetrie der Geschwindigkeiten (SSD vs. Internet):**  
   * Die SSD kann mit **500 bis 2.000 MB/s** gelesen werden.
   * Der Stream liefert über das Internet nur mit ca. **1 MB/s** (8 Mbit/s) neue Daten nach.  
   Öffnet der Player die Datei, liest er sofort alle vorhandenen Datenblöcke mit voller Festplattengeschwindigkeit in seinen Puffer ein. Nach Sekundenbruchteilen erreicht der Lese-Zeiger das vorläufige Ende der Datei (`EOF`). Ein gewöhnlicher Datei-Demuxer beendet die Wiedergabe oder pausiert, anstatt permanent zu pollen, ob FFmpeg vor 10 Millisekunden ein neues Datenpaket geschrieben hat.
4. **Möglichkeiten außerhalb von Flet (Alternative Architekturen):**  
   Wenn man die wachsende Datei zwingend im Player nutzen wollte, müsste man die Flet-Dateibeschränkung mit externen Architektur-Mustern umgehen:
   * **Ansatz A: Lokaler HTTP-Range-Streamer (Localhost-Proxy):**  
     Python startet einen leichtgewichtigen lokalen Webserver (`http://127.0.0.1:port/stream.mkv`), der die von FFmpeg geschriebene Datei liest und per HTTP Chunked Transfer an den Player streamt. Weil der Player eine `http://`-URL sieht, erwartet er kein Dateiende und wartet geduldig auf neue Chunks.
   * **Ansatz B: Named Pipes (Windows IPC):**  
     FFmpeg schreibt in eine Named Pipe (`\\.\pipe\player_stream`), aus der der Player liest.
   * *Bewertung:* Beide Ansätze erfordern zusätzlichen Architektur-Overhead. Da der Live-Stream ohnehin bereits als saubere HTTP-Live-Quelle vorliegt, ist die **parallele Trennung** (Live-URL im Player + FFmpeg-Aufnahme auf Disk) um ein Vielfaches robuster, latenzärmer und wartungsfreundlicher.

---

### 1.6 Die Referenzlösung aus `docs/active/flet studio`: Wie Growing MKV Media in Flet richtig funktioniert

In `docs/active/flet studio` (`growing_media.py` & `main.py`) existiert eine praxiserprobte Referenzimplementierung für wachsende MKV-Dateien unter Flet. Sie löst genau das Dilemma und beweist den entscheidenden Architektur-Unterschied:

1. **Kein Playlist-Reload während der Wiedergabe:**  
   In `main.py` wird `video = ftv.Video(playlist=[ftv.VideoMedia(source)], ...)` genau **ein einziges Mal** initialisiert. Es gibt **keinen** Aufruf von `video.playlist = [...]` während des Abspielens!
2. **Entkoppeltes Dauer-Monitoring:**  
   In `growing_media.py` läuft eine asynchrone Schleife (`monitor_growing_media_duration`):
   * Fragt alle 2 Sekunden `await video.get_duration()` ab.
   * Fragt parallel `ffprobe` mit `-show_entries format=duration:stream=duration` via `asyncio.to_thread` ab.
   * Ermittelt `current_duration = max(candidates, default=0.0)`.
3. **Reines UI-Update statt Player-Restart:**  
   Wenn die Datei wächst (`current_duration > last_duration`), ruft `apply_polled_duration(seconds)` lediglich:

   ```python
   playback["duration"] = seconds
   progress.value = min(position / duration, 1.0)
   time_label.value = f"{format_time(position)} / {format_time(duration)}"
   page.update()
   ```

   auf. Der Mediaplayer läuft völlig ungestört weiter, während der Schieberegler und die Zeitanzeige sanft nach rechts wandern!
4. **Kernlehre für PlayerGrid:**  
   PlayerGrids bisheriger Fehler war nicht das Abspielen von MKVs, sondern das ständige Neuzuweisen von `video.playlist`. Das Muster aus `flet studio` zeigt, wie wachsende MKV-Dateien ohne Freezes und ohne Playlist-Resets in Flet verwaltet werden.

---

## 2. SSD vs. HDD für Video-Downloads & Stream-Aufnahmen

Ist es besser, Streams auf eine klassische Festplatte (HDD) statt auf eine SSD herunterzuladen?

| Kriterium | Solid State Drive (SSD) | Hard Disk Drive (HDD) | Bewertung & Empfehlung |
| :--- | :--- | :--- | :--- |
| **Schreibverschleiß (TBW)** | Begrenzt durch Flash-Zellen (z. B. 600 TBW bei 1 TB SSD). | Praktisch unbegrenzte Schreibzyklen ohne Flash-Abnutzung. | **Vorteil HDD:** Für reine Daueraufnahmen über Jahre ohne Flash-Verschleiß. |
| **Paralleles Schreiben (Multi-Stream)** | **Hervorragend:** Keine mechanischen Suchzeiten (Seek-Time = 0 ms). Schreibt 4–16 Streams gleichzeitig völlig lautlos und verzögerungsfrei. | **Kritisch:** Schreib-/Leseköpfe müssen mechanisch zwischen den Zylinderpositionen der verschiedenen Dateien hin- und herspringen (Head Thrashing). | **Großer Vorteil SSD:** Bei 4–9 gleichzeitigen Aufnahmen geraten HDDs schnell ins Stottern, was zu Pufferüberläufen in FFmpeg führen kann. |
| **Lärmbelastung** | Völlig lautlos (0 dB). | Deutlich hörbares Rattern bei mehreren parallelen Streams. | **Vorteil SSD:** Geräuschloser Desktop-Betrieb. |
| **Kosten pro Terabyte** | Ca. 60–80 € pro TB. | Ca. 18–25 € pro TB. | **Vorteil HDD:** Für gigantische Archivmengen unschlagbar günstig. |

### Fazit & Best Practice für PlayerGrid

1. **Für den Aufnahme-Puffer / Live-Betrieb:** **SSD ist klar überlegen**, da paralleles Schreiben von 4 bis 9 Live-Streams auf einer HDD zu starken mechanischen Latenzen und Puffer-Drops führen kann.
2. **Reale SSD-Haltbarkeit:** Bei z. B. 20 GB echter Aufnahmen pro Tag (~7 TB pro Jahr) hält eine 1-TB-SSD mit 600 TBW rein rechnerisch **über 80 Jahre**. Normale Aufnahmen gefährden die SSD also keineswegs – lediglich das *passive Live-Streaming über die Platte* sollte vermieden werden.
3. **Optimale Konfiguration:** Downloads temporär auf die schnelle SSD schreiben lassen und fertige Aufnahmen bei Bedarf auf ein HDD-Datengrab verschieben.

---

## 3. Schwachstellenanalyse des bisherigen Prozesses

### Schwachstelle 1: Stream-Freeze durch unkontrollierten Playlist-Austausch (Der "Hijack"-Bug)

* **Code-Stelle:** `src/player/player_sources_mixin.py` (Zeilen 324–348)
* **Mechanismus:**  
  Sobald FFmpeg die ersten Segmente auf die Festplatte geschrieben hat, erkennt `_refresh_growing_file_players()`:  
  `current_src != file_uri` (Netzwerk-URL $\neq$ lokale Datei-URI).  
  Daraufhin führt PlayerGrid zwangsweise aus:  
  `video.playlist = [fv.VideoMedia(file_uri)]`.
* **Auswirkung:**  
  Der flüssig laufende Live-Stream wird abgerissen. Der Player lädt die erst 3–5 Sekunden alte lokale Datei, spielt sie bis zum vorläufigen Dateiende ab und **pausiert nach wenigen Sekunden**.
* **Lösung:**  
  **Strikte Entkopplung:** Ein Live-Stream darf während der Aufnahme **niemals** automatisch auf die lokale Datei umgeschaltet werden. Die Player-Quelle bleibt dauerhaft auf `playback_src` (Netzwerk-URL). Ein Wechsel zur lokalen Datei erfolgt ausschließlich auf expliziten Benutzerwunsch (z. B. Button „Lokale Aufnahme abspielen“).

---

### Schwachstelle 2: Übermäßiges Polling im 1-Sekunden-Takt

* **Code-Stelle:** `src/player/player_download_mixin.py` (Zeile 217)
* **Mechanismus:**  
  Eine `while True`-Schleife mit `await asyncio.sleep(1)` ruft jede Sekunde `_refresh_growing_file_players()`, `_refresh_player_detail_controls()` und `_snapshot_player_runtime_states()` auf.
* **Auswirkung:**  
  Hohe permanente CPU- und Timer-Last auf dem Flet-Eventloop, selbst wenn gar keine Downloads laufen oder der Player im Leerlauf ist.
* **Lösung:**  
  * Schleifenintervall bei Inaktivität dynamisch anheben (z. B. 3–5 Sekunden).
  * `_refresh_growing_file_players()` sofort per Early-Return beenden, wenn `self.active_downloads` leer ist.

---

### Schwachstelle 3: O(N × M) Suchen zur Zuordnung Kachel ↔ Aufnahme

* **Code-Stelle:** `src/player/player_sources_mixin.py` (Zeilen 265–272)
* **Mechanismus:**  
  In jedem Timer-Durchlauf werden für jede Kachel (`self.entries`) alle aktiven Downloads durchsucht und mehrfache String-Vergleiche gegen URLs und Raumnamen gefahren.
* **Auswirkung:**  
  Unnötige Rechenzeit bei Multi-Stream-Grids (z. B. 9 oder 16 Kacheln).
* **Lösung:**  
  Direkte In-Memory-Verknüpfung: Beim Start der Aufnahme erhält das `entry`-Objekt direkt die `job_id` (`entry["active_download_id"] = job["id"]`). Nachschlagen in $O(1)$.

---

### Schwachstelle 4: Exzessive Festplatten-Scans (`iterdir` & mehrfaches `os.stat`)

* **Code-Stelle:** `src/player/player_recording_mixin.py` (`_find_recording_files`) & `player_sources_mixin.py`
* **Mechanismus:**  
  Anstatt die Zieldatei gezielt abzufragen, wird mit `parent.iterdir()` der gesamte Download-Ordner gescannt. Anschließend wird `stat().st_size` in Lambdas und Abfragen mehrfach hintereinander aufgerufen.
* **Auswirkung:**  
  Hohe I/O-Latenz und UI-Ruckler.
* **Lösung:**  
  * Der Download-Job kennt den exakten Dateipfad bereits (`job["output_file"]` bzw. `segment_path`).
  * Fast-Exit: Vor Ordnerscans prüfen, ob der erwartete Dateipfad existiert.
  * `stat()`-Werte einmalig zwischenspeichern.

---

### Schwachstelle 5: Fragile Größen-Heuristik (2048-Bytes-Trigger)

* **Code-Stelle:** `src/player/player_sources_mixin.py` (Zeile 331)
* **Mechanismus:**  
  `current_size - last_size >= 2048` wird als Kriterium für ein Playlist-Update genutzt.
* **Auswirkung:**  
  2 KB entsprechen bei HD-Streams nur wenigen Millisekunden Videomaterial. Würde diese Bedingung greifen, würde der Player mehrmals pro Sekunde neu geladen.
* **Lösung:**  
  Vollständiges Entfernen dieser Heuristik. Stream-Updates erfolgen metadatengesteuert über den Download-Job-Status.

---

## 4. Weitere identifizierte Schwachstellen im System

### Schwachstelle 6: Kein Reconnect-Handling bei Live-Netzwerk-Wiedergabe

* **Befund:**  
  Während für den **Download** (`dl_cb.py`) eine aufwendige Reconnect-Schleife (`_download_stream_with_reconnect`, bis zu 200 Reconnects bei HTTP 410 / Token-Ablauf) existiert, fehlt diese Logik für die **reine Player-Wiedergabe**.
* **Auswirkung:**  
  Läuft ein Stream nur im Player (ohne Aufnahme), läuft der HLS-Token nach einiger Zeit ab. Der Player bricht ab oder bleibt stehen, da Flet-Video die URL nicht eigenständig erneuert.
* **Lösung:**  
  Implementierung eines `on_error`-Handlers am `fv.Video`-Control, der bei Abbruch automatisch `resolve_room_playback_source()` erneut aufruft und die Playlist mit frischem Token versorgt.

---

### Schwachstelle 7: Fehlendes Live-Edge-Tailing bei gewollter lokaler Wiedergabe

* **Befund:**  
  Möchte ein Nutzer tatsächlich eine laufende Aufnahme anschauen (z. B. Time-Shift / DVR), bietet `libmpv` spezielle Optionen (`--demuxer-lavf-o=probesize=32768`, `--demuxer-readahead-secs=1`, `--keep-open=yes`), um das EOF-Problem bei wachsenden Dateien zu verhindern.
* **Auswirkung:**  
  `flet_video` verwendet Standard-Flags, wodurch das Abspielen von Growing Files immer vorzeitig abreißt.
* **Lösung:**  
  Konfiguration von `libmpv`-Parametern für Wachstumsdateien oder Wiedergabe über einen lokalen HTTP-Range-Streamer.

---

### Schwachstelle 8: Doppelter Netzwerk-Traffic bei Stream + Aufnahme

* **Befund:**  
  Da der Player den Live-Stream aus dem Internet lädt und FFmpeg im Hintergrund parallel dieselben Video-/Audio-Segmente aus dem Internet zieht, wird die **doppelte Bandbreite** verbraucht.
* **Auswirkung:**  
  Bei mehreren gleichzeitigen 1080p/1440p-Streams kann dies schwächere Internetverbindungen überlasten.
* **Lösung:**  
  Für spätere Ausbaustufen: Lokaler Forwarding-Proxy oder HLS-Relay (wie bereits ansatzweise bei Mouflon für Stripchat vorhanden), sodass Segmente nur einmal aus dem Netz geladen und lokal an Player und Recorder verteilt werden.

---

### Schwachstelle 9: Audio-Desync-Gefahr bei getrenntem FFmpeg-Muxing

* **Befund:**  
  In `dl_cb.py` werden getrennte Video- und Audio-Chunklists mit `-c copy` gemuxt. Starten Video und Audio mit leicht versetzten Zeitstempeln (PTS), kann es ohne explizite Synchronisationsflags zu permanentem Audio-Versatz kommen.
* **Lösung:**  
  Ergänzung von `-vsync 2` bzw. `-async 1` oder PTS-Angleichung im FFmpeg-Befehlssatz von `dl_cb.py`.

---

## 5. Umsetzungsfahrplan (Empfohlene Sofortmaßnahmen)

1. **Sofort-Fix für Stream-Pause (Schwachstelle 1):**  
   In `_refresh_growing_file_players()` die Umschaltung von `current_src` auf `file_uri` für normale Live-Streams unterbinden (`if not entry.get("is_live_cache"): return`).
2. **Zuordnungs-Cache (Schwachstelle 3):**  
   `entry["active_download_id"]` direkt in `auto_record_source()` verknüpfen.
3. **I/O-Reduktion (Schwachstellen 2 & 4):**  
   Polling-Frequenz drosseln und Fast-Exit für Datei-Prüfungen einbauen.
