Debugging-Plan: Player Playback (für Claude-Debugger)

Ziel
- Ursache finden und beheben, warum fv.Video-Elemente zwar Karten erzeugen, aber keine Wiedergabe/Laden stattfinden.

Umfang
- Dateien: refactor/player/*, refactor/runtime/*, data/* (logs, .download_dir.txt)
- Aktionen erlaubt: Lesen/Ändern von Code, Starten des Start-Skripts, Sammeln von Logs. Keine Installation ohne Rückfrage.

Vorgehen (Phasen)
1) Vorbereitung
   - Sicherstellen: .venv vorhanden, Start-Skript funktioniert.
   - Sammeln: data/.download_dir.txt, data/.app_settings.json, data/logs/*, data/.url_history.txt.

2) Reproduktion
   - Start: powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1
   - Quelle testen: a) HLS (.m3u8) URL, b) direktes mp4 HTTP (z.B. https://storage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4)
   - Beobachten: Karte erscheint, Video bleibt ‚nicht geladen‘.

3) Kurzchecks (erste 5 Prüfungen)
   - Prüfe playback_src genau vor fv.Video-Erzeugung (loggen).
   - Prüfe flet_video-Version und API-Kompatibilität.
   - Prüfe, ob fv.VideoMedia(src) eine Exception wirft.
   - Überprüfe initial_state (playing, volume, muted).
   - Prüfe, ob aktive Downloads/Live-Cache Einträge die Datei/URL blockieren.

4) Deep Inspection
   - Dateien lesen: player_render_mixin.py, player_sources_mixin.py, player_state_mixin.py, player_download_mixin.py, player_grid.py, runtime/core.py, runtime/settings.py
   - Suche nach Signatur-Änderungen, erwarteten card-Attributen und Inits (url_history, file_history, _active_start_keys).

5) Tests / Runtime
   - Instrumentiere minimal mit append_runtime_log an Schlüsselstellen (vor/nach fv.Video erzeugen, on_load, exceptions beim get_current_position/is_playing).
   - Falls nötig: isolierter Flet+flet_video Minimal-Skript mit derselben URL testen.

6) Fix-Plan
   - Falls src ungültig: korrekte Normalisierung in to_media_src()/resolve_playback_source.
   - Falls flet_video API-Wechsel: adaptieren Erzeugung (playlist vs source-list), oder um Fehler abfangen und userfreundliche Meldung zeigen.
   - Falls Live-cache/Download interference: ensure download jobs do not set conflicting start_key oder lock files; use copy-on-write oder stream via ffmpeg for player.

7) Änderungen & Validierung
   - Bei jeder Code-Änderung: kleine, gezielte Edit (eine Datei), commit mit Nachricht und Co-authored-by-Trailer (falls commit gewünscht).
   - Validieren: Starten, add_sources mit mp4 und m3u8, erwarten: Video lädt (on_load logged), autoplay startet oder manuelles Play funktioniert.
   - Sammle logs: data/logs/*, stdout/stderr vom Start-Skript.

6 Prompts für Claude (kopierbereit)

Prompt 1 — Setup & Reproduce
"Role: Debugger. Goal: Reproduce the player playback failure locally. Steps: 1) Run 'powershell -ExecutionPolicy Bypass -File .\\start_player_app.ps1' from repo root. 2) Add two test sources via UI or by calling PlayerGridFlet.add_sources([...]): (A) https://storage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4 (B) a known .m3u8. 3) Record console output and data/logs entries. Allowed actions: run powershell, read files, create logs. Do not change code yet. Return a concise reproduction report with exact failing behavior and any stack traces or append_runtime_log entries."

Prompt 2 — Inspect Playback Path
"Role: Code investigator. Goal: Trace how a given source becomes the value passed to fv.Video. Tasks: - Find all places that call _build_player_card and the value 'playback_src'. - Print the code paths that transform the original URL to playback_src (to_media_src, _resolve_playback_source, _resolve_hls_master_playlist). - Identify potential alterations for HLS vs MP4. - Output suspicious code (with file/line ranges) that may produce invalid playback_src."

Prompt 3 — Runtime Checks
"Role: Runtime tester. Goal: Add minimal runtime instrumentation to capture fv.Video creation and on_load behavior. Tasks: - Add append_runtime_log calls before and after fv.Video creation and inside the on_load handler to log entry_id, src, autoplay, playlist length, and any exceptions. - Run app, reproduce with test mp4 and m3u8, and attach log snippets. - If fv.VideoMedia(src) raises, capture stack."

Prompt 4 — Hypothesis & Fix
"Role: Fix proposer. Given logs and failing trace, propose minimal edits to fix playback. For each hypothesis (invalid src, flet_video API mismatch, HLS resolution error, download-lock), provide exact code edits (file and patch), rationale, and expected validation steps. Prioritize edits that are reversible and low-risk."

Prompt 5 — Implement & Validate
"Role: Patch implementer. After approval, apply the chosen minimal edits. Run app and validate with both mp4 and m3u8 test sources. Produce pass/fail evidence: console output, data/logs entries, and screenshots if possible. Revert or refine if failures persist."

Prompt 6 — Final Report
"Role: Reporter. Produce a short final report: what was the root cause, what changes were made (file diffs), how to validate locally, and follow-up recommendations (dependency pinning, extra tests). Include commands to reproduce and a sample log showing a successful on_load event."

Rollback & Safety
- Keep edits minimal. If an edit causes regressions, revert to previous version. Keep copies of any edited content (git or local backup).

Deliverables
- plan.md (this file)
- Instrumentation logs under data/logs
- Patch(es) and testing notes

---

Ende des Plans. Startklar: Claude-Debugger kann Prompt 1 nutzen, wenn du das Startsignal gibst.