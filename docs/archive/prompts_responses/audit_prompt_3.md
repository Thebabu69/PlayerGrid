# Audit: Umsetzungsstatus von docs/archive/prompts_responses

## Voraussetzungen

**Repo-Root:** `E:\Projekte\PlayerGrid`. Die Prompt-Dateien referenzieren
teilweise noch `E:\Neuer Ordner (2)\Neuer Ordner (2)` — diesen Pfad
durch das aktuelle Repo-Root ersetzen.

Prüfe zuerst, ob `docs/archive/prompts_responses/prompts/` und
`docs/archive/prompts_responses/claude_responses/` existieren und Dateien
enthalten. Falls ein Verzeichnis fehlt oder leer ist, melde das sofort und
brich ab — keine Annahmen treffen, kein Weitermachen.

## Aufgabe

Prüfe für jeden Prompt in `docs/archive/prompts_responses/prompts/` (und die
zugehörige Response in `docs/archive/prompts_responses/claude_responses/`,
falls vorhanden), ob die dort beschriebene Änderung im aktiven Code
(`src/`) tatsächlich umgesetzt ist. `alt/` ist Legacy-Archiv und zählt
nicht als aktiver Code.

**Pfad-Mapping:** Die Prompt-Dateien referenzieren häufig `refactor/` als
Codebasis. Dieses Verzeichnis existiert nicht mehr — ersetze beim Prüfen
jeden Pfad, der mit `refactor/` beginnt, durch `src/`
(z.B. `refactor/player/foo.py` → `src/player/foo.py`).

## Matching Prompt → Response

Die Zuordnung erfolgt über das Dateinamen-Präfix: eine Response-Datei gehört
zu einem Prompt, wenn ihr Name mit demselben Präfix beginnt (z.B. Prompt
`E1_download_refresh.md` → Response `E1_download_refresh_20260710_055020.txt`).
Mehrere Responses zum selben Präfix können existieren; der Zeitstempel im
Format `_YYYYMMDD_HHMMSS` bestimmt die Reihenfolge — die späteste ist
die relevanteste. Falls keine Response mit passendem Präfix gefunden wird,
den Prompt trotzdem prüfen und in der Ausgabe „keine Response vorhanden"
vermerken. Falls eine Response keinem Prompt zugeordnet werden kann, als
Warnung am Ende auflisten.

## Themen

Dateiname → Kurzbezeichnung:
- E1_download_refresh, E2_remove_find_entry_dup, E3_tkinter_to_flet
- F1_show_download_target, F2_record_toggle_button, F3_video_trim_export,
  F4_video_suffixes, F5_thumbnail_preview, F6_status_history_tooltip
- G1_rcw3_viewport_refresh, G2_volume_controls, G3_video_del_integration,
  G4_av_sync_analysis_fix, G5_roomcards_slow_refresh,
  G6_yt_dlp_stream_resolution
- H1_sqlite_download_db
- I1_session_restore, I5_download_queue, I6_dvr_clip_buffer,
  I8_silence_detection, I9_favorites_tab
- T16-6_live_cache_handoff
- Sonder-Prompts: MoveVideoDL_prompt, consolidate_video_dl_prompt,
  dvr-hand-off, fix_dl_cb_format_fallback, fix_download_target_validation,
  fix_legacy_player_imports, infra_structured_download_logs,
  row3_preview_streamer, test_dl_cb_error_paths

Ignoriere `_TEMPLATE.md`.

## Vorgehen pro Thema

1. Prompt-Datei lesen: Ziel, Zieldateien, Constraints extrahieren.
2. Falls vorhanden, die neueste zugehörige Response-Datei lesen (Matching
   siehe oben).
3. Die im Prompt genannten Zieldateien unter `src/` prüfen, ob die
   beschriebene Funktionalität/Funktion/Fix tatsächlich vorhanden ist
   (nicht nur, ob die Datei existiert).
4. Klassifizieren:
   - **Umgesetzt** — Code entspricht der Beschreibung.
   - **Teilweise** — Kernidee vorhanden, aber Details/Edge-Cases fehlen
     (kurz benennen, was fehlt).
   - **Nicht umgesetzt** — im aktiven Code nicht auffindbar.
   - **Überholt** — durch späteren Prompt/Refactor ersetzt (verweisen worauf).

## Output

Eine Tabelle mit Spalten: Thema | Status | Fundstelle(n) in src/ |
Anmerkung. Am Ende eine kurze Liste der offenen Punkte (Nicht umgesetzt /
Teilweise), sortiert nach vermuteter Relevanz.

## Regeln

- Nicht raten — wenn eine Zieldatei/Funktion nicht auffindbar ist, als
  "Nicht umgesetzt" markieren, nicht stillschweigend überspringen.
- Keine Code-Änderungen vornehmen — reine Bestandsaufnahme.
- Bei Unklarheit zwischen mehreren Response-Versionen: beide kurz erwähnen,
  falls sie sich widersprechen.
