# Zusammenfassung aller bekannten Bugs (Konsolidierung 2026-10-08)

Zweck: Eine single‑source Übersicht aller im Audit/Chat genannten Probleme (P1–P10), kurz Symptom, Beweismittel, wahrscheinliche Ursache(n), empfohlene minimale Fixes und Verifizierungs‑/Akzeptanzschritte. Ergänzungen sind willkommen; nichts in aktiven Dateien überschreiben.

Hinweis: Automatisierte Tests sind grün, viele Prüfungen sind aber mock‑basiert; mehrere Punkte erfordern manuelle Gegenproben (siehe ACCEPTANCE_CRITERIA_ADDITIONS.md).

---

# P1 — Orphaned ffmpeg processes nach App‑Exit
- Symptom: ffmpeg‑Aufnahmen laufen nach App‑Schluss weiter (Task‑Manager zeigt 7 ffmpeg Prozesse).  
- Belege: docs/img/20261008_taskmanager_ffmpeg_waisen_nach_schliessen.png
- Wahrscheinliche Ursache: Prozessbaum‑Terminierung greift nicht immer bei echten ffmpeg prozessen; Test nutzt Dummy‑Procs, nicht echtes ffmpeg. Race zwischen stdin‑graceful und taskkill‑Fallback, Kindprozesse in anderen Session/Gruppen.  
- Minimaler Fix: Review und härtere Fallbacks in _terminate_process_tree: (1) sende 'q' auf stdin, warte configurable (2s→5s), (2) explizites taskkill /T /F auf PID + Kind‑PID‑Enumeration, (3) bei libmpv/ffmpeg ggf. SIGINT/CTRL_BREAK_EVENT (Windows) senden.  
- Verifikation: Manuelle Akzeptanz (siehe docs/active/ACCEPTANCE_CRITERIA_ADDITIONS.md) — Start 3 echte Aufnahmen, schließe App, Task‑Manager: keine ffmpeg/yt‑dl; ffprobe auf Dateien; Mutationsprobe: Fix zurücknehmen → Test rot.

---

# P2 — Grid: Karten entfernen → Duplikate / falsche Inhalte
- Symptom: Nach Schließen von Playern stimmen Statuszeile, geladene Player und sichtbare Karten nicht überein; mehrere Karten zeigen identisches Video.  
- Belege: docs/img/20261008_grid_6_geladen_5_sichtbar.png, docs/img/20261008_grid_nach_schliessen_a.png, docs/img/20261008_grid_nach_schliessen_b.png
- Wahrscheinliche Ursache: Inkonsequente Rebuild‑Strategie: entries und grid.controls werden asynchron/inkonsistent modifiziert; Keys/IDs wiederverwendet oder falsches Mapping beim Entfernen. Flet‑Reconciliation mit statischen keys kann unerwartet Inhalte neuzuordnen, wenn grid.controls nicht explizit neu aufgebaut.  
- Minimaler Fix: Beim Entfernen Eintrags grid.controls vollständig aus entries neu aufbauen (keine In‑Place‑Mutation), immer grid.update(); überprüfe key‑Vergabe (eindeutigkeit); Stelle sicher, dass add_sources Duplikate blockiert.  
- Verifikation: Red‑Test mit ungleichen lengths (6 entries vs controls), manuelle UI‑Probe (6 laden → 2 schließen → keine Duplikate), Mutationsprobe.

---

# P3 — Download‑Panel aktualisiert nicht (stalls)
- Symptom: Downloadpanel friert ein / zeigt keine neuen Streams.  
- Belege: teilw. in grid_screenshots und logs erwähnt; Downloadpanel‑Screenshot nicht separat.  
- Wahrscheinliche Ursache: Fehler in _download_refresh_loop verschluckt Exceptions oder update not called after internal state change; Folge von P2/P4 (Stale references).  
- Minimaler Fix: Kapsle Sub‑Operationen mit try/except, logge Exceptions, call page.update() bzw. refresh view only when state signature changed (already partially implemented). Add robust logging at call sites.  
- Verifikation: Reproducer test that simulates failing suboperation and asserts panel continues to update.

---

# P4 — Doppelte Recorder für denselben Raum
- Symptom: Mehrere Recorder/ffmpeg Prozesse für identischen Raum (z.B. 12 Recorder für 6 Räume).  
- Belege: docs/img/20261008_taskmanager_python_recorder.png, docs/img/20261008_taskmanager_ffmpeg_vorschau_aufnahme.png, docs/img/20261008_grid_gleicher_stream_downloadpanel.png
- Wahrscheinliche Ursache: Unzureichende Canonicalization / dedup bei _find_active_download oder race conditions beim Starten (auto + manuell).  
- Minimaler Fix: Normalisiere room key (download_job_room_key / entry_room_key) early; beim Start atomisch prüfen und registrieren (in-memory lock or transient _active_start_keys set). Prevent double‑start in _start_download_job path.  
- Verifikation: Unit/Integration test that attempts concurrent starts for same source and asserts single job; manual TaskManager check.

---

# P5 — Web UI: POST /api/window-size → 400 (DevTools Lärm)
- Symptom: Viele POSTs mit Status 400 in DevTools (window resize events).  
- Belege: docs/img/20261008_webui_window_size_400.png
- Wahrscheinliche Ursache: Client‑side sends unthrottled resize events; server validates min width >=800 and rejects smaller sizes with 400.  
- Minimaler Fix: Client: debounce 200–300ms and clamp before sending (skip if width < 800 or send clamped value). Server: accept/clamp and return 204 or reduce log level.  
- Verifikation: Playwright smoke that rapidly resizes and asserts no 400 statuses.

---

# P6 — Rohes HTML in subject/description
- Symptom: `<a href=...>` erscheint roh in Card Text.  
- Belege: von Web‑UI Screenshots / BUG_SUMMARY in archive.  
- Wahrscheinliche Ursache: Unreinigte Subjects/Topics vom Server/Client (strip_html missing or applied inconsistently).  
- Minimaler Fix: Server‑side sanitize (strip_html) on subject/topic on ingest; client render using textContent (or sanitized HTML with whitelist). Add Playwright assertion.  
- Verifikation: test that subject contains no angle brackets in rendered DOM.

---

# P7 — Dokumentation widerspricht Code: Warteschlange/Max concurrent
- Symptom: Docs sagen Queue entfernt; Code enthält MAX_CONCURRENT_DOWNLOADS = 3 und _check_download_queue.  
- Belege: player_download_mixin.py refs, UMSETZUNGSPLAN.md
- Ursache: Dokumentations/Implementation drift.  
- Fix: Konsistenzentscheidung (Entfernen vs Reaktivieren). Implement accordingly and update docs. (Decision recorded: remove queue).  
- Verifikation: Code review + docs updated; tests for concurrency policy.

---

# P8 — Archive / Alt / README Lücken
- Symptom: Verifikations‑Playbook, Matrix und Hilfsdateien verblieben im Archive, fehlende alt/ README beim git‑mv Archivieren.  
- Belege: docs/archive/pre_consolidation_20261008/*, docs/img images local.  
- Fix: Kopien nach docs/active/archive/ (read‑only note) + create alt/unused_src_YYYYMMDD README entries when files moved.  
- Verifikation: Link‑check, README present in alt/ and docs/active/archive.

---

# P9 — Tests: Tautologien & zu schwache Prüfungen
- Symptom: Einige Tests tautologisch, zu tolerant, oder mocks zu viel (T1–T9).  
- Belege: tests/test_player_grid_multi_stream.py: tautologie, verify_player_grid.py heavy mocks, conftest.py skips.  
- Ursache: Unklare Testziele, Mock‑Konvenienz, techn. Schere zwischen headless vs manual.  
- Fix: Fix tautologies (assert concrete values), add Red‑before‑Green reproducer tests for P1/P2/P4, remove self‑testing monkeypatches, add mutation probes.  
- Verifikation: Mutationsprobe + headless run + manual counterproofs for boundary cases.

---

# P10 — Player Progress Bar always 0 (UI zeigt nicht gefüllt)
- Symptom: Fortschrittsleiste bleibt immer bei 0, keine Füllung, auch wenn position_ms>0.  
- Belege: Laufende Beobachtungen (Chat) und Codestelle: src/ui/player_render_mixin.py _update_player_card_progress_ui — slider.value nur gesetzt wenn duration_ms>0.  
- Wahrscheinliche Ursachen: duration_ms wird nicht gesetzt (get_duration nicht geliefert oder event data ignored), on_position_change events missing/ignored, oder player_state.position_ms never updated.  
- Minimaler Fixes:  
  1. Ensure _fetch_and_apply_video_duration sets duration_ms (await video.get_duration) and calls _update_player_card_progress_ui.  
  2. Add guarded logging to on_duration_change/on_position_change to capture first events.  
  3. Initialize slider value from existing state immediately after card creation and call _update_player_card_progress_ui(entry).  
- Verifikation: Unit test stub (create entry with duration+position -> slider.value expected), manual play with known file, inspect runtime logs for position/duration events.

---

# Referenzen & Beweisdateien
- Screenshots: docs/img/*.png (20261008_*).  
- Wichtige Code‑Stellen:  
  - src/ui/player_render_mixin.py (progress UI, video event handlers, card build)  
  - src/player/player_state_mixin.py (_coerce_position_ms, state update, termination)  
  - src/player/player_download_mixin.py (_download_refresh_loop, queue logic)  
  - src/runtime/dl_cb.py (worker termination)  
- Tests besprochen: tests/test_terminate_process_tree.py, tests/verify_player_grid.py, tests/test_player_grid_multi_stream.py

---

# Empfohlene Priorisierung (Kurz)
1. P1 (Orphans) — Sicherheits/Resource risk + manual verify.  
2. P4 (Duplicate recorders) — Performance/IO risk.  
3. P2 (Grid duplication) — UX/consistency.  
4. P10 (Progress bar) — sichtbare Grundfunktion.  
5. P3, P5, P6, P9 — medium. P7, P8 — docs/housekeeping.

---

# Nächste Schritte (Vorschlag, additiv)
- Erstelle Branch `fix/docs-and-red-tests-20261008` mit: Red‑tests für P2 & P4 (stubs), Dokumentations‑Fixes (dieses File + copies already created).  
- Implement small diagnostics (logging) and minimal UI init change for P10 on feature branch; run targeted pytest.  
- Führe manuelle acceptance steps in ACCEPTANCE_CRITERIA_ADDITIONS.md für P1/P4.

---

Datei erstellt: docs/active/ALL_BUGS_SUMMARY_20261008.md
Referenzen: docs/active/RECURRING_ISSUES_INVENTORY.md, docs/active/ACCEPTANCE_CRITERIA_ADDITIONS.md, docs/active/DEVTOOLS_EVIDENCE.md, docs/active/PROGRESS_BAR_ISSUE.md

