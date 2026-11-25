# Audit Batch 1/3: Themen E + F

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
`E1_download_refresh.txt` → Response `E1_download_refresh_20260710_055020.txt`).
Mehrere Responses zum selben Präfix können existieren; der Zeitstempel im
Format `_YYYYMMDD_HHMMSS` bestimmt die Reihenfolge — die späteste ist
die relevanteste. Falls keine Response mit passendem Präfix gefunden wird,
den Prompt trotzdem prüfen und in der Ausgabe „keine Response vorhanden"
vermerken.

## Themen (nur dieser Batch)

- E1_download_refresh, E2_remove_find_entry_dup, E3_tkinter_to_flet
- F1_show_download_target, F2_record_toggle_button, F3_video_trim_export,
  F4_video_suffixes, F5_thumbnail_preview, F6_status_history_tooltip

Ignoriere `_TEMPLATE.md` und alle anderen Themen — die kommen in Batch 2+3.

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
