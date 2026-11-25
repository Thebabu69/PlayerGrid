# Konzept & Migrationsplan: Umstellung von PlayerGrid auf ereignisgesteuerte Reaktivität (Push statt Pull)

> **Status (aktueller Codeabgleich):** Die Migration ist teilweise umgesetzt.
> `_download_refresh_loop()` läuft mit einem 5-Sekunden-Takt für IPC,
> Warteschlange und UI-Fallback. Snapshot-/Statusprüfungen laufen in einem
> getrennten, ebenfalls begrenzten Runtime-Fallback; Growing-Dateien werden
> zusätzlich ereignisnah aktualisiert und global höchstens alle 30 Sekunden
> geprüft (außer nahe Part-EOF). Ein Prozess-Ende-Watcher ergänzt den Pfad. Der frühere
> `_active_dialog`-Blocker ist entfernt. Die Matrix unten trennt aktuelle
> Implementierung von offenen Zielzuständen; die detaillierten Abschnitte
> darunter bleiben Entwurf, soweit sie nicht ausdrücklich als umgesetzt
> markiert sind.

| Phase | Aktueller Stand | Offen |
| --- | --- | --- |
| 1. Dialog vom Stream-Ende entkoppeln | `pending_recording_job` und Dialog beim Kartenabschluss sind implementiert. | Asynchronen Keep/Delete-Close-Pfad und Dispatch-Fehlerfall aus Schritt 1 des [Umsetzungsplans](../active/UMSETZUNGSPLAN.md#schritt-1) real abnehmen. |
| 2. Nativer EOF-Handler | `on_complete` ist am Player-Control verdrahtet; Status/Overlay werden für die betroffene Karte aktualisiert. | Echte Fensterabnahme ergänzend zu den automatisierten Zustandsprüfungen. |
| 3. Prozess-Ende-Push | Prozess-Ende-Watcher aktualisiert beendete Jobs unmittelbar; Segmentereignisse dispatchen gezielt die betroffene Growing-Kachel. | Der 5-s-IPC/UI-Loop ist vom Runtime-Fallback getrennt. Snapshot-/Streamstatus-Prüfungen laufen weiterhin separat mit 250-ms-Zeitgrenze; der globale Growing-Fallback ist auf 30 s gedrosselt (1 s nahe Part-EOF). `_active_dialog`-Blocker ist kein offener Punkt mehr. |
| 4. Logging und Trim | FFmpeg-Progress-Filterung und strukturierte Detection-Events sind vorhanden; der Trimmer kann separat gestartet werden. | Keine integrierte Keep/Delete-Option „Speichern & Trimmen“; die automatische Dialogintegration ist nicht umgesetzt. |

**Reconnect bleibt davon getrennt:** Die Wiederholungen sind begrenzt
(aktuell bis zu drei Versuche mit 5/10/20 Sekunden Backoff). Eine vollständige
Push-Migration würde diese Retry-Policy nicht automatisch entfernen und ist
für sich allein kein Beleg dafür, dass keine Reconnect-Schleifen oder anderen
Laufzeitprobleme mehr auftreten. Ein Fehler, bei dem sowohl `page.run_task` als
auch der Event-Loop-Fallback scheitern und `check_running` gesetzt bleibt, ist
als eigener offener Dispatch-/UI-Thread-Prüfpunkt im [Umsetzungsplan](../active/UMSETZUNGSPLAN.md#code-review-nacharbeiten-2026-11-06) festgehalten.

## 1. Ausgangslage & Problemstellung

Aktuell verlässt sich PlayerGrid in [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py) auf eine zentrale Endlosschleife ([`_download_refresh_loop`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L290)), die im 5-Sekunden-Fallback-Takt ausgeführt wird:

```python
while not self._shutdown_started:
    await asyncio.sleep(5)
    self._check_download_queue()
    if has_active_downloads:
        self.refresh_downloads(update_page=False)
    self._refresh_player_detail_controls()
```

Snapshot-/Streamstatus-Abfragen laufen separat über
`_player_runtime_fallback_loop()` und sind jeweils auf 250 ms begrenzt.
Growing-Segment- und Prozessendeereignisse dispatchen gezielt die betroffene
Kachel; der globale Growing-Fallback ist gedrosselt. Die Trennung hält
IPC-/Download-UI-Arbeit unabhängig von Player-Abfragen, entfernt diese
Fallbacks aber nicht vollständig.

### Die Hauptprobleme des aktuellen Pull-Modells

1. **Kaskadierende Freezes (Single Point of Failure):** Hängt eine einzige Komponente (z. B. ein IPC-Call an Flet oder ein Dateidauer-Probe), darf der 5-s-Fallback nicht auf unbestimmte Zeit auf diese Komponente warten.
2. **Vorzeitiger Wiedergabeabbruch:** Geht ein Stream offline, ruft das Polling sofort [`_safe_video_stop()`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L836) auf und leert die Playlist, obwohl im lokalen Puffer (Growing File) noch ungespielte Videominuten liegen.
3. **Leeren des Grids & Reload-Loops:** Schlägt ein nachgelagerter Schritt (z. B. Autoplay oder Bereinigung) fehl, werden alle Kacheln abgeräumt und die Schleife läuft ohne Einträge leer weiter.
4. **Unnötige Systemlast:** Auch ein 5-s-Fallback soll keine vollständigen Snapshot-/Growing-Scans erzwingen, wenn sich nichts geändert hat.

---

## 2. Zielarchitektur: Das reaktive Push-Modell

Im neuen Modell werden Statusänderungen **nur noch dann verarbeitet, wenn tatsächlich ein Ereignis eintritt**:

```mermaid
flowchart TD
    subgraph Ereignisquellen["Ereignisquellen (Push-Produzenten)"]
        Proc["Recorder-Prozess / Subprocess<br>(ffmpeg / dl_cb)"]
        FletVideo["Flet Video Engine<br>(Flutter / mpv Events)"]
        UserAction["Benutzerinteraktion<br>(Klick auf ✕, Play, Mute)"]
    end

    subgraph EventHub["Reaktive Signalverarbeitung"]
        E1["on_process_exit(job)"]
        E2["on_segment_appended(job, path, size)"]
        E3["on_video_completed(entry_id)"]
        E4["on_video_error(entry_id, error)"]
        E5["on_close_clicked(entry_id)"]
    end

    Proc -->|Prozess beendet| E1
    Proc -->|Neues Segment fertig| E2
    FletVideo -->|Dateiende / EOF erreicht| E3
    FletVideo -->|Stream abgerissen| E4
    UserAction -->|Klick Schließen| E5

    subgraph Reaktionen["Gezielte Kachel-Aktualisierung (ohne globalen Loop)"]
        R1["job.state = 'finished'<br>pending_recording_job am Entry vermerken"]
        R2["Pufferstatus aktualisieren & Playlist weiterleiten"]
        R3["Overlay 'STREAM BEENDET' einblenden<br>playing = False (Kachel bleibt stehen!)"]
        R4["Reconnect 1..3 Countdown starten"]
        R5["Keep/Delete Dialog nur für DIESE Kachel öffnen"]
    end

    E1 --> R1
    E2 --> R2
    E3 --> R3
    E4 --> R4
    E5 --> R5
```

---

## 3. Detaillierte Gegenüberstellung: historische Pull-Beschreibung <-> Push-Zielbild

Die linke Spalte dokumentiert frühere Problembeschreibungen und ist kein vollständiger Ist-Bericht. Der aktuelle Stand ist in der rechten Spalte der Statushinweise oben bzw. in den ausdrücklich mit **„Aktueller Stand“** markierten Zeilen festgehalten.

| Funktion / Modul | Historische Pull-Beschreibung (nicht als aktueller Ist-Stand lesen) | Push-Zielbild (Entwurf) |
| :--- | :--- | :--- |
| **Download- & Aufnahme-Überwachung**<br>[`player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py) | **`_check_download_queue()` & `refresh_downloads()`:**<br>Prüft jede Sekunde für jeden Prozess via `poll()`, ob er beendet ist, liest Dateigrößen und berechnet Raten. | **`_on_download_process_terminated(job)`:**<br>Ein Thread / `asyncio.subprocess` wartet auf Prozessende. Nach Terminierung wird direkt das Callback ausgelöst: Job wird als `finished` markiert, Kachel erhält Referenz. |
| **Stream-Offline-Erkennung**<br>[`player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py) | **`_refresh_entry_stream_statuses()`:**<br>Scannt jede Sekunde alle Player. Erkennt Offline-Zustand, ruft sofort `_safe_video_stop()` auf und leert die Playlist auf `[]`. | **`_on_stream_source_offline(entry)`:**<br>Wird bei Netzwerkfehler oder Recorder-Stop getriggert. Stoppt den Recorder geordnet, **lässt die lokale Videowiedergabe aber unberührt**, bis die gepufferte Datei abgespielt ist. |
| **Video-Dateiende / EOF**<br>[`player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py) | **Kein nativer Event:**<br>Ermittelt Dateiende indirekt über `position_ms >= duration_ms - TOLERANCE` im 1-s-Takt. | **`on_completed` (Flet Video Event):**<br>Flet meldet nativ, wenn das Dateiende erreicht ist. Erst jetzt schaltet der Player auf `playing = False` und zeigt das Overlay **„STREAM BEENDET“**. |
| **Aufnahme-Finalisierung & Dialog**<br>[`player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py) | **Aktueller Stand:**<br>Abgeschlossene Jobs können als `pending_recording_job` am Eintrag hinterlegt werden; Keep/Delete-Aktionen werden über die Recording- und Close-Flows verarbeitet. Ein globaler `_active_dialog`-Blocker im Refresh-Loop besteht nicht. | **Ziel dieses Entwurfs:**<br>Aufnahme-Finalisierung und UI-Dialoge weiter entkoppeln; die genaue Dialogpolitik muss an den aktuellen Produktanforderungen ausgerichtet werden. |
| **Wachsender Dateipuffer (Growing File)**<br>[`player_sources_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py) | **`_refresh_growing_file_players_async()`:**<br>Macht pro Sekunde und Kachel `stat().st_size`-Abfragen auf der Festplatte, um Part-Dateien und 8-MB-Puffer zu prüfen. | **`_on_growing_buffer_ready(entry, path)`:**<br>Der Recorder meldet, sobald der Mindestpuffer (8 MB) oder ein neues Segment geschrieben ist. Nur dann wird `video.playlist` gesetzt. |
| **Zentraler Refresh-Loop**<br>[`player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py) | **Aktueller Stand:**<br>`_download_refresh_loop()` läuft im 5-s-Takt für IPC, Warteschlange und UI-Fallback. Ein separater, begrenzter Runtime-Fallback prüft Playerstatus; Growing-Segmente und Prozessende dispatchen gezielt betroffene Einträge. | **Ziel dieses Entwurfs:**<br>Polling weiter reduzieren und Statusänderungen soweit möglich ereignisgesteuert verarbeiten. |
| **Dialog-Handling**<br>[`player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py) | **Aktueller Stand:**<br>Der Loop enthält keinen `_active_dialog`-`continue`-Blocker mehr. | **Ziel dieses Entwurfs:**<br>Dialoge und Hintergrundarbeit entkoppelt halten; der zuvor behauptete globale Dialog-Blocker ist bereits beseitigt. |

---

## 4. Schrittweiser Umsetzungsplan

### Phase 1: Entkopplung des Keep/Delete-Dialogs von Stream-Ende (Sofortige Stabilität)

1. In [`_dispatch_finalize_recording_task()`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L2104) den automatischen Dialog-Aufruf entfernen. Stattdessen den beendeten Job im Player-Entry speichern:

   ```python
   entry["pending_recording_job"] = stopped_job
   ```

2. Das vorzeitige Leeren der Video-Playlist bei Stream-Ende in [`_async_reconnect_stream_task()`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L2315) deaktivieren, sofern der Player eine lokale Aufnahme abspielt.
3. In [`_remove_source_after_snapshot()`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L1273) bzw. beim Klick auf den Schließen-Button (✕) prüfen, ob ein `pending_recording_job` vorliegt, und erst dort den Dialog triggern.

### Phase 2: Nativer EOF-Handler am Flet Video Control

1. Beim Erstellen des Video-Controls in [`player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py) den Event-Handler `on_completed` verdrahten:

   ```python
   video.on_completed = lambda _e, eid=entry_id: self._on_player_video_completed(eid)
   ```

2. Die Methode `_on_player_video_completed(entry_id)` implementieren:
   * Setzt `player_state["playing"] = False`.
   * Blendet das Overlay **„STREAM BEENDET“** auf der betroffenen Kachel ein.
   * Lässt alle anderen Kacheln und das Layout unberührt.

### Phase 3: Prozess-Ende-Signalisierung (Push) für Recorder

1. In [`src/download/`](file:///E:/Projekte/PlayerGrid/src/download) bzw. im Prozess-Manager nach Beendigung des `ffmpeg`/`yt-dlp`-Prozesses eine Notification direkt an den registrierten Callback senden, statt auf den 1-s-Scan zu warten.
2. Entfernen der Zeile `if getattr(self, "_active_dialog", None) is not None: continue` aus [`_download_refresh_loop()`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L340).

### Phase 4: Minimal-Logging (Lösung B) & Video-Trim-Integration

1. **Lösung B (Minimal-Logging) in [`src/runtime/dl_cb.py`](file:///E:/Projekte/PlayerGrid/src/runtime/dl_cb.py):**
   * Filterung des FFmpeg-Progress-Spams in `run_cmd_stream()`: Zeilen wie `frame=... fps=... size=... time=...` werden nicht mehr zigmal pro Sekunde in die Log-Datei geschrieben.
   * Wichtige Meilensteine, HTTP-/Stream-Fehler, Reconnect-Meldungen und strukturierte Ereignisse (`detection_errors.log`) bleiben vollständig erhalten.
   * Reduziert die Log-Dateigröße von ca. 30–50 MB auf unter 5 KB pro Stream und schont die SSD signifikant.
2. **Video-Trim-Integration:**
   * `video_trim.py` liest strukturierte JSON-Events (`silence_detected`, `freeze_detected`) aus `data/download_errors.log`.
   * Da diese Detection-Events unabhängig vom `frame=`-Stream geschrieben werden, bleibt die Video-Trim-Erkennung voll intakt.
   * **Erweiterung im Keep-/Delete-Dialog:** Wenn für die Aufnahme Standbild-/Stille-Ereignisse in `download_errors.log` vorliegen, wird im Dialog eine dritte Option angeboten: **„Speichern & Trimmen“** (führt automatisch [`_trim_recording_task()`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py#L978) aus).

---

## 5. Verifikation & Qualitätskriterien

1. **Kein Einfrieren bei Stream-Ende:** Stream reißt ab oder wird beendet $\rightarrow$ Die UI bleibt 100 % responsiv, Buttons reagieren unverzüglich.
2. **Puffer-Erhalt:** Eine laufende Aufnahme wird bis zum letzten Frame im Puffer abgespielt, bevor das Overlay „STREAM BEENDET“ erscheint.
3. **Kachelerhalt:** Nach Stream-Ende verbleibt die Kachel mit Statusanzeige im Grid; das Grid wird **nicht** geleert.
4. **Dialog-Timing:** Der Bestätigungsdialog für die Aufnahme erscheint ausschließlich beim Klick auf das Schließen-Kreuz (✕) der Kachel.
5. **Log-Effizienz:** FFmpeg-Log enthält keine sekündlichen Progress-Wiederholungen mehr; JSON-Events für Freeze/Silence bleiben vollständig.
6. **Regressionsprüfungen:**
   * `.\.venv\Scripts\python.exe .\tests\check_flet_api.py`
   * `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py`
   * `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py`
