# PlayerGrid – Log-Analyse & Testplan (Sessions vom 09.11.2026)

## 1. Zusammenfassung der Erkenntnisse aus den Logs

| Problem | Log & PID | Ursache & Auswirkung |
| :--- | :--- | :--- |
| **21,1 s UI-Freeze beim Seek** | `player.log` (PID 65164) | `snapshot_player_runtime_states` (21.105 ms von 21.106 ms Gesamtzyklus) läuft synchron während eines laufenden Seeks (`seek_watchdog_reset` -> `seek_failed`) und blockiert den Event-Loop komplett. |
| **Stall-Fehlalarme im Sekundentakt** | `player.log` (PID 65164) | `stall_started` feuert jede Sekunde trotz `video_reports_playing: true` oder sauber steigender `position_ms` (583 -> 101683). Die Stall-Logik wertet falsche Zustandsfelder aus oder reagiert auf `position_ms == 0` bei Streams ohne Duration/Position. |
| **Zombie-Refresh-Loop (6 Min.)** | `window_event.log` + `player.log` (PID 38612) | Nach `minimized` wird die Flet-Session zerstört, aber `download_refresh` fängt `RuntimeError: An attempt to fetch destroyed session.` ab, ohne die Schleife abzubrechen – es folgen hunderte Fehler pro Minute in `page_update`. |
| **Doppeltes Restore-Resume** | `window_event.log` (PID 23544) | `focus` und `restore` feuern in derselben Sekunde und rufen `resume_minimized_players` zweimal hintereinander auf (Race Condition / doppeltes Play-Kommando). |
| **NVENC-Abbruch ohne Fallback & stiller Exit** | `system_resilience.log` (PID 3236) / PID 65428 | `h264_nvenc` scheitert mit Exit-Code `-28` (4294967268) ohne `libx264`-Fallback; PID 65428 bricht nach `minimized` bei 13 aktiven Downloads ohne Shutdown-Log ab. |

---

## 2. Notwendige Änderungen für sinnvolle Tests & aussagekräftige Ergebnisse

### A. Produktionscode (testbare Zustände & sauberes Abbruchverhalten)
1. **`download_refresh`-Loop (Abbruchbedingung + Seek-Schutz):**
   - Bei `RuntimeError` mit `"destroyed session"` (oder geschlossenem `page`-Handle) sofort `break` / Task canceln, statt weiter zu loggen.
   - `snapshot_player_runtime_states` darf aktive Seeks nicht blockieren: Seek-Lock vor dem Snapshot prüfen und überspringen sowie ein hartes Timeout (`< 200 ms`) pro Player-Abfrage setzen.
2. **Stall-Detektor (`stall_started`):**
   - Kein Stall auslösen, solange `position_ms` innerhalb des Prüffensters wächst **oder** bei Streams ohne gültige Position `video_reports_playing == true` gilt und kein Puffer-Underflow vorliegt.
3. **Window-Event-Handler (`focus` / `restore`):**
   - Idempotenz-Flag / Debounce (`is_minimized_paused`) ergänzen, damit `resume_minimized_players` bei gleichzeitigem `focus` + `restore` exakt einmal läuft.
4. **4K-Downscale (`ffmpeg`):**
   - Bei Exit-Code `!= 0` von `h264_nvenc` automatischen Retry mit `-c:v libx264` ausführen und den Fallback explizit loggen (`convert_4k_downscale_fallback_cpu`).

### B. Test-Setup (`pytest` & Async-/Lifecycle-Tests)
1. **Slow-Seek- & Timeout-Test für `snapshot_player_runtime_states`:**
   - Player-Mock mit `2.0 s` Verzögerung bei der State-Abfrage oder aktivem Seek-Flag -> Test schlägt fehl, wenn der Refresh-Zyklus länger als `250 ms` blockiert.
2. **Destroyed-Session-Test für `download_refresh`:**
   - `page.update()` nach dem 2. Durchlauf `RuntimeError("An attempt to fetch destroyed session.")` werfen lassen -> Test prüft, dass der Background-Task innerhalb eines Zyklus terminiert (max. 1 Log-Eintrag).
3. **Stall-Regressionstests mit echten Log-Verläufen:**
   - (a) `position_ms` steigt kontinuierlich (`583 -> 1500 -> 2500`), (b) Stream mit `position_ms == 0` und `video_reports_playing == True` -> in beiden Fällen darf `stall_started` **0-mal** ausgelöst werden.
4. **Window-Event-Burst-Test:**
   - `minimized` gefolgt von gleichzeitigem `focus` + `restore` feuern -> `resume_minimized_players` darf exakt **1-mal** aufgerufen werden.
5. **FFmpeg-Fallback-Test:**
   - `subprocess` für `h264_nvenc` mit Returncode `-28` (4294967268) mocken -> Test prüft direkten zweiten Aufruf mit `libx264`.

### C. Logging & Telemetrie (für eindeutige Auswertbarkeit)
1. **Korrelations-IDs durchgängig loggen:** `entry_id`, `source_type` und `session_id` bei jedem Stall-, Seek- und Slow-Cycle-Event in `player.log` und `system_resilience.log` mitschreiben.
2. **Stall-Entscheidungswerte mitloggen:** Bei `stall_started` immer `prev_pos_ms`, `curr_pos_ms`, `delta_ms` und `video_reports_playing` loggen.
3. **Prozess-Exit- / Signal-Hook (`atexit` / `SIGTERM` / `window close`):** Letzten Zustand (`active_downloads`, `is_minimized`) beim Beenden protokollieren, um harte Abbrüche wie bei PID 65428 von Deadlocks unterscheiden zu können.
