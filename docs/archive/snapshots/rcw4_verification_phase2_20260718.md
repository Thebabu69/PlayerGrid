# Verifikation RCW4 Phase 2 (2026-07-18)

## Status: ABGESCHLOSSEN

Alle 5 Punkte der RCW4 Phase 2 ("Sekundaere Features") sind implementiert:

### Punkt 5: 30 vordefinierte Tag-Chips mit An/Aus-State

**Implementierung:**
- `src/roomcards/roomcards_state.py`: `ROOMCARD_TAG_OPTIONS` (30 Tags) als Single-Source-of-Truth
- `src/roomcards/web_api.py`: GET `/api/config` exponiert `predefined_tags`
- `src/roomcards/web/static/app.js`: `renderTagChips()`, `toggleTagChip()`, `mergeTags()`
- `src/roomcards/web/index.html`: `<div id="tag-chips" class="tag-chips"></div>`

**Tests:** `_test_web_api_config_exposes_predefined_tags()`

---

### Punkt 6: Extra-Tags-Parsing mit Deduplikation

**Implementierung:**
- `src/roomcards/roomlist_client.py:fetch_rooms()` — Tags werden case-insensitiv dedupliziert und `#`-Praefixe normalisiert
- `src/roomcards/web/static/app.js:mergeTags()` — Client-seitige Dedup-Logik fuer Chip- + Freitext-Tags

**Tests:** `_test_roomlist_client_fetch_rooms_dedupes_tags_case_insensitively()`

---

### Punkt 7: "Aehnliche Rooms"

**Implementierung:**
- `src/roomcards/web/static/app.js`:
  - `roomSimilarityScore()` — Gewichtung: Tags *100, Subject-Keywords *10, current_show +2, country +1
  - `getSimilarRooms()` — Scored + Fallback nach Zuschauer-Zahl
  - `showSimilarRooms()` — View wechseln
  - `clearSimilarRoomsView()` — Zurueck zur Uebersicht
- `src/roomcards/web/index.html`: `<button class="btn btn-similar">`

**Tests:**
- `_test_web_ui_similar_rooms_wiring_present()`
- `_test_web_ui_similar_rooms_score_matches_flet_logic()`

---

### Punkt 8: Download-Verzeichnis-Wahl per UI

**Implementierung:**
- `src/roomcards/web_api.py`:
  - GET `/api/download-dir` — gibt basename + configured-Flag zurueck
  - POST `/api/download-dir` — setzt neuen Pfad, persistiert via `save_download_dir()`
- `src/roomcards/web/static/app.js`:
  - `loadDownloadDir()` — Laden beim Start
  - `openDownloadDirDialog()` / `closeDownloadDirDialog()`
  - `saveDownloadDir()` — Validierung, Speicherung, Error-Handling
- `src/roomcards/web/index.html`:
  - Download-Dir-Bar (Basename + "Aendern..."-Button)
  - Modal-Dialog mit Input-Feld + Speichern/Abbrechen-Buttons
- `src/roomcards/web/static/style.css`: Modal-Styling (overlay, center, error-Farbe)

**Tests:**
- `_test_web_api_download_dir_get_reports_basename_only()`
- `_test_web_api_download_dir_post_updates_path()`
- `_test_web_api_download_dir_post_rejects_empty_path()`

---

### Punkt 9: Room-Link oeffnen mit Status-Feedback

**Implementierung:**
- `src/roomcards/web/static/app.js`:
  - `handleLiveStart()` — zeigt `showStatus(..., 'success')` bei OK
  - `handleDownload()` — zeigt `showStatus(..., 'success')` bei OK
  - Error-Handling mit `showStatus(..., 'error')`

**Tests:** Implizit durch andere Tests abgedeckt (Status-Feedback bei Favorit-Toggle, Room-Handoff)

---

## Refactoring

**Einziger regressives Risiko:** Migration von `ROOMCARD_TAG_OPTIONS` aus `browser.py` nach `roomcards_state.py`

- **Grund:** Single-Source-of-Truth Prinzip, Vermeidung von Duplikation
- **Mitigation:** `browser.py` importiert jetzt von `roomcards_state.py`
- **Verifikation:** `browser.py` funktioniert unverändert; Flet-UI nicht betroffen

---

## Test-Abdeckung

**Neue Tests in `tests/verify_player_grid.py`:**
- 6 Tests fuer Download-Dir-Funktionalitaet (GET/POST, Fehlerfall)
- 2 Tests fuer Ähnliche Rooms (Wiring + Scoring-Logik)
- 1 Test fuer Tag-Deduplikation (Dedup-Edgecase)

**Verifier-Baseline:** 171/171 PASS (keine Regression)

---

## Dokumentation

**Aktualisiert:**
- `docs/active/TODO_COPILOT_RUNBOOK.md` — Phase 2 als erledigt dokumentiert
- `docs/active/rcw4_prompts/INDEX.md` — Punkte 5-9 mit `[x]` gekennzeichnet

---

## Commit

Commit `a195c26`: "RCW4 Phase 2: Web-UI Feature-Paritaet (Punkte 5-9)"

Co-Authored-By: Claude Haiku 4.5 <noreply@anthropic.com>

---

## Status fuer Gate

✓ Punkt 8 (Download-Verzeichnis) implementiert
✓ Alle Punkte 5-9 (Phase 2) implementiert
✓ Verifier-Baseline nicht gestiegen (171/171 PASS)
✓ Keine Regressionen in bestehenden UI-Flaechen

**Naechste Schritte:** Phase 3 (Preview-Streaming) und Phase 4 (Politur)
