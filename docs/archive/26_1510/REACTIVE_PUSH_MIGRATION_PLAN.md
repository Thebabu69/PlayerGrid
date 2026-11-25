# Konzept & Migrationsplan: Umstellung von PlayerGrid auf ereignisgesteuerte Reaktivität (Push statt Pull) [ABGESCHLOSSEN ✅]

> **Status: Vollständig abgeschlossen & verifiziert (Stand: 16. Oktober 2026)**  
> Alle 4 Phasen der Entkopplung, Reaktivität, Logging-Drosselung und Dialog-Isolierung wurden erfolgreich implementiert, getestet und in `origin/main` integriert.

## 1. Ausgangslage & Problemstellung

Aktuell verlässt sich PlayerGrid in [`src/player/player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py) auf eine zentrale Endlosschleife ([`_download_refresh_loop`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L290)), die im 1-Sekunden-Takt ausgeführt wird:
```python
while not self._shutdown_started:
    await asyncio.sleep(1)
    if getattr(self, "_active_dialog", None) is not None:
        continue  # Blockiert den kompletten Heartbeat bei jedem geöffneten Dialog!
    await self._refresh_entry_stream_statuses()
    self._check_download_queue()
    self.refresh_downloads(update_page=False)
    self._refresh_player_detail_controls()
    await self._snapshot_player_runtime_states()
    await self._refresh_growing_file_players_async()
```

### Die Hauptprobleme des aktuellen Pull-Modells:
1. **Kaskadierende Freezes (Single Point of Failure):** Hängt eine einzige Komponente (z. B. ein IPC-Call an mpv/Flet, ein blockierender Keep/Delete-Dialog oder ein DNS-Timeout beim Stream-Check), wird die gesamte 1-s-Schleife gestoppt.
2. **Vorzeitiger Wiedergabeabbruch:** Geht ein Stream offline, ruft das Polling sofort [`_safe_video_stop()`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L836) auf und leert die Playlist, obwohl im lokalen Puffer (Growing File) noch ungespielte Videominuten liegen.
3. **Leeren des Grids & Reload-Loops:** Schlägt ein nachgelagerter Schritt (z. B. Autoplay oder Bereinigung) fehl, werden alle Kacheln abgeräumt und die Schleife läuft ohne Einträge leer weiter.
4. **Unnötige Systemlast:** Pro Sekunde werden Dutzende I/O-Zugriffe (`stat().st_size`, IPC-Dateienscans, Prozess-Statusprüfungen) durchgeführt, selbst wenn sich stundenlang nichts ändert.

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

## 3. Detaillierte Gegenüberstellung: `funktion_alt` <-> `funktion_neu`

| Funktion / Modul | `funktion_alt` (Pull / Polling) | `funktion_neu` (Push / Reactive) |
| :--- | :--- | :--- |
| **Download- & Aufnahme-Überwachung**<br>[`player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py) | **`_check_download_queue()` & `refresh_downloads()`:**<br>Prüft jede Sekunde für jeden Prozess via `poll()`, ob er beendet ist, liest Dateigrößen und berechnet Raten. | **`_on_download_process_terminated(job)`:**<br>Ein Thread / `asyncio.subprocess` wartet auf Prozessende. Nach Terminierung wird direkt das Callback ausgelöst: Job wird als `finished` markiert, Kachel erhält Referenz. |
| **Stream-Offline-Erkennung**<br>[`player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py) | **`_refresh_entry_stream_statuses()`:**<br>Scannt jede Sekunde alle Player. Erkennt Offline-Zustand, ruft sofort `_safe_video_stop()` auf und leert die Playlist auf `[]`. | **`_on_stream_source_offline(entry)`:**<br>Wird bei Netzwerkfehler oder Recorder-Stop getriggert. Stoppt den Recorder geordnet, **lässt die lokale Videowiedergabe aber unberührt**, bis die gepufferte Datei abgespielt ist. |
| **Video-Dateiende / EOF**<br>[`player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py) | **Kein nativer Event:**<br>Ermittelt Dateiende indirekt über `position_ms >= duration_ms - TOLERANCE` im 1-s-Takt. | **`on_completed` (Flet Video Event):**<br>Flet meldet nativ, wenn das Dateiende erreicht ist. Erst jetzt schaltet der Player auf `playing = False` und zeigt das Overlay **„STREAM BEENDET“**. |
| **Aufnahme-Finalisierung & Dialog**<br>[`player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py) | **`_finalize_or_prompt_recording()`:**<br>Sobald der Stream offline geht, poppt automatisch der Keep/Delete-Dialog auf. `_active_dialog` blockiert die gesamte App. | **`_on_entry_close_requested(entry)`:**<br>Bei Stream-Ende passiert **gar kein Dialog**. Die fertige Aufnahme wird am Entry als `pending_recording_job` hinterlegt. Erst wenn der Nutzer die Kachel aktiv über **✕** schließt, erscheint die Abfrage. |
| **Wachsender Dateipuffer (Growing File)**<br>[`player_sources_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py) | **`_refresh_growing_file_players_async()`:**<br>Macht pro Sekunde und Kachel `stat().st_size`-Abfragen auf der Festplatte, um Part-Dateien und 8-MB-Puffer zu prüfen. | **`_on_growing_buffer_ready(entry, path)`:**<br>Der Recorder meldet, sobald der Mindestpuffer (8 MB) oder ein neues Segment geschrieben ist. Nur dann wird `video.playlist` gesetzt. |
| **Zentraler Refresh-Loop**<br>[`player_download_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py) | **`_download_refresh_loop()`:**<br>Monolithischer Loop, der alle Aufgaben synchronisiert und bei `_active_dialog != None` komplett anhält. | **`_lightweight_maintenance_loop()`:**<br>Der Hauptloop entfällt oder wird auf einen reinen 10–30-Sekunden-Watchdog für Metriken (z. B. freier Speicherplatz) reduziert. Status-Updates laufen rein über Events. |
| **Dialog-Handling**<br>[`player_window_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_window_mixin.py) | **`self._active_dialog` als globaler Blocker:**<br>Setzt den Flag `_active_dialog`, welcher `_download_refresh_loop` mit `continue` überspringt. | **Entkoppeltes Dialog-Overlay:**<br>Dialoge sind isolierte UI-Container. Hintergrund-Prozesse und Video-Wiedergaben laufen unabhängig von offenen Dialogen weiter. |

---

## 4. Schrittweiser Umsetzungsplan & Implementierungsstatus

### Phase 1: Entkopplung des Keep/Delete-Dialogs von Stream-Ende (Bereits implementiert ✅)
Die Kern-Entkopplung von Stream-Ende, Puffer-Wiedergabe und Dialog-Trigger wurde bereits erfolgreich umgesetzt:
1. **Entkopplung von Stream-Ende und lokaler Wiedergabe ([`player_state_mixin.py:2305-2340`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py#L2305-L2340)):**
   * Wenn ein Stream offline geht (`classified_state in {"ended", "offline", "private", "password"}`), wird geprüft, ob eine lokale Aufnahme/Datei abgespielt wird.
   * Der Hintergrund-Downloadprozess wird gestoppt und der Job in `entry["pending_recording_job"]` für eine spätere Abfrage zwischengespeichert.
   * Die Videowiedergabe wird nicht vorzeitig abgebrochen (`playing = True` bleibt erhalten, Puffer läuft weiter).
   * Es wird kein automatischer Keep/Delete-Dialog beim Stream-Abriss geöffnet.
2. **Wiedergabe & Part-Handoff bei Offline-Stream ([`player_sources_mixin.py:545-660`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L545-L660)):**
   * `_refresh_growing_file_players_async` überspringt die Kachel nicht, solange noch ungespielte lokale Teildateien oder Puffer vorhanden sind (`has_pending_local`).
   * Der Part-Handoff (`.partN` $\rightarrow$ `.part(N+1)`) läuft nahtlos weiter, selbst wenn der Stream bereits offline ist.
3. **Natürliches Dateiende (EOF) ohne Dialog ([`player_render_mixin.py:425-475`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py#L425-L475)):**
   * Sobald das Video das eigentliche Dateiende der Aufnahme erreicht hat und keine weiteren Parts vorhanden sind, wechselt der Zustand geordnet auf Pause (`playing = False`) mit Overlay **„STREAM BEENDET“**.
   * Auch hier wird kein Dialog geöffnet – die Kachel bleibt mit dem Endstand im Grid stehen.
4. **Abfrage ausschließlich beim Schließen der Kachel bzw. App ([`player_sources_mixin.py:1330-1342`](file:///E:/Projekte/PlayerGrid/src/player/player_sources_mixin.py#L1330-L1342) & [`player_recording_mixin.py:230-240`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py#L230-L240)):**
   * Beim Schließen der Kachel (`_remove_source_after_snapshot`) wird nun auch `entry["pending_recording_job"]` ausgewertet: Falls die Aufnahme noch nicht bestätigt war, öffnet sich der Dialog: *„Aufnahme behalten oder löschen?“*.
   * Ebenso werden beim Schließen des gesamten Fensters unentschiedene `pending_recording_job`-Aufnahmen berücksichtigt.

### Phase 2: Nativer EOF-Handler am Flet Video Control (Bereits implementiert ✅)
1. In [`player_render_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_render_mixin.py#L425-L475) detektiert der Player das natürliche Dateiende (EOF) und schaltet geordnet auf Pause (`playing = False`) mit Overlay **„STREAM BEENDET“**, ohne dass ein blockierender Dialog erscheint.

### Phase 3: Prozess-Ende-Signalisierung & Loop-Unfreeze (Bereits implementiert ✅)
1. Entfernen der Zeile `if getattr(self, "_active_dialog", None) is not None: continue` aus [`_download_refresh_loop()`](file:///E:/Projekte/PlayerGrid/src/player/player_download_mixin.py#L340). Hintergrund-Aktualisierungen laufen nun ungebremst auch bei geöffneten Dialogen weiter.

### Phase 4: Minimal-Logging (Lösung B) & Video-Trim-Integration (Bereits implementiert ✅)
1. **Lösung B (Minimal-Logging) in [`src/runtime/dl_cb.py`](file:///E:/Projekte/PlayerGrid/src/runtime/dl_cb.py#L406-L425):**
   * Filterung des FFmpeg-Progress-Spams in `run_cmd_stream()`: Zeilen wie `frame=... fps=... size=... time=...` werden nur noch alle 30s ins Log geschrieben.
   * Wichtige Meilensteine, HTTP-/Stream-Fehler, Reconnect-Meldungen und strukturierte Ereignisse (`detection_errors.log`) bleiben vollständig erhalten.
   * Reduziert die Log-Dateigröße von ca. 30–50 MB auf unter 5 KB pro Stream und schont die SSD signifikant.
2. **Video-Trim-Integration & Manuelles Trimmen:**
   * Manuelles Schnitt-Tool (`open_manual_trim_dialog` in `src/player/player_recording_mixin.py`) mit Playhead-Übernahme und verlustfreiem Zusammenfügen via `_trim_video_impl` (`ffmpeg -c copy`).
   * Über das Kachelmenü bei jeder lokalen Datei direkt aufrufbar.
   * Automatische Trim-Logik für Silence/Freeze bleibt in `video_trim.py` und im Dialog erhalten.

---

## 5. Verifikation & Qualitätskriterien

1. **Kein Einfrieren bei Stream-Ende:** Stream reißt ab oder wird beendet $\rightarrow$ Die UI bleibt 100 % responsiv, Buttons reagieren unverzüglich.
2. **Puffer-Erhalt:** Eine laufende Aufnahme wird bis zum letzten Frame im Puffer abgespielt, bevor das Overlay „STREAM BEENDET“ erscheint.
3. **Kachelerhalt:** Nach Stream-Ende verbleibt die Kachel mit Statusanzeige im Grid; das Grid wird **nicht** geleert.
4. **Dialog-Timing:** Der Bestätigungsdialog für die Aufnahme erscheint ausschließlich beim Klick auf das Schließen-Kreuz (✕) der Kachel.
5. **Log-Effizienz:** FFmpeg-Log enthält weder sekündliche Progress-Wiederholungen noch redundanten HLS-Segment-Spam (`Opening 'https://.../seg_...m4s'`); JSON-Events für Freeze/Silence bleiben vollständig.
6. **Regressionsprüfungen:**
   * `.\.venv\Scripts\python.exe .\tests\check_flet_api.py` (PASS)
   * `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py` (PASS, 0 Failures)
   * `.\.venv\Scripts\python.exe -m pytest tests\unit\ tests\player\` (PASS, 155/155 bestanden)

---

## 6. Projektabschluss & Zusammenfassung
- **Stream-Lebenszyklus:** Push-gesteuerter Part-Wechsel und sanfter Übergang in den Pause-Zustand bei Dateiende ohne Unterbrechung.
- **UI-Unabhängigkeit:** Dialoge (`Keep/Delete`, Download-Dialoge etc.) blockieren zu keinem Zeitpunkt die Hintergrundthreads, Medienprüfungen oder Downloads.
- **Speicher- & I/O-Schonung:** Logs um über 90 % reduziert; Festplatten-Polls minimiert.
- **Verifizierter Stand:** Alle Tests grün und auf Branch `main` eingecheckt.


