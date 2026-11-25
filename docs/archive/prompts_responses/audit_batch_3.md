# Audit Batch 3/3: Themen I + T16-6 + Sonder-Prompts

## Voraussetzungen

**Repo-Root:** `E:\Projekte\PlayerGrid`. Die Prompt-Dateien referenzieren
teilweise noch `E:\Neuer Ordner (2)\Neuer Ordner (2)` — diesen Pfad
durch das aktuelle Repo-Root ersetzen.

Prüfe zuerst, ob `docs/archive/prompts_responses/prompts/` und
`docs/archive/prompts_responses/claude_responses/` existieren und Dateien
enthalten. Falls ein Verzeichnis fehlt oder leer ist, melde das sofort und
brich ab — keine Annahmen treffen, kein Weitermachen.

## Aufgabe

Prüfe für jeden der unten genannten Prompts in
`docs/archive/prompts_responses/prompts/` (und die zugehörige Response in
`docs/archive/prompts_responses/claude_responses/`, falls vorhanden), ob die
dort beschriebene Änderung im aktiven Code (`refactor/`) tatsächlich
umgesetzt ist. `alt/` ist Legacy-Archiv und zählt nicht als aktiver Code.

## Matching Prompt → Response

Die Zuordnung erfolgt über das Dateinamen-Präfix: eine Response-Datei gehört
zu einem Prompt, wenn ihr Name mit demselben Präfix beginnt (z.B. Prompt
`I1_session_restore.txt` → Response `I1_session_restore_20260710_073253.txt`).
Mehrere Responses zum selben Präfix können existieren; der Zeitstempel im
Format `_YYYYMMDD_HHMMSS` bestimmt die Reihenfolge — die späteste ist die
relevanteste. Falls keine Response mit passendem Präfix gefunden wird, den
Prompt trotzdem prüfen und in der Ausgabe „keine Response vorhanden"
vermerken.

Für die Sonder-Prompts (ohne Buchstaben-Nummern-Präfix wie E1/F2) gilt
dieselbe Präfix-Logik, z.B. `consolidate_video_dl_prompt.txt` →
`consolidate_video_dl_response_2026-07-10.txt`. Manche Sonder-Prompts haben
keine Response-Datei — dann wie oben vermerken.

## Themen (nur dieser Batch)

- I1_session_restore, I5_download_queue, I6_dvr_clip_buffer,
  I8_silence_detection, I9_favorites_tab
- T16-6_live_cache_handoff
- Sonder-Prompts: MoveVideoDL_prompt, consolidate_video_dl_prompt,
  dvr-hand-off, fix_dl_cb_format_fallback, fix_download_target_validation,
  fix_legacy_player_imports, infra_structured_download_logs,
  row3_preview_streamer, test_dl_cb_error_paths

Ignoriere `_TEMPLATE.md` und alle anderen Themen — die kamen in Batch 1+2.

## Vorgehen pro Thema

1. Prompt-Datei lesen: Ziel, Zieldateien, Constraints extrahieren.
2. Falls vorhanden, die neueste zugehörige Response-Datei lesen.
3. Die im Prompt genannten Zieldateien unter `refactor/` prüfen, ob die
   beschriebene Funktionalität/Funktion/Fix tatsächlich vorhanden ist
   (nicht nur, ob die Datei existiert).
4. Klassifizieren:
   - **Umgesetzt** — Code entspricht der Beschreibung.
   - **Teilweise** — Kernidee vorhanden, aber Details/Edge-Cases fehlen
     (kurz benennen, was fehlt).
   - **Nicht umgesetzt** — im aktiven Code nicht auffindbar.
   - **Überholt** — durch späteren Prompt/Refactor ersetzt (verweisen worauf).

## Output

Eine Tabelle mit Spalten: Thema | Status | Fundstelle(n) in refactor/ |
Anmerkung. Am Ende eine kurze Liste der offenen Punkte (Nicht umgesetzt /
Teilweise), sortiert nach vermuteter Relevanz.

## Regeln

- Nicht raten — wenn eine Zieldatei/Funktion nicht auffindbar ist, als
  "Nicht umgesetzt" markieren, nicht stillschweigend überspringen.
- Keine Code-Änderungen vornehmen — reine Bestandsaufnahme.
- Bei Unklarheit zwischen mehreren Response-Versionen: beide kurz erwähnen,
  falls sie sich widersprechen.
