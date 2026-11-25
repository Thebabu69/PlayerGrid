# Implementierungsplan: AV-Sync Optimierung, EOF-Overlay Entkopplung & Erweiterte Trimfunktion

## 1. Goal Description & Aktueller Umsetzungsstatus

Dieses Vorhaben adressiert konkrete Qualitäts-, Resilience- und Funktionsanforderungen:

1. **Audio/Video-Synchronisation beim HLS-Muxing:** ✅ **UMGESETZT & VERIFIZIERT**
   - `-fflags +genpts+discardcorrupt` und `-af aresample=async=1000:min_hard_comp=0.100000:first_pts=0` in `hls_download.py` aktiv.
2. **Entkoppeltes Statusoverlay bei Stream-Offline / Private Show (Punkt 4):** ✅ **UMGESETZT & VERIFIZIERT**
   - Wenn der Stream offline geht oder in eine Private Show wechselt, während eine lokale Aufnahme oder ein Puffer noch aktiv abgespielt wird (`playing == True`), wird kein blockierendes Vollbild-Overlay über das Video gelegt.
   - Kachel-Kopfzeile zeigt dezenten Status-Marker `LIVE ➔ OFFLINE` (bzw. `LIVE ➔ PRIVATE`).
   - Erst bei tatsächlichem Dateiende (EOF) wird das finale Statusoverlay `STREAM BEENDET` eingeblendet.
3. **Erweiterte Trimfunktion (Punkt 5):** ✅ **UMGESETZT & VERIFIZIERT**
   - Beliebig viele Schnitt-Marker (Anfang / Ende) mit dynamischer Zeilenverwaltung.
   - Modus-Auswahl: *„Ausgewählte Bereiche entfernen“* oder *„Nur ausgewählte Bereiche behalten“* (inkl. Invertierung).
   - Übernahme der aktuellen Abspielposition per Klick auf das Timer-Icon.
   - Verlustfreier Stream-Copy-Export via FFmpeg ohne Neukodierung.
4. **Auto-Reconnect bei Netzwerkwiederkehr & Chaos-Resilienz:** ✅ **UMGESETZT & VERIFIZIERT**
   - Backoff-Phasen 1 bis 3 (5s/10s/20s) bei transienten Netzwerkabbrüchen, sofortiger geordneter Stop bei terminalem Stream-Offline, Reconnection-Wiederherstellung mit Zähler-Reset (`tests/player/test_reconnect_resilience.py`).
5. **Kachel-Zoom / Vollbild per Doppelklick (`on_double_tap`):** ✅ **UMGESETZT & VERIFIZIERT**
   - Doppelklick auf die Kachel schaltet sofort in den Vollbildmodus für diesen Slot (`_toggle_window_fullscreen(entry_id)`), ein erneuter Doppelklick kehrt zur Grid-Ansicht zurück.
6. **Visueller Audio-Indikator (Aktiv-Ton-Anzeige):** ✅ **UMGESETZT & VERIFIZIERT**
   - Sichtbares Lautsprechersymbol im Kachel-Header (`muted == False` & `volume > 0`); Vertragstests in `tests/player/test_audio_focus_contracts.py`.
7. **Download-Segment-Zusammenführung (Auto-Concat für Mehrfachparts):** ✅ **UMGESETZT & VERIFIZIERT**
   - 1-Klick-Button *„X Teile zusammenfügen“* im Behalten-Dialog via FFmpeg Concat Demuxer (`-c copy`) zu einer sauberen Gesamtdatei. Getestet in `tests/player/test_recording_concat.py`.
8. **Globaler Mute / "Audio Solo" (Ein-Klick-Fokus auf einen Tonkanal):** ✅ **UMGESETZT & VERIFIZIERT**
   - `_audio_solo_player(entry_id)` schaltet sofort den Zielslot laut und alle anderen Slots stumm (`Alt` + Klick).
9. **"Stream Health"-Indikator & Push-gesteuerter Stall-Watchdog:** ✅ **UMGESETZT & VERIFIZIERT**
   - Kleiner farbiger Punkt im Header (🟢 Grün: Chunks/Frames fließen; 🟡 Gelb: Buffer-Warnung / Reconnect; 🔴 Rot: Stall > 8s / Offline -> 1-Klick Reload oder Auto-Reconnect).
   - Zustands- und eventgesteuert in `_sync_player_stream_health()` ohne Polling-Thread; Reset von `stalled_since` bei Reconnection. Verifiziert in `tests/player/test_stream_health_indicator.py`.
10. **Ressourcen- & Bandbreiten-Sparmodus bei Fensterminimierung:** ✅ **UMGESETZT & VERIFIZIERT**
    - Wenn das Player-Fenster minimiert ist (`_is_minimize_event`: `window_event: minimize`), wird das Video-Playback in aktiven Kacheln pausiert (`minimized_paused = True`).
    - Laufende Hintergrund-Downloads und -Aufnahmen (`active_downloads` / `dl_cb.py` / FFmpeg) laufen unberührt mit voller Geschwindigkeit weiter!
    - Beim Wiederherstellen (`_is_restore_event`: `window_event: restore`): Sofortiger automatischer Playback-Resume der zuvor pausierten Kacheln. Verifiziert in `tests/player/test_window_minimize_throttle.py`.
11. **Roadmap für spätere Phasen (bereits im Code vorbereitet):**
    - **Optische Thumbnail-Vorschau in Zeitleiste**: Nutzung von schnellen gecachten Keyframes.
    - **Schnittmarken via Silence & Freeze Detection**: Nutzung der vorhandenen Routinen in `src/runtime/video_trim.py` und `dl_cb.py`.

---

## 2. Analyse: Audio/Video-Synchronisation beim Muxen getrennter HLS-Streams

### Ist-Zustand in `src/runtime/hls_download.py`

```python
command = [
    ffmpeg_path or resolve_command("ffmpeg"),
    "-hide_banner", "-loglevel", "info", "-y",
    "-rw_timeout", "15000000",
    "-fflags", "+genpts+discardcorrupt",
    "-i", video_url,
]
if audio_url:
    command.extend([
        "-rw_timeout", "15000000", 
        "-i", audio_url, 
        "-map", "0:v:0", 
        "-map", "1:a:0", 
        "-af", "aresample=async=1000:min_hard_comp=0.100000:first_pts=0",
        "-avoid_negative_ts", "make_zero", 
        "-c:v", "copy", 
        "-c:a", "aac", 
        "-movflags", "+frag_keyframe+empty_moov+default_base_moof", 
        str(target)
    ])
```

---

## 3. Architektur & Komponenten-Design

```mermaid
flowchart TD
    subgraph Stream_Lifecycle [Stream Offline / Private Event]
        A["StreamReconnectManager stellt fest:<br/>Stream offline oder private"] --> B{"Läuft lokale Wiedergabe?<br/>(playing == True & Puffer/Aufnahme vorhanden)"}
        B -->|Ja| C["Marker im Player-Header setzen:<br/>media_type_badge zeigt 'LIVE ➔ OFFLINE'<br/>Kein Vollbild-Overlay!"]
        B -->|Nein| D["Sofortiges Statusoverlay:<br/>'STREAM OFFLINE'"]
        C --> E["Wiedergabe läuft bis Part/EOF"]
        E --> F["_resume_growing_video_after_eof stellt EOF fest"]
        F --> G["Wiedergabe stoppt geordnet &<br/>Statusoverlay 'STREAM BEENDET' wird sichtbar"]
    end

    subgraph Video_Trim [Erweiterter Video-Trimmer]
        H["Button 'Video manuell trimmen'"] --> I["Dialog öffnet sich"]
        I --> J["Marker-Liste:<br/>Intervalle (Start - Ende)<br/>'Position übernehmen' Button"]
        J --> K["Modus-Auswahl:<br/>1. Abschnitte entfernen<br/>2. Abschnitte behalten"]
        K --> L["calculate_remove_intervals() & _trim_video_impl()"]
        L --> M["Verlustfreier Concat-Schnitt via ffmpeg -c copy"]
        M --> N["Gespeicherte Datei: *_trimmed.mp4"]
    end

    subgraph Concat_Parts [Download-Segment-Zusammenführung]
        O["Behalten-Dialog bei > 1 Part-Dateien"] --> P["Button: 'X Teile zusammenfügen'"]
        P --> Q["concat_video_parts(parts, output_file)"]
        Q --> R["FFmpeg Concat Demuxer (-c copy)"]
        R --> S["Bereinigung der Zwischen-Parts & Update der Grid-Quellen"]
    end
```

---

## 4. Verification Plan

### Automated Tests

1. **AV-Sync Argumenten-Test (`tests/verify_player_grid.py`):**
   ```powershell
   .\.venv\Scripts\python.exe .\tests\verify_player_grid.py
   ```

2. **Trim-Intervall Invertierungs- und Mehrfachauswahl-Test (`tests/player/test_manual_trim.py`):**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_manual_trim.py
   ```

3. **Offline-Overlay-Entkopplungs-Test (`tests/player/test_stream_lifecycle.py`):**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_stream_lifecycle.py
   ```

4. **FFmpeg Concat & Trim Integrationstest (`tests/runtime/test_video_trim_integration.py`):**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/runtime/test_video_trim_integration.py
   ```

5. **Multi-Stream Audio-Vertragstests (`tests/player/test_audio_focus_contracts.py`):**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_audio_focus_contracts.py
   ```

6. **Reconnect-Chaos-Simulation (`tests/player/test_reconnect_resilience.py`):**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_reconnect_resilience.py
   ```

7. **Auto-Concat für Mehrfachparts Test (`tests/player/test_recording_concat.py`):**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_recording_concat.py
   ```

8. **Fensterminimierung-Drosselung & Download-Integrität (`tests/player/test_window_minimize_throttle.py`):**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_window_minimize_throttle.py
   ```

9. **Gesamter Verifier:**
   ```powershell
   .\.venv\Scripts\python.exe .\tests\verify_player_grid.py
   ```
