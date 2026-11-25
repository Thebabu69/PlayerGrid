# Sackgassen-Register (Dead Ends & Verworfenes Wissen)

Dieses Dokument registriert Ideen, Ansätze oder APIs, die in der Praxis gescheitert sind oder verworfen wurden.
**Ziel:** Verhindert, dass zukünftige Sessions oder Agenten dieselben Fehler wiederholen.

---

## Registrierte Einträge

### DE-001: Unkontrollierte Retry-Kaskaden bei yt-dlp Formatfehlern

- **Datum:** 2026-10-20
- **Verworfener Ansatz:** Automatisches 5-faches sofortiges Wiederholen eines Download-Jobs bei jedem Exit-Code != 0.
- **Warum gescheitert:** Wenn ein Sender (z. B. `anime_baby22`) kein 1080p anbietet, bricht `dl_cb` mit Exit-Code 1 ab (`"Es werden nur 1080p und 2K unterstützt"`). Sofortige 0-Sekunden-Retries starteten 6 Subprozesse in 20 Sekunden, überlasteten CPU und Disk-I/O und froren die Flet-Desktop-App komplett ein.
- **Bessere Lösung:** Permanente Formatfehler sofort mit `job["state"] = "error"` beenden (0 Retries). Temporäre Fehler erhalten ein exponentielles Backoff (min. 5s).

### DE-002: Komplettes Neuzuweisen von `grid.controls` beim Kachel-Schließen

- **Datum:** 2026-10-20
- **Verworfener Ansatz:** `self.grid.controls = [e["card"] for e in self.entries if e.get("card") is not None]` beim Schließen einer einzelnen Kachel via `[X]`.
- **Warum gescheitert:** Befand sich ein anderer Stream gerade im Reconnect oder Stall, war dessen `card` kurzzeitig `None`. Dadurch wurden gesunde Player aus der UI gelöscht, während FFmpeg im Hintergrund als Zombie weiterlief.
- **Bessere Lösung:** Gezielte Listenmutation (`self.grid.controls.remove(target_card)`) und stabiler Abgleich.

### DE-003: Tautologische Tests an asynchronen Flet-Events

- **Datum:** 2026-10-20
- **Verworfener Ansatz:** Tests, die ausschließlich vorkonfigurierte Mock-Rückgaben oder interne Mock-Aufrufe bestätigen, ohne den relevanten Zustandsübergang oder Endzustand zu prüfen.
- **Warum gescheitert:** Verdeckt reale Flet-API-Inkompatibilitäten (z. B. `window.full_screen` vs `window.fullscreen`) und Threading-Deadlocks.
- **Bessere Lösung:** Echte Control-Instanzen und Browser-Tests verwenden, wenn das passende Verhalten sichtbar und stabil prüfbar ist. Mocks an externen Grenzen (z. B. Netzwerk, Prozesse oder Flet-Laufzeit) sind zulässig, wenn der Test produktive Logik, tatsächliche Argumente und beobachtbare Folgen prüft.

### DE-004: Verspäteter Reload startet eine geschlossene Playerkachel erneut

- **Datum:** 2026-10-27
- **Fehlerbild:** Eine Kachel wird geschlossen, während `_async_reconnect_source_task()` in `src/ui/player_render_mixin.py` auf die asynchrone Quellenauflösung wartet. Der alte Ablauf schrieb danach die neu aufgelöste Playlist in das bereits entfernte Video-Control und setzte `autoplay=True`. Mehrere manuelle Reloads derselben Kachel konnten außerdem parallel auflösen.
- **Log-Einordnung:** Die zuletzt gefundenen Freeze-/Silence-Ereignisse für `/tmp/test_video.mkv` stammen aus Testdaten. Die jüngsten Recorder-Logs zeigen trotz HTTP-EOF-Meldungen weiterlaufende FFmpeg-Frames. Ein realer Desktop-Freeze oder eine konkrete Reload-Schleife ist in diesen Logs nicht belegt; die Race-Condition war separat und netzwerkfrei reproduzierbar.
- **Bessere Lösung:** Reload- und Reconnect-Tasks pro Entry registrieren und beim tatsächlichen Entfernen der Kachel abbrechen. Manuelle Reloads derselben Kachel nicht parallel ausführen und nach asynchronen Grenzen die Entry- und Video-Identität erneut prüfen. Umsetzung: `src/ui/player_render_mixin.py`, `src/player/stream_reconnect_manager.py` und `src/player/player_sources_mixin.py`; Regressionstest: `tests/player/test_reload_close_race.py`.
- **Verifikation:** Gezielte Reload-/Reconnect- und Remove-Prüfungen bestehen; echte Flet-Fenster- und Live-Stream-Abnahme bleibt offen.

### DE-005: Aktivitäts-Tab mit Raumliste des vorherigen Tabs vergleichen

- **Datum:** 2026-11-09
- **Fehlerbild:** `startActivityWatch()` in `src/roomcards/web/static/app.js` setzte den Vergleichswert zunächst aus `allRooms`. Beim Wechsel von „Alle“ zu „Im Grid“ enthält `allRooms` jedoch die Ergebnisse des vorherigen Tabs und nicht den Aktivitätszustand. Der erste Poll verglich daher zwei unterschiedliche Datenmengen und löste selbst ohne Player-Start/-Ende einen zusätzlichen Room-Reload aus.
- **Bessere Lösung:** Den Watcher erst nach dem initialen Laden des „Im Grid“-Tabs starten und `allRooms` aus genau dieser Antwort als Ausgangswert verwenden. Danach den Status per `/api/activity-state` vergleichen, Schlüssel normalisieren, Requests zusammenfassen und den Watcher bei Tabwechsel stoppen.
- **Verifikation:** `tests/verify_web_ui.py::_test_activity_tab_updates_on_player_start_and_end` reproduzierte den unnötigen Reload zuerst rot (zwei `/api/rooms?tab=activity`-Requests statt einem). Die Folgeprüfung in `tests/verify_web_ui.py::_test_activity_tab_reconciles_state_changed_during_initial_load` reproduzierte die veraltete Anzeige bei auseinanderlaufenden Snapshots; `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py` besteht nun mit 23 Checks.

### DE-006: Aktivitätsänderung während des initialen Tabs-Ladens geht verloren

- **Datum:** 2026-11-09
- **Fehlerbild:** Der Watcher startete parallel zum ersten `/api/rooms?tab=activity`-Request. Wenn `/api/activity-state` bereits den neuen Player-Stand erfasste, während die Room-Antwort noch den älteren Zustand enthielt, speicherte der Watcher den neuen Stand als Basis und ließ anschließend die veraltete Room-Antwort rendern. Ohne weitere Zustandsänderung blieb der Tab veraltet.
- **Bessere Lösung:** Den Watcher erst nach Abschluss des initialen Room-Loads starten und dessen tatsächlich gerenderte Room-Keys als Basis nehmen. Eine Tab-Generationsnummer verhindert, dass ein überholter Load nach einem schnellen Tabwechsel den Watcher startet.
- **Verifikation:** Der Playwright-Fall verzögert die bereits berechnete leere Room-Antwort, ändert währenddessen den Status auf `alice` und prüft, dass die sichtbare Karte danach erscheint. Vor dem Fix blieb sie aus; nach dem Fix bestand der vollständige Browserlauf mit 23 Checks.
