# Detaillierter Implementierungsplan: Entkopplung von Live-Playback und Aufnahme & Growing-MKV-Architektur

## 1. Goal Description & Kontext

In PlayerGrid führt das Starten einer Aufnahme (manuell oder per `auto_record_source`) bei Live-Streams nach ca. 2–5 Sekunden zum **Einfrieren/Pausieren des Streams im Player**.

### Ursachenkette im bestehenden Code

1. **Das Hijacking-Problem:** In `src/player/player_sources_mixin.py` (`_refresh_growing_file_players()`) wird jede Sekunde geprüft, ob ein Download-Job aktiv ist. Sobald FFmpeg die ersten Blöcke der `.part1.mkv` geschrieben hat, wird `current_src != file_uri` wahr.
2. **Der fatale Playlist-Reset:** PlayerGrid führt daraufhin Zeile 346 aus:  
   `video.playlist = [fv.VideoMedia(file_uri)]`.
   Dieser Aufruf zerstört in Flet/Flutter die laufende Live-Wiedergabe und zwingt den Player auf die wenige Sekunden alte lokale Datei, die nach Abspielen der ersten Sekunden am Dateiende (EOF) stoppt.
3. **Fehlendes Growing-File-Muster:** Die Referenzimplementierung in `docs/active/flet studio` (`growing_media.py` & `main.py`) zeigt die Lösung: `video.playlist` darf **niemals** während der Wiedergabe neu gesetzt werden. Stattdessen wird die wachsende Dauer ausschließlich als Zahlenwert (`duration_ms`) an das UI (`slider`, `time_text`) gemeldet.

---

## 2. Architektur & Betroffene Komponenten

```mermaid
flowchart TD
    subgraph UI & Controls ["UI & Controls (src/ui/)"]
        Card["Player Card & Controls"]
        Slider["Progress Slider & Time Text"]
        RenderMixin["PlayerRenderMixin"]
    end

    subgraph State & Sources ["State & Sources (src/player/)"]
        SourcesMixin["PlayerSourcesMixin"]
        RecMixin["PlayerRecordingMixin"]
        DLMixin["PlayerDownloadMixin"]
    end

    subgraph Background ["Background Engine"]
        FFmpeg["FFmpeg / dl_cb (Aufnahme auf SSD)"]
        Task["Async Growing Duration Monitor"]
        Libmpv["libmpv / flet_video Engine"]
    end

    %% Live Playback Path
    SourcesMixin -->|1. Startet direkten Live-Stream| Libmpv
    RecMixin -->|2. Startet parallele Aufnahme| FFmpeg
    SourcesMixin -.->|VERBOTEN: Kein Playlist-Reset mehr!| Libmpv

    %% Growing Playback Path (Time-Shift / Datei-Modus)
    RenderMixin -->|3. Startet bei Growing MKV| Task
    Task -->|4. Fragt Duration ab| Libmpv
    Task -->|5. Aktualisiert nur UI-Metadaten| Slider
```

---

## 3. Phasenplan der Umsetzung

### Phase 1: Sofort-Fix (Schutz des Live-Players vor Hijacking) [ERLEDIGT]

* **Ziel:** Das Pausieren/Einfrieren von Live-Streams bei aktiver Aufnahme sofort vollständig eliminieren.
* **Maßnahme:** In `_refresh_growing_file_players()` wird das Umschalten von `current_src` auf `file_uri` für normale Live-Streams strikt unterbunden:

  ```python
  is_live_cache = bool(entry.get("is_live_cache"))
  current_src = str(entry.get("src") or "")
  if current_src.startswith(("http://", "https://")) and not is_live_cache:
      continue  # Live-Stream bleibt dauerhaft auf der Remote-URL!
  ```

* **Status:** Erfolgreich implementiert und verifiziert in `src/player/player_sources_mixin.py` und `tests/player/test_stream_lifecycle.py`.

---

### Phase 2: In-Memory-Zuordnungscache ($O(1)$) & I/O-Drosselung [ERLEDIGT]

* **Ziel:** Beseitigung der $O(N \times M)$ String-Vergleiche und der permanenten `iterdir()`-Verzeichnisscans im 1-Sekunden-Takt.
* **Maßnahmen:**
  1. In `auto_record_source()`: Direkt nach dem Starten des Jobs wird `entry["active_download_id"] = job["id"]` gesetzt und im Job `job["entry_id"] = entry["id"]` hinterlegt.
  2. In `_refresh_growing_file_players()`: Direkter Zugriff über `entry.get("active_download_id")`.
  3. Fast-Exit bei Dateiprüfung: Prüft gezielt `job.get("output_file")` und direkte Part-Dateien (`.part1` / `.part`), statt `parent.iterdir()` den gesamten Ordner scannen zu lassen.
  4. Timer-Schutz in `player_download_mixin.py`: `_refresh_growing_file_players()` überspringen, wenn weder aktive Downloads noch Live-Cache-Einträge existieren.
  5. Entkopplung & Cleanup: `entry["active_download_id"] = None` beim Stoppen von Aufnahmen oder bei Fertigstellung.
* **Status:** Erfolgreich implementiert und durch Unit-Tests sowie `verify_player_grid.py` verifiziert.

---

### Phase 3: Sauberes Growing-MKV-Playback (nach dem Muster aus `flet studio`) [ERLEDIGT]

* **Ziel:** Wenn der Nutzer gezielt eine wachsende Aufnahme abspielt (Time-Shift / lokaler Modus), soll das Video flüssig weiterlaufen und die Zeitleiste dynamisch wachsen, **ohne** `video.playlist` jemals neu zu laden.
* **Maßnahmen:**
  1. **Hilfsfunktion in `src/player/media_utils.py`:**
     Bereitstellung von `is_growing_mkv_source(source)` und `probe_growing_duration(path)`.
  2. **Asynchroner Duration-Monitor:**
     In Anlehnung an `_fetch_and_apply_video_duration()` in `PlayerRenderMixin`:  
     Wenn eine wachsende Datei (`.mkv` / `.part`) abgespielt wird, läuft ein Hintergrund-Task, der alle 2 Sekunden:
     * `await video.get_duration()` bzw. `probe_duration()` abfragt.
     * Wenn `new_dur_ms > current_dur_ms`: Ausschließlich `player_state["duration_ms"] = new_dur_ms` und `self._update_player_card_progress_ui(entry)` aufruft.
     * **Kein** Aufruf von `video.playlist = [...]`!
  3. **Task-Lifecycle & Zombie-Schutz:**
     * Task-Referenz wird im `entry`-Dict gehalten (`entry["_growing_monitor_task"]`).
     * Beim Schließen der Kachel (`remove_source`), beim Stoppen aller Player (`stop_all`) oder beim Beenden des Downloads wird der Task sauber abgebrochen (`task.cancel()`).

---

## 4. Detaillierte Code-Änderungen

### Komponente: Player Sources (`src/player/player_sources_mixin.py`)

#### [MODIFY] `src/player/player_sources_mixin.py`

```python
<<<<
            player_state = entry.get("player_state", {})
            is_seeking = bool(player_state.get("is_seeking", False))
            needs_source_update = (
                current_src != file_uri
                or entry.get("file_path") != file_path
                or last_size is None
                or (
                    entry.get("is_live_cache")
                    and current_size > last_size
                    and (current_size - last_size) >= 2048
                    and not is_seeking
                )
            )

            entry["file_path"] = file_path
            entry["last_playlist_refresh_size"] = current_size

            if needs_source_update:
                entry["src"] = file_uri
                entry["playback_src"] = file_uri
                try:
                    import flet_video as fv

                    video.autoplay = True
                    video.playlist = [fv.VideoMedia(file_uri)]
                except Exception as e:
                    logger.warning("Playlist update to local segment failed: %s", e)
====
            is_live_cache = bool(entry.get("is_live_cache"))
            is_remote_live = str(current_src).startswith(("http://", "https://"))

            # LIVE-STREAM-SCHUTZ:
            # Ein über das Netzwerk laufender Live-Stream darf NIEMALS automatisch
            # auf eine unvollständige lokale Aufnahme umgebogen werden!
            if is_remote_live and not is_live_cache:
                continue

            player_state = entry.get("player_state", {})
            is_seeking = bool(player_state.get("is_seeking", False))

            # Nur wenn die Kachel noch nicht auf der lokalen Datei steht
            # (z.B. initialer Switch im expliziten Live-Cache-Modus):
            if current_src != file_uri and is_live_cache:
                entry["src"] = file_uri
                entry["playback_src"] = file_uri
                entry["file_path"] = file_path
                entry["last_playlist_refresh_size"] = current_size
                try:
                    import flet_video as fv
                    video.autoplay = True
                    video.playlist = [fv.VideoMedia(file_uri)]
                except Exception as e:
                    logger.warning("Playlist update to local segment failed: %s", e)
            elif is_live_cache and current_size > (last_size or 0) and not is_seeking:
                # WÄCHST DIE DATEI IM LIVE-CACHE:
                # Niemals video.playlist neu zuweisen! Nur die UI-Metadaten aktualisieren.
                entry["last_playlist_refresh_size"] = current_size
                refresh_dur = getattr(self, "_refresh_growing_entry_duration", None)
                if callable(refresh_dur):
                    refresh_dur(entry, file_path)
>>>>
```

* Task-Cleanup in `_remove_source_after_snapshot()` und `stop_all()`:

  ```python
  # Laufenden Duration-Monitor-Task abbrechen
  if task := entry.get("_growing_monitor_task"):
      if not task.done():
          task.cancel()
  ```

---

### Komponente: Player Downloads & Recording (`src/player/`)

#### [MODIFY] `src/player/player_recording_mixin.py`

* In `auto_record_source()`:

  ```python
  started = self._start_download_for_strategy(...)
  if started:
      # In-Memory-Verknüpfung für O(1) Lookups
      job = self._find_active_download(source, include_live_cache=False)
      if job:
          entry["active_download_id"] = job.get("id")
          job["entry_id"] = entry.get("id")
  ```

#### [MODIFY] `src/player/player_download_mixin.py`

* In der Hintergrund-Schleife (Zeile 217):

  ```python
  if self.active_downloads:
      self._refresh_growing_file_players()
  ```

---

### Komponente: UI & Render (`src/ui/player_render_mixin.py`)

#### [MODIFY] `src/ui/player_render_mixin.py`

* Ergänzung von `_refresh_growing_entry_duration(self, entry: dict, file_path: Path)`:
  * Ruft asynchron `probe_duration` ab oder nutzt `video.get_duration()`.
  * Aktualisiert `player_state["duration_ms"]` und ruft `self._update_player_card_progress_ui(entry)` auf.
  * Verändert zu keinem Zeitpunkt `video.playlist`.

---

## 5. Verifikationsplan

### Automatisierte Tests

Ausführen über PowerShell mit `.\.venv\Scripts\python.exe`:

1. **Download- & Recorder-Tests:**

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_player_download_mixin.py tests/player/test_p4_recorder_red.py
   ```

2. **Multi-Stream Grid-Tests:**

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_player_grid_multi_stream.py
   ```

3. **Umfassender PlayerGrid-Verifier:**

   ```powershell
   .\.venv\Scripts\python.exe tests/verify_player_grid.py
   ```

   *Soll-Ergebnis:* 100 % ALL PASS. Insbesondere dürfen die Tests `growing file refresh: live cache switches to local file` und `auto record: ...` nicht regressieren.

### Manuelle Verifikation

1. Applikation starten: `powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1`
2. Stream per URL einfügen (z. B. Chaturbate oder Test-Stream).
3. Aufnahme aktivieren (oder `auto_record` abwarten).
4. **Erfolgs-Kriterien:**
   * Nach 5, 10 und 30 Sekunden läuft das Live-Bild im Player flüssig weiter (kein Einfrieren, kein Zurückspringen auf Sekunde 0).
   * Die Aufnahme wächst parallel im Download-Ordner an.
   * Keine erhöhte CPU-Last durch unkontrollierte Dateisystem-Scans.
