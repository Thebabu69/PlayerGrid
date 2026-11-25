# `tests/player/` — Tests für Anwendungslogik & Mixins

Testsuite für die Kernlogik in `src/player/`.

## Testdateien

| Datei | Fokus |
| --- | --- |
| `test_player_grid_multi_stream.py` | Multi-Stream-Grid, Flet-Kartenverwaltung, Stall-Erkennung, Stream-Auflösung |
| `test_player_download_mixin.py` | Warteschlangenlogik (`PlayerDownloadMixin`), Status-Aktualisierung, Part-Files |
| `test_stream_lifecycle.py` | Growing-File-Pufferung (8 MB Schwellenwert), Schutz vor vorzeitigem EOF & Playlist-Resets, O(1) active_download_id Zuordnung |
| `test_growing_monitor.py` | Asynchrones Duration-Monitoring wachsender Aufnahmen ohne Playlist-Reset (Phase 3), Task-Lifecycle |
| `test_p2_grid_shift_red.py` | Sequentieller Links-Shift beim Schließen von Player-Karten (Schutz vor falschem MRO / Slot-Überschreiben) |
| `test_p4_recorder_red.py` | Duplikat-Schutz & Threadsicherheit beim Starten von Aufnahmen via Stream-Key |
| `test_keyboard_hover_controls.py` | Tastatur-Shortcuts (R -> Web-UI, Strg+W sicheres Schließen, M/Leertaste Hover vs. Global mit Umschalt, Master-Lautstärke) |
| `test_stream_reconnect_nonblocking.py` | Nicht-blockierender Reconnect-Lifecycle, UI-Countdown, Fast-Exit bei Offline/Ended, Download-Guard, File-Handle-Freigabe & Monitor-Cancellation |

## Ausführen

```powershell
.\.venv\Scripts\python.exe -m pytest tests\player\
```
