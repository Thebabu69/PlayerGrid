# Architektur- & Implementierungsplan: Modulare Entflechtung von `src/`

## 1. Ausgangslage & Zielsetzung

**Status (2026-11-06):** Dieser Entwurf ist weiterhin unverbindlich und kein Nachweis eines abgeschlossenen Refactorings. Die Größenangaben der Mixins sind ein Snapshot vom 2026-10-27 und vor einer Umsetzung neu zu erheben. Aktueller Verifikationsstand und offene Testbefunde stehen in [`docs/active/UMSETZUNGSPLAN.md`](../active/UMSETZUNGSPLAN.md); alte Testzahlen werden hier nicht fortgeschrieben.

1. **`src/player/player_download_mixin.py` (148,182 Bytes / 2,979 Zeilen; Stand 2026-10-27)**
2. **`src/ui/player_render_mixin.py` (115,862 Bytes / 2,385 Zeilen; Stand 2026-10-27)**

Ziel dieses Plans ist die schrittweise, risikoarme Zerlegung dieser Mixins in spezialisierte, eigenständig testbare Service- und Helper-Module analog zu bereits vorhandenen Auslagerungen wie `player_card_builder.py`, `download_panel_builder.py`, `growing_file_manager.py`, `hls_stream_resolver.py`, `download_process_launcher.py` und `stream_reconnect_manager.py`. Die unten vorgeschlagenen Zielmodule sind nicht alle vorhanden; vor einer Umsetzung muss der Plan gegen den aktuellen Modulbestand und die bereits ausgelagerte Funktionalität abgeglichen werden.

---

## 2. Architektur-Prinzipien & Leitplanken

> [!IMPORTANT]
> **Keine Breaking Changes am Mixin-Interface:**
> Die Hauptklasse `PlayerGridFlet` (`src/player/player_grid.py`) behält ihre öffentliche und interne Methoden-Signatur bei. Die Mixins delegieren die Logik an die neuen Service-Module (`thin wrapper`), sodass keine bestehenden Tests, Mixin-MRO-Ketten oder UI-Aufrufer brechen.

> [!TIP]
> **Strikte Non-blocking UI & MRO-Integrität:**
> Alle I/O- und Dateisystem-Operationen verbleiben zwingend in `asyncio`-Tasks bzw. `asyncio.to_thread`. Alle mixin-übergreifenden Abhängigkeiten werden im `TYPE_CHECKING`-Block dokumentiert.

---

## 3. Architektur-Übersicht & Phasen

```mermaid
flowchart TD
    subgraph Phase1["Phase 1: Download & File Service Entflechtung"]
        DL_Mixin["src/player/player_download_mixin.py"]
        FileOps["src/downloader/download_file_ops.py<br/>(Retry Unlink, Rename, File Locks)"]
        Metrics["src/downloader/download_metrics_formatter.py<br/>(Formatierung, Status-Mapping, Duration Probe)"]
        DL_Mixin --> FileOps
        DL_Mixin --> Metrics
    end

    subgraph Phase2["Phase 2: UI-Events & Audio/Video Controller Entflechtung"]
        Render_Mixin["src/ui/player_render_mixin.py"]
        AudioCtrl["src/ui/player_audio_controller.py<br/>(Solo, Mute, Volume Fades, Hover-Audio)"]
        DurationCtrl["src/ui/player_duration_tracker.py<br/>(Growing Monitor, EOF Recovery, Position Updates)"]
        Render_Mixin --> AudioCtrl
        Render_Mixin --> DurationCtrl
    end

    subgraph Phase3["Phase 3: Push-Event Vorbereitung (Poller-Entlastung)"]
        Poller["_download_refresh_loop"]
        EventSignals["src/runtime/event_dispatcher.py<br/>(Entlastung 1s-Loop durch Signal-Handler)"]
        Poller -.-> EventSignals
    end
```

---

## 4. Detaillierte Arbeitspakete

### Phase 1: Entflechtung von `src/player/player_download_mixin.py`

#### 1.1 `src/downloader/download_file_ops.py` (Neu)

Auslagerung aller wiederholenden, asynchronen Dateioperationen und Schutzmechanismen:

* `_unlink_path_with_retries_async(path, max_retries, delay)`
* `_rename_path_with_retries_async(src, dst, max_retries, delay)`
* `_stop_players_for_file_async(file_path)`
* `_find_recording_files(base_path)` (Part-Segment-Erkennung)
* **Vorteil:** Schützt vor Dateisperren (`mpv-2.dll`), isoliert testbar ohne komplettes `PlayerGridFlet`-Mockup.

#### 1.2 `src/downloader/download_metrics_formatter.py` (Neu)

Auslagerung der Status-, Progress- und Metrik-Aggregation:

* Formatierung von Download-Fortschritten, Geschwindigkeiten (`B/s` ➔ `MB/s`), verbleibender Zeit und Status-Badges.
* Extraktion der `probe_duration`-Hintergrundlogik.

#### 1.3 `src/player/player_download_mixin.py` (Anpassung)

* Ersetzt die ausgelagerten Implementierungen durch schlanke Delegationsaufrufe an die neuen Module.
* Reduziert die Dateigröße um ca. 35–45 % (~1.000–1.400 Zeilen).

---

### Phase 2: Entflechtung von `src/ui/player_render_mixin.py`

#### 2.1 `src/ui/player_audio_controller.py` (Neu)

Zentrale Bündelung der Multi-Stream-Audio-Logik:

* `toggle_player_mute()`, `audio_solo_player()`, `apply_master_volume_scaling()`.
* Hover-Lautstärkeregelung (`on_scroll`), Proportionale Lautstärkeberechnung ($V_{\text{eff}} = V_{\text{tile}} \cdot V_{\text{master}} / 100$).

#### 2.2 `src/ui/player_duration_tracker.py` (Neu)

Zuständig für Zeit-, Playhead- und Duration-Überwachung:

* `_on_player_video_duration_change()`, `_on_player_video_position_change()`.
* `_monitor_growing_duration()`, `_cancel_growing_monitor()`, `_resume_growing_video_after_eof()`.

#### 2.3 `src/ui/player_render_mixin.py` (Anpassung)

* Delegiert Audio- und Duration-Tracking an die Controller.
* Fokussiert sich künftig rein auf das Flet-Control-Rendering und Layout-Updates.
* Reduziert die Dateigröße um ca. 30–40 % (~800–1.000 Zeilen).

---

## 5. Verifikationsplan

### Automatisierte Tests

Nach jedem Teilschritt wird die bestehende Testsuite ausgeführt, um absolute Regressionsfreiheit zu garantieren:

1. **Gezielte Modultests:**

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/player/test_download_panel_builder.py tests/player/test_player_download_mixin.py
   .\.venv\Scripts\python.exe -m pytest tests/player/test_audio_focus_contracts.py tests/player/test_packet1_player_card_controls.py
   ```

2. **Unit- & Integrationsverifier:**

   ```powershell
   .\.venv\Scripts\python.exe .\tests\verify_player_grid.py
   ```

3. **Flet API-Integritätscheck:**

   ```powershell
   .\.venv\Scripts\python.exe .\tests\check_flet_api.py
   ```

4. **Vollständige Pytest-Suite:**

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/
   ```

### Manuelle Verifikation

* Start der Desktop-App via `powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1`.
* Überprüfung: Multi-Stream Playback, Audio Solo/Mute, Download starten & stoppen, Trimmer öffnen.
