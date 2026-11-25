# Plan: Andere Anbieter über video_dl-HostAdapter routen

## Kontext
Aktuell nutzt `download_strategy.py::get_download_strategy()` für alles außer
`chaturbate_room` und `hls_master` den Runner `dl_cb`. `dl_cb.py` ist hart auf
Chaturbate zugeschnitten (`ROOM_URL_RE`, `resolve_room_url()`, Referer-Header
`chaturbate.com`) und fällt für alles andere auf einen generischen
`yt-dlp`-Aufruf zurück — ohne Provider-spezifische Logik. Deshalb zeigt die
App bei anderen Anbietern "yt-dlp" als genutztes Tool.

Parallel existiert bereits eine Multi-Provider-Architektur in
`refactor/runtime/video_dl/` (`HostAdapter`/`HostAdapterRegistry`,
`YouTubeHostAdapter` in `extractor.py:609`), die aber **nirgends aufgerufen
wird**: `_start_video_dl_process` (player_download_mixin.py:1594) startet nur
`--run-video-dl --master-url ...`, und `dl_video_dl.py::run_video_dl_download`
ruft ausschließlich `download_hls()` auf — die HostAdapter-Registry ist toter
Code.

Ziel: Nicht-Chaturbate-URLs, für die ein HostAdapter existiert (aktuell nur
YouTube), sollen über `video_dl`/`HostAdapterRegistry` statt über `dl_cb`
laufen.

## Änderungen

1. **`refactor/runtime/download_strategy.py`**
   - Neue Prüfung in `get_download_strategy()`: vor dem `http_url`-Fallback
     (aktuell Zeile 127) per `get_host_adapter(url)` aus
     `refactor.runtime.video_dl` prüfen, ob ein Adapter existiert (lazy
     import, um video_dl-Abhängigkeiten nicht immer zu laden).
   - Falls ja: `DownloadStrategy(kind="video_dl_host", runner="video_dl",
     required_tools=(), requirement_hints=(...))` zurückgeben.
   - `SOURCE_TYPE_LABELS` um `"video_dl_host": "Video-Anbieter"` ergänzen.

2. **`refactor/runtime/dl_video_dl.py`**
   - `run_video_dl_download()` erweitern: zuerst `get_host_adapter(master_url)`
     prüfen; falls Treffer, `adapter.download_and_merge(master_url,
     output_dir=...)` aufrufen statt `download_hls()`. HLS-Fallback bleibt
     für `hls_master`-Quellen ohne Adapter erhalten.
   - Rückgabewert/Fehlerbehandlung analog zum bestehenden Muster (0/1).

3. **`refactor/player/player_download_mixin.py`**
   - Keine strukturelle Änderung nötig — `_start_video_dl_process` übergibt
     bereits generisch `--master-url`/`--output-file`; die Provider-Erkennung
     passiert vollständig in `dl_video_dl.py`.
   - Ggf. `supports_custom_name`-Set (Zeile 1028: `{"hls_download",
     "video_dl"}`) unverändert lassen, da Runner weiterhin `"video_dl"` heißt.

4. **Tests** (`alt/archive/_verify_player_grid.py` oder neue Datei)
   - Neuer Fall: `get_download_strategy("https://youtube.com/watch?v=...")`
     → `runner == "video_dl"`, `kind == "video_dl_host"`.
   - Mock `get_host_adapter`, um den Dispatch in `dl_video_dl.py` ohne
     echten Netzwerkzugriff zu testen.

## Nicht Teil dieses Plans
- Keine neuen HostAdapter für weitere Anbieter (nur YouTube existiert aktuell).
- `dl_cb.py` bleibt unverändert — Chaturbate-Pfad ist nicht betroffen.
- Kein Eingriff in die Flet-Dialog/FilePicker-Migration (separates Thema).

## Verifikation
- `python -m py_compile refactor/runtime/download_strategy.py refactor/runtime/dl_video_dl.py`
- `python .\alt\archive\_verify_player_grid.py` — neuer Test muss PASS zeigen,
  bestehende 32 Fehlschläge (vorbestehend, unabhängig) bleiben unverändert.
- Manuell: YouTube-URL im Player als Quelle hinzufügen, Download starten,
  prüfen dass `_start_video_dl_process` (nicht `_start_recording_process`)
  greift und `download_and_merge` im Log auftaucht.
