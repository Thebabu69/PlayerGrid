# Plan: Auto-Record mit Behalten/Löschen-Dialog (ersetzt F2)

**Status:** Abgeschlossen (2026-07-10)
**Datum:** 2026-07-10
**Ersetzt:** F2 (Record-Toggle-Button) — obsolet, da Aufnahme automatisch läuft

## Anforderung

Jeder Live-/Stream-Quelle, die im Player geöffnet wird, wird automatisch von Beginn an
aufgezeichnet — direkt ins eingestellte Download-Verzeichnis (kein Temp-Verzeichnis).
Endet der Stream (oder wird die Karte geschlossen), fragt ein Dialog, ob die Aufnahme
behalten oder gelöscht werden soll.

**Festlegungen:**
- Nur Live-/Stream-Quellen; lokale Dateien werden nicht aufgezeichnet.
- Keine Abschalt-Einstellung in v1; stattdessen Warnmeldung bei knappem Speicherplatz.
- Ohne Antwort (Crash/App-Ende) wird die Datei behalten, nie stillschweigend gelöscht.

## Fortschritt

- [x] Schritt 1: `is_live_recordable_source()` in `download_strategy.py` (Rooms, HLS, Site-URLs; nicht lokal/direct_media/unsupported) — Dry-Run grün
- [x] Schritt 2: `auto_record_source()` in `player_recording_mixin.py`; Hook in `add_sources()`, Ergebnis als `entry["auto_record"]`
- [x] Schritt 3: `_warn_if_low_disk_space()` — Warnung unter 5 GB (`LOW_DISK_SPACE_THRESHOLD_BYTES`), Aufnahme startet trotzdem
- [x] Schritt 4: Recorder-Stop bei Stream-Ende (`_refresh_entry_stream_statuses`) und Karten-Schließen; `_stop_auto_record_for_entry()`; Dialog-Hook noch Platzhalter (Default: behalten)
- [x] Schritt 5: `_prompt_keep_or_delete_recording()` + tkinter-Dialog `_prompt_recording_keep_action()` („Aufnahme beendet", Behalten/Löschen); Default bei Fenster-Schließen/ImportError: behalten; Löschen via `_unlink_path_with_retries()`; kein Dialog ohne Datei — Dry-Run für alle drei Fälle grün
- [x] Schritt 6: 5 Regressionstests in `alt\archive\_verify_player_grid.py` (lokal/Stream/Löschen/Behalten/Stop-Fehlerfall) — alle PASS
- [x] Schritt 7: F2 in `docs/archive/plan_next_steps.md` als obsolet markiert; Abschnitt in `docs/TODO.md` ergänzt

Verifier-Stand: identische Failures wie Baseline (18), keine neuen durch diese Änderungen.

## Schritte

1. **Quellklassifizierung nutzen** — `download_strategy.py` entscheidet, ob eine Quelle
   ein Live-/Stream-Typ ist; lokale `file:///`-Quellen werden übersprungen.
2. **Auto-Record beim Karten-Start** — beim Aufbau der Playerkarte
   (`add_sources()` / `room_playback.py`) die vorhandene Record-Start-Methode
   (`player_recording_mixin.py`) automatisch aufrufen; Zielpfad = eingestelltes
   Download-Verzeichnis aus `runtime/settings.py`, Auto-Naming wie bisher (`.mkv`).
3. **Speicherplatz-Warnung** — vor Record-Start freien Platz auf dem Download-Laufwerk
   prüfen (`shutil.disk_usage`); unter einem benannten Schwellwert (z. B. 5 GB)
   deutsche Warnmeldung anzeigen, Aufnahme startet trotzdem.
4. **Stream-Ende erkennen** — Playback-Ende und Karten-Entfernen als Trigger;
   Recorder sauber stoppen (bestehende Stop-Methode).
5. **Behalten/Löschen-Dialog** — deutscher Dialog mit Dateiname und Dateigröße:
   „Aufnahme behalten?" → Behalten: Datei bleibt im Download-Verzeichnis;
   Löschen: Datei wird entfernt.
6. **Regressionstests** — in `alt\_verify_player_grid.py`: (a) lokale Quelle startet
   keine Aufnahme, (b) Stream-Quelle startet Aufnahme, (c) Löschen entfernt Datei,
   (d) Fehlerfall: Stop ohne laufende Aufnahme bleibt sicher.
7. **Doku-Sync** — F2 in `docs/TODO.md` als obsolet markieren, diesen Plan verlinken.

## Betroffene Dateien (erwartet)

- `refactor/player/player_recording_mixin.py`
- `refactor/player/room_playback.py` bzw. `player_sources_mixin.py`
- `refactor/player/player_dialogs_mixin.py`
- `refactor/runtime/settings.py` (nur lesend: Download-Verzeichnis)
- `alt/_verify_player_grid.py`
- `docs/TODO.md`
