Archiv: Fertige Tasks (Stand 2026-07-10)

Dieses Archiv fasst alle Tasks zusammen, die als "done" markiert und aus aktiven Plänen herausgenommen wurden.

Done-Todos (aus todos DB):

- row3_preview_streamer — RCW3: Preview/JPEG-Streamer task — done
  - Implementierung: refactor/roomcards/preview_stream.py
  - Tests: tests/test_rcw3_preview.py, tests/test_rcw3_handoff.py
  - Verifiziert: docs/rcw3_test_results.md

- E1_download_refresh — Fix download-refresh loop — done
  - Datei: refactor/player/player_download_mixin.py
  - Commit: 8ae6c39 (Remove duplicate _find_entry ... and fix download-refresh loop)
  - PR: #31

- E2_remove_find_entry_dup — Remove duplicate _find_entry — done
  - Datei: refactor/player/player_sources_mixin.py
  - Commit: 8ae6c39
  - PR: #31

- E3_tkinter_to_flet (Step‑1) — Replace pick_local_files with resilient FilePicker — done
  - Datei: refactor/player/player_dialogs_mixin.py
  - Test: tests/test_pick_local_files.py
  - Commit: 1a75f79
  - PR: #32 (merged)

- consolidate-video-dl — Consolidate video_dl — done
  - Details: Zusammenführung von video_dl Hilfsfunktionen (siehe Commit-Historie)

- video-dl-g3 — Integrate video-del helper — done
- video-dl-g6 — yt-dlp stream resolution helper — done

Referenzen:
- PR #31: Core fixes (E1, E2)
- PR #32: pick_local_files resilience + unit test (E3 Step‑1)

Anmerkung: Diese Datei wurde automatisch erzeugt. Wenn du eine feinere Aufteilung wünschst (z.B. nach Plan-Dateien oder genaue Diffs), sage Bescheid.
