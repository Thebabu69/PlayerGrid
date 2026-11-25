---
trigger: always_on
description: Core guidelines, execution standards, and architectural rules for PlayerGrid
---

# PlayerGrid Core Rules & Engineering Standards

## 1. Environment and commands

- Always invoke Python with `.\.venv\Scripts\python.exe`; never use a bare
  `python` command on Windows.
- Do not build `PlayerGrid.exe` or run `build_player_exe.ps1` unless the user
  explicitly requests a build.
- Run PowerShell scripts with `-ExecutionPolicy Bypass`.
- Do not run external binaries, install packages, or change PATH/environment
  without user approval when project rules require approval.

## 2. Code organization and architecture

- Active application code lives under `src/`. Do not edit root-level Python
  files or files under `alt/`.
- Never delete functional code. Archive deprecated code with `git mv` under
  `alt/unused_src_<YYYYMMDD>/` and document the reason, replacement, and
  affected call sites.
- `PlayerGridFlet` is assembled from mixins. Window/layout methods belong in
  `src/ui/player_window_mixin.py`; check MRO before changing shared methods.
- `src/runtime/settings.py` is the only persistent settings store. Add every
  new key to both `DEFAULT_APP_SETTINGS` and `normalize_app_settings()`.
- Preserve German UI text and keep Flet event handlers non-blocking.

## 3. Work and verification

- Direct execution is the default. Use specialized roles or the coordinator
  workflow only when the user requests them or a task-specific instruction
  requires coordination. For coordinated work, use the repository channel in
  `tools/governance_dashboard.py` and `tools/governance_protocol.py`; keep
  dispatches and handoffs within that channel.
- Clarify material product or architecture decisions before choosing among
  materially different approaches. A clear implementation request does not
  require an extra plan-approval round.
- Keep changes surgical. Read applicable instructions, inspect repository
  status, and preserve unrelated user changes before editing.
- Add or update a focused regression test when behavior changes; use
  Red-before-Green when practical. Tests may be written and reviewed in the
  same work context.
- Avoid tautological tests. Mocks are allowed at external boundaries such as
  network, process, clock, operating-system, or unavailable UI runtime, when
  tests still check production logic, actual arguments, and observable effects.
- Run the smallest check that covers the change. Use the full headless suite
  for broad/shared changes, release verification, or an explicit user request.
- For visible UI changes, verify the reachable user-facing outcome. For
  Roomcards Web UI changes, use the real Playwright verifier.
- Report the exact commands and results actually observed, including skips and
  platform boundaries. Test collection is not a passing test run.
- For Flet API changes, run
  `.\.venv\Scripts\python.exe .\tests\check_flet_api.py`.

## 4. Documentation and authority

- `docs/active/FUNKTIONALE_ANFORDERUNGEN.md` is the source of desired behavior;
  `docs/active/UMSETZUNGSPLAN.md` tracks implementation steps;
  `docs/active/TODO.md` is a concise status snapshot; and
  `docs/active/RECENT_CHANGES.md` records changes that actually occurred.
- `docs/active/RUNBOOK_REVIEW_AND_TESTING.md` defines the current verification
  and documentation workflow. Do not duplicate its procedure in another
  active governance document.
- Update only directly affected documentation. Keep historical plans and
  reports under `docs/archive/`; do not present them as current instructions.
- Before handoff, inspect the diff, run `git diff --check`, and ensure changed
  documentation claims agree with code and executed checks.

## 5. Stable behavior reminders

- Removing a player card uses sequential left-shift: subsequent cards retain
  their identity and source. Do not move the last card into the gap.
- Keep playback URL resolution separate from download source classification:
  `src/player/room_playback.py` and `src/runtime/download_strategy.py` serve
  different flows.
- Use `to_media_src()` for source normalization, `app_path()` /
  `resource_path()` for runtime paths, and `build_main_entry_command()` for
  child processes.

## Flet MCP, Log-Audit & Anti-Mock-Pflicht (Mandatory)
- **Flet MCP zuerst:** Nutze bei Unsicherheiten zu Flet-Controls, Events, `ft.Page` oder `flet-video` zuerst die Tools des **Flet MCP Servers** (`mcp:flet`), statt Properties aus dem Gedächtnis zu raten.
- **Logs schlagen grüne Tests:** Ein grüner Headless-Test widerlegt **niemals** ein gemessenes Laufzeit-Event aus `logs\` (`slow_cycle`, `session_destroyed`, `stall_started`, `play_failed`).
- **Log-Auswertung per Python-Aggregation:** Werte große `.log`-Dateien nicht über Rohtext-Dumps aus, sondern filtere und aggregiere sie per kurzem Python-Skript nach PID, Zeitfenster und `elapsed_ms > 500` (ignoriere `test-entry` und `fake-page`) und gib nur die verdichtete Zusammenfassung aus.
- **Realitätsnahe Regressionstests (Anti-Mock):** Beruht ein Bug auf Blockieren, Timeouts, zerstörten Sessions oder Endlos-Loops, **muss** der Test genau dieses Fehlverhalten realitätsnah nachstellen (z. B. blockierendes `get_current_position()`, dauerhaft werfendes `page.update()` über mehrere Ticks) und vor dem Fix rot fehlschlagen.
- **Verifikation (Controller-konform):** Führe nach Änderungen `.\.venv\Scripts\python.exe .\tests\check_flet_api.py` sowie ausschließlich den **gezielten** `pytest`-Test aus (respektiere Schranke 2 & 3 des Controller-Skills: keine Vollläufe während der Entwicklung, maximal 2 Revisionsschleifen).


## Koordinator-Trigger (Mandatory)
- Sobald ein Prompt mit `Koordinator:` beginnt, lade und befolge zwingend den vollständigen Stern-Hub-Prozess aus `.agents/skills/coordinator/SKILL.md` (Advisory, Controller, Planer -> Entwickler -> Tester [Blind-Testing] -> Auditor -> Gate 3).

## Laufzeit-, Flet-Session- & Playback-Invarianten

1. **Event-Loop-Budget & Seek-Schutz:**
   - Hintergrund-Zyklen (`download_refresh`, `snapshot_player_runtime_states`) dürfen den UI-/Event-Loop nicht blockieren (Ziel-Budget `< 200 ms`).
   - Während eines aktiven Seeks müssen Runtime-Snapshots für den betroffenen Player sofort übersprungen werden; Player-State-Abfragen müssen über ein hartes Timeout abgesichert sein.

2. **Sauberer Abbruch bei Session-Verlust:**
   - Fängt ein Background-Task (`download_refresh` o. ä.) eine zerstörte Flet-Session (`RuntimeError` mit `"destroyed session"` oder geschlossenes `page`-Handle), muss die Schleife **sofort per `break` / Task-Cancel terminieren**. Wiederholtes Weiterlaufen und Log-Spam nach Session-Verlust ist verboten.

3. **Idempotente Window-Events:**
   - Window-Events wie `focus` und `restore` können vom OS in derselben Millisekunde ausgelöst werden. `resume_minimized_players` muss über ein Zustands-Flag (`is_minimized_paused`) gegen doppelte Ausführung abgesichert sein.

4. **Stall-Erkennung ohne Fehlalarme:**
   - `stall_started` darf **nicht** ausgelöst werden, solange `position_ms` im Prüffenster steigt oder bei Streams ohne gültige Positionsmeldung (`position_ms == 0`) `video_reports_playing == True` ist und kein echter Puffer-Underflow vorliegt.

5. **FFmpeg-Hardware-Fallback:**
   - Scheitert ein 4K-Downscale mit Hardware-Encoder (`h264_nvenc`, Exit-Code `!= 0`), ist ein automatischer Retry mit CPU-Encoder (`libx264`) inklusive Fallback-Log Pflicht.

6. **Strukturierte Log-Korrelation & Exit-Protokollierung:**
   - Playback- und Stall-Logs müssen `entry_id`, `source_type`, `session_id`, `prev_pos_ms`, `curr_pos_ms`, `delta_ms` und `video_reports_playing` enthalten.
   - Ein `atexit`- / Signal-Hook protokolliert beim Prozessende den letzten Zustand (`active_downloads`, `is_minimized`), um stille Exits von Hängern zu unterscheiden.
