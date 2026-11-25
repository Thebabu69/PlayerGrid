# `tests/runtime/` — Tests für Worker, Prozesse & Persistenz

Testsuite für Werkzeuge, Worker-Prozesse, FFmpeg-Operationen und Einstellungen in `src/runtime/`.

## Testdateien

| Datei | Fokus |
| --- | --- |
| `test_browser.py` | `open_url()` (Privatfenster-Flags für Brave, Edge, Chrome, Firefox + Systemfallback) |
| `test_dl_cb_errors.py` | Fehlerpfade in `dl_cb.py` (fehlendes FFmpeg, Single-Audio, Ordner-Erstellung) |
| `test_dl_cb_fallback.py` | Format-Fallbacks, Impersonation-Retry, Referer-Logik für Chaturbate vs. andere Hosts |
| `test_media_state.py` | `MediaStateTracker` (Erkennung und Logging von Video-/Bild-/Offline-Phasen & Gaps) |
| `test_p1_terminate_red.py` | Zweistufige Prozessbaum-Terminierung (`terminate_process_tree`) |
| `test_terminate_process_tree.py` | Vollständige Verifikation der Kindprozess-Beendigung unter Windows |
| `test_settings_session_restore.py` | Persistenz über `settings.py` und Wiederherstellung der Sitzung |
| `test_silence_freeze_abort.py` | Automatischer Download-Abbruch bei Überschreiten konfigurierter Stille-/Freeze-Zeiten |
| `test_video_converter.py` | 4K→2K-Konvertierung via NVENC / libx264 und Metadaten-Prüfung |
| `test_video_trim.py` | Nicht-destruktives Schneiden via FFmpeg Concat-Demuxer |
| `test_xhamster_live.py` | Extraktion & Routing für xHamsterLive-Streams via `video_dl` |

## Ausführen

```powershell
.\.venv\Scripts\python.exe -m pytest tests\runtime\
```
