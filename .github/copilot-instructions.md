# Copilot Instructions

## Instruction hierarchy

Apply these rules together with the repository `CLAUDE.md` files. The global
Copilot instructions at
`%USERPROFILE%\.copilot\copilot-instructions.md` contain only general
engineering and verification rules. Apply the cross-agent baseline in
`.agents/rules/playergrid_core_rules.md`; this file remains authoritative for
Copilot-specific PlayerGrid architecture, commands, and conventions.

Active code lives under `src/`. Root-level Python files and everything under
`alt/` are a legacy archive — do not edit them; see `CLAUDE.md` and
`src/README.md` for what moved where.

## Build, test, and lint commands

| Purpose                     | Command                                                                                                                          | Notes                                                                                                                                                            |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Launch app                  | `powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1 [sources...]`                                                    | Preferred dev entrypoint. Uses `.venv\Scripts\python.exe`; a blank `python` often hits the Microsoft Store alias on Windows and fails.                          |
| Launch standalone Roomcards | `.\.venv\Scripts\python.exe -m src.player --roomcards-only [--roomcard-feed-url "<path-or-url>"]`                                 | Add `--roomcards-web` for the web UI. `--roomcards-only` and `--open-roomcards` are different paths — see Architecture below.                                   |
| Build packaged app          | `powershell -ExecutionPolicy Bypass -File .\build_player_exe.ps1`                                                                 | Produces `dist\PlayerGrid.exe`, bundles `ffmpeg` and `yt-dlp`.                                                                                                   |
| Headless verification suite | `powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1`                                                        | Canonical checkpointed run: pytest, Flet API, PlayerGrid verifier, and real Playwright Web UI. Writes `tests\last_headless_run.log`.                         |
| PlayerGrid verifier         | `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py`                                                                        | Flet/Flet Video are mocked; checks logic, state transitions, roomcards flows, download strategy, workers, and visible-state contracts.                       |
| pytest suite                | `.\.venv\Scripts\python.exe -m pytest tests\`                                                                                     | Separate from `verify_player_grid.py`; covers e2e/web-API and focused regression tests. Requires `pytest` and Flask dependencies from `requirements.txt`.     |
| Flet API check              | `.\.venv\Scripts\python.exe .\tests\check_flet_api.py`                                                                            | Verifies every `ft.*` usage against the installed Flet version. Run this **before** any "API is deprecated" fix — several widgets still exist under other names. |
| Syntax check                | `.\.venv\Scripts\python.exe -m py_compile src/player/__main__.py src/player/player_grid.py src/runtime/core.py src/runtime/dl_cb.py` | Fast sanity check for the main entrypoint and core runtime modules.                                                                                              |
| Packaged self-test          | `dist\PlayerGrid.exe --run-dist2-selftest --roomlist-url "<roomlist-url>" --master-url "<master-url>" --evidence-file "<json>"`   | Hidden packaged smoke for roomlist fetch, roomcards dialog/web-UI open, room-to-player handoff, and download-dialog start flow.                                  |
| Manual packaged smoke       | `powershell -ExecutionPolicy Bypass -File .\start_dist2_manual_smoke.ps1`                                                         | Starts the packaged app with a local roomcards fixture for DIST2-style UI smoke testing.                                                                         |
| Single test                 | **No dedicated single-test runner exists.**                                                                                       | `tests\verify_player_grid.py` is a single script with inline `_case(...)` checks, so invoking it runs the whole suite.                                          |
| Lint                        | **No repository lint command exists today.**                                                                                      | Do not add Ruff/Flake8/Pylint as part of routine changes.                                                                                                        |

## High-level architecture

- `src/player/player_grid.py` builds `PlayerGridFlet` out of mixins (`player_state_mixin.py`, `player_settings_mixin.py`, `player_download_mixin.py`, `player_recording_mixin.py`, `player_sources_mixin.py`, plus the UI mixins below); the class body itself only holds construction and menu-bar setup. A method defined in both the class body and a mixin is won by the class body (Python MRO) — the mixin version then never runs. This has been a repeated bug source; layout/window methods belong in `src/ui/player_window_mixin.py`, not `player_grid.py`.
- `src/player/__main__.py` is both the Flet app entrypoint and a CLI multiplexer: normal UI, standalone Roomcards (`--roomcards-only`), and hidden worker modes (`--run-recorder`, `--run-hls-download`, `--run-video-dl`, `--run-roomcards-web-server`, `--run-dist2-selftest`) via `src/player/cli.py`.
- Playback and download resolution are intentionally different flows. `PlayerGridFlet` uses `src/player/room_playback.py` to turn a Chaturbate room URL into a playable stream URL; download actions go through `src/runtime/download_strategy.py` (single source of truth for source classification — Chaturbate room, HLS master/media playlist, generic HTTP media, or local file) and then into the worker entrypoints.
- `src/runtime/dl_cb.py` and `src/runtime/hls_download.py` are the two download workers. `dl_cb.py` handles Chaturbate and general URL downloads with `yt-dlp` plus `ffmpeg` and auto-names `.mkv` files; `hls_download.py` resolves HLS master playlists to the highest-bandwidth variant, copies with `ffmpeg`, and is the only path that supports a user-specified output filename.
- `src/roomcards/browser.py` (`RoomcardsBrowser`) is dual-mode: embedded (menu → Roomcards in the running app, direct callbacks `on_open_room`/`on_download_room`) or standalone (`--roomcards-only`, inbox file + heartbeat via `src/runtime/settings.py`). Rendering lives outside the package in `src/ui/browser_render.py` (`RoomcardsRenderMixin`).
- `src/roomcards/roomlist_client.py` can only fetch up to 90 rooms per API page and sends at most one hashtag to the API; multi-tag matching, tag-match mode, keywords, and custom-feed searches all happen client-side in `browser_fetch.py`.
- Roomcards has a Web-UI (`web_api.py` Flask API + `web_server.py` serving `src/roomcards/web/`) alongside the original Flet dialog. As of 2026-08-19 the Web-UI is the default for both the interactive menu button and `--open-roomcards`; the Flet dialog (`open_roomcards_dialog()`) is kept fully in the code as a fallback but is no longer auto-triggered. `--roomcards-web` remains meaningful for `--roomcards-only`.
- `src/runtime/settings.py` is the single persistent state store (`.app_settings.json`, source/URL/file history, download history, heartbeat) — no new ad-hoc config files. New settings keys must be added to **both** `DEFAULT_APP_SETTINGS` and `normalize_app_settings()`, or they are silently dropped when settings are rebuilt from defaults.
- `src/runtime/core.py` provides `app_path()` / `resource_path()` (use instead of `os.getcwd()`) and Frozen-app detection (`sys.frozen` / `_MEIPASS`) so paths resolve the same from source and from `dist\PlayerGrid.exe`.
- Packaging is part of the runtime model: `build_player_exe.ps1` bundles `ffmpeg` and `yt-dlp`, and the runtime resolves bundled executables first through `core.resolve_command()` / `find_bundled_tool()`.
- `src/runtime/dvr_handoff.py` is implemented and tested but not wired into any caller yet — do not treat it as dead code to remove.

## Key conventions

- Reuse `to_media_src()` (`src/runtime/sources.py`) for source normalization: strips surrounding quotes, preserves HTTP(S) and `file:///` values, converts local paths into `file:///` URIs.
- Launch child windows and background workers through `build_main_entry_command()` (`src/runtime/core.py`) instead of hard-coding a Python invocation — that is what keeps the same flows working from source and from `dist\PlayerGrid.exe`.
- Keep download configuration and history in `src/runtime/settings.py`; do not introduce new ad-hoc config files or hard-coded output paths.
- Preserve German UI copy for labels, dialogs, status text, and menu items.
- `docs/active/RUNBOOK_REVIEW_AND_TESTING.md` defines the current quality and
  documentation workflow. `docs/active/FUNKTIONALE_ANFORDERUNGEN.md` is the
  source for desired behavior, `docs/active/UMSETZUNGSPLAN.md` tracks
  implementation, and `docs/active/TODO.md` is the short status snapshot.
  Archived plans and verification matrices are historical references, not
  current instructions.
- Follow the existing headless verification pattern from `tests/verify_player_grid.py`: mock `flet` / `flet_video`, build minimal fake page objects, and test logic/state transitions without requiring a GUI event loop.
- Do not stop at internal logic checks when a change affects visible UI behavior. For player, roomcards, tabs, dialogs, badges, and action buttons, also verify the concrete user-facing end state that should be visible or reachable in the real app, and add a regression check for that visible outcome whenever practical.
- The reusable verification playbook is archived at
  `docs\archive\26_1510\REUSABLE_VERIFICATION_PLAYBOOK.md`; treat it as a
  supplementary reference. The active project workflow is
  `docs\active\RUNBOOK_REVIEW_AND_TESTING.md`. For new or changed workflows,
  consider accessibility/keyboard behavior, responsive layouts,
  runtime/platform variants, media boundaries, cancellation/retry/parallelism,
  migration, security, performance, and mutation resistance in proportion to
  the change.
- Be careful with player-grid reflow and removal logic. Removing a card uses
  sequential left-shift: later entries move into the gap while retaining their
  identity and source. Do not swap the last card into the gap.
- `Page` has no `__slots__`: a misnamed attribute (e.g. `on_resized`, `window_width`) is silently swallowed instead of crashing. Any `# type: ignore[attr-defined]` in `src/` is a suspect worth double-checking. Correct in Flet 0.85/0.86: `page.on_resize`, `page.window.width`/`height`, `page.services`.
- Never remove a file that still has functionality with `rm`/`git rm`. Use `git mv` into `alt/unused_src_<DATE>/<original path>` and document the reason, replacement, and affected call sites in that folder's `README.md` (append to an existing same-day folder rather than creating a new one).

## Verification requirements

- Do not treat a final green summary as proof that every test path ran. Test
  concrete inputs, intermediate state, actual process/widget arguments, and
  visible/file end states.
- For reported regressions, prefer a Red-before-Green counterexample before
  declaring the fix complete.
- For UI changes, verify the reachable user-facing result. For the Roomcards
  Web UI, use the real Playwright verifier rather than only Flask or DOM-string
  checks.
- The canonical runner must finish all four checkpoints and must produce
  `CHECKPOINT PASS` markers in `tests\last_headless_run.log`. `ALL HEADLESS
  CHECKS PASS` is limited to local automated coverage; external websites,
  hardware, and physical desktop behavior remain explicit open boundaries.
- Preserve German UI text and document any unverified real-application boundary
- - When touching background loops, Flet session lifecycle, `flet-video` playback/stall detection, window events, or `ffmpeg` workers, do not rely solely on fast happy-path mocks. Add targeted `pytest` regression cases (or `_case(...)` checks in `tests/verify_player_grid.py`) covering:
  1. Slow/blocking player state calls during active seek (cycle must stay `< 250 ms`).
  2. `RuntimeError("An attempt to fetch destroyed session.")` in `page.update()` (background refresh must terminate within 1 cycle, no endless error spin).
  3. Stall false positives (`position_ms` increasing or `position_ms == 0` with `video_reports_playing == True` must emit `0` `stall_started` events).
  4. Simultaneous `focus` + `restore` after `minimized` (must invoke `resume_minimized_players` once).
  5. `ffmpeg` `h264_nvenc` non-zero exit (must retry with `libx264`).


## Copilot-specific execution rules

- Use `.\.venv\Scripts\python.exe` for every Python command and generated
  shell example; prefer targeted checks before the full suite.
- Before layout/window edits, check for same-named methods across
  `src/player/` and `src/ui/`; prefer `src/ui/player_window_mixin.py`.
- Get explicit user approval before running external binaries, installing
  packages, or changing PATH/environment; show the exact command first.
- Never delete functional code; archive it with `git mv` under
  `alt/unused_src_<YYYYMMDD>/` and document the reason and affected call sites.
- Skills are optional guidance, not automatic delegation. See
  [`.agents/README.md`](../.agents/README.md) for skill locations and roles.
