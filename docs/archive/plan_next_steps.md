# Plan: Nächste Schritte — E/F/G-Serie + T16-6

**Status:** 📋 BACKLOG — Post-Release Features  
**Gültig ab:** 2026-06-30  
**Siehe auch:** [ROADMAP_INDEX.md](ROADMAP_INDEX.md) für Übersicht aller Roadmaps

**Zweck:** Sammlung von kleineren Bugfixes, UX-Features und Verbesserungen für nach dem Release.  
**Hinweis:** Erledigte Schritte: siehe `docs/plan_next_steps_archive.md`

---

## TL;DR — Zusammenfassung

**Dieser Plan:** Post-Release Feature-Backlog — E/F/G/H/I-Serie + T16-6.  
**Umfang:** 30+ kleine bis mittlere Tasks (Bug-Fixes, UX-Features, Komfort).  
**Zeitrahmen:** Nach DIST2 Release bestanden. Nicht Teil des aktuellen `plan_final.md`.  
**Priorität:** Niedrig. Nur nach erfolgreicher Release in `plan_final.md` durchführen.  
**Nächster Schritt:** Nachdem `plan_final.md` komplett ist (11–19 Tage), diese Features iterativ umsetzen.

---

## Offene Schritte (Übersicht)

| Schritt | Item | Status |
|---------|------|--------|
| E1 | download-refresh loop: return→continue | offen |
| E2 | _find_entry Duplikat entfernen | offen |
| E3 | Tkinter-Dialoge → Flet AlertDialog/FilePicker | offen |
| F1 | Download-Ziel im Dialog anzeigen | offen |
| F2 | Aufnahme-Toggle-Button auf Playerkarte | obsolet — ersetzt durch Auto-Record (`docs/plan_auto_record_keep_delete.md`) |
| F3 | Video-Trim-Export für Dateien | offen |
| F4 | VIDEO_SUFFIXES + Dateiauswahl erweitern | offen |
| F5 | Thumbnail-Vorschau für Playereinträge | offen |
| F6 | Status-Verlauf (Tooltip auf Statuszeile) | offen |
| G1 | rcw3 — Viewport-Refresh prüfen/abschließen | offen |
| G2 | volume-controls Restaufgaben | offen |
| G3 | video-del Integration in add_sources | offen |
| G4 | av-sync Analyse + Fix | offen |
| G5 | roomcards-slow-refresh | offen |
| G6 | yt-dlp Stream-URL-Auflösung für Nicht-CB-Seiten | offen |
| H1 | SQLite-Datenbank für Video-Metadaten | offen |
| I1 | Sitzungswiederherstellung (letzte Quellen beim Start anbieten) | offen |
| I5 | Download-Warteschlange (max N gleichzeitig) | offen |
| I6 | DVR-Clip-Buffer (letzte X Sekunden speichern) | offen |
| I8 | Silence-Detection nach Export (Schnittmarken) | offen |
| I9 | Favoriten-Tab im Player | offen |
| T16-6 | Test-Suite Restfehler (~14 Failures) | erledigt |

---

## E-Serie — Bugfixes / Code-Qualität

### E1: `_download_refresh_loop` — `return` entfernen · Effort: low · ~5 min

**Problem:** Bei einem transienten Fehler bricht die Refresh-Schleife dauerhaft ab.

**Datei:** `refactor/player/player_download_mixin.py:59`

```python
# vorher
except Exception as e:
    print(f"[WARN] download-refresh: {e}")
    return

# nachher — return entfernt, Schleife läuft weiter
except Exception as e:
    print(f"[WARN] download-refresh: {e}")
```

**Verifikation:**
```powershell
python -m py_compile refactor/player/player_download_mixin.py
```

**Commit:** `Fix download-refresh loop: survive transient exceptions`

---

### E2: Duplikates `_find_entry` entfernen · Effort: low · ~10 min

**Problem:** `_find_entry` identisch in `player_state_mixin.py:64` und `player_sources_mixin.py:17`.

**Fix:** Definition aus `player_sources_mixin.py` entfernen. MRO in `player_grid.py` prüfen — `PlayerStateMixin` muss vor `PlayerSourcesMixin` stehen.

**Dateien:** `refactor/player/player_sources_mixin.py`, `refactor/player/player_grid.py`

**Verifikation:**
```powershell
python -m py_compile refactor/player/player_sources_mixin.py refactor/player/player_grid.py
python .\alt\archive\_verify_player_grid.py
```

**Commit:** `Remove duplicate _find_entry from PlayerSourcesMixin`

---

### E3: Tkinter-Dialoge → Flet AlertDialog / FilePicker · Effort: medium · ~1h

**Problem:** Eingabe-Dialoge öffnen ein separates tkinter-Fenster → Rechtsklick/Einfügen unzuverlässig, kein Dark Mode, zweites Taskleisten-Fenster.

**Vorbild:** `open_record_dialog()` in `player_dialogs_mixin.py` nutzt bereits `ft.AlertDialog` korrekt.

**Fix:**
- `_prompt_single_line()`, `_prompt_multi_line()`, `_confirm_duplicate()`, `_prompt_history_selection()` → `ft.AlertDialog` mit `ft.TextField`/`ft.ListView`
- `pick_local_files()` → `ft.FilePicker` (in `__main__.py` prüfen ob bereits registriert)
- `_attach_text_context_menu()` entfällt komplett (Flet TextField hat natives Copy/Paste)

**Dateien:** `refactor/player/player_dialogs_mixin.py`, `refactor/player/__main__.py`

**Verifikation:**
```powershell
python -m py_compile refactor/player/player_dialogs_mixin.py refactor/player/__main__.py
powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1
```

**Commit:** `Replace tkinter input dialogs with Flet AlertDialog and FilePicker`

---

## F-Serie — UX / Features

### F1: Download-Ziel im Dialog anzeigen · Effort: low · ~15 min

**Fix:** Nicht-editierbaren `ft.Text` (color=OUTLINE, size=11) mit `self._display_download_dir()` unter dem Dateinamen-Feld im Download-Dialog einfügen. `_display_download_dir()` ist in `player_sources_mixin.py:45` bereits vorhanden.

**Commit:** `Show download target directory in download dialog`

---

### F2: Aufnahme-Toggle-Button auf Playerkarte · Effort: medium · ~45 min

**Fix:** `ft.IconButton(icon=ft.Icons.FIBER_MANUAL_RECORD)` in den Card-Overlay (`_build_player_card` in `player_render_mixin.py`) einfügen, neben dem DOWNLOAD-Button.
- Kein aktiver Job → `icon_color=WHITE`, Klick startet `start_recording(entry["original_src"])`
- Aktiver Job → `icon_color=RED`, Klick stoppt via `stop_download(job_id)`
- State aus `_entry_related_download_jobs(entry)` ableiten
- Button-Referenz im entry-Dict speichern; `_refresh_player_detail_entry()` aktualisiert Icon-Farbe

**Dateien:** `refactor/player/player_render_mixin.py`, `refactor/player/player_recording_mixin.py`

**Commit:** `Add record toggle button to player card overlay`

---

### F3: Video-Trim-Export für Dateien · Effort: medium · ~1h

**Fix:** Neuer Eintrag „Zeitbereich exportieren..." im `PopupMenuButton` der Playerkarte (nur sichtbar wenn `entry["source_type"]` eine lokale Datei ist). Öffnet `ft.AlertDialog` mit zwei `ft.TextField` für Start und Ende (Format `mm:ss`). Baut ffmpeg-Befehl:
```
ffmpeg -ss <start> -to <end> -i <datei> -c copy <datei_trim.mkv> -y
```

**Neue Funktion:** `_export_time_range(entry, start_seconds, end_seconds)` in `player_recording_mixin.py`

**Commit:** `Add time-range export for local video files`

---

### F4: VIDEO_SUFFIXES und Dateiauswahl erweitern · Effort: low · ~15 min

**Fix:**
- `player_download_mixin.py:16` — `.flv .m4v .wmv .vob .m2ts .3gp` hinzufügen
- `download_jobs.py:10` — Konstante angleichen (oder durch Import ersetzen)
- `player_dialogs_mixin.py:94` — Dateiauswahl-Filter ergänzen

**Commit:** `Extend VIDEO_SUFFIXES with common formats (.flv, .m4v, .wmv, .vob, .m2ts, .3gp)`

---

### F5: Thumbnail-Vorschau für Playereinträge · Effort: high · ~2h

**Fix:** Nach `add_sources()` für lokale Dateien (`file:///`-Quellen und abgeschlossene Downloads) ffmpeg-Frame-Extraktion als async Task:
```
ffmpeg -ss 5 -i <datei> -vframes 1 -vf scale=160:-1 <tmp.jpg> -y
```
Ergebnis als `ft.Image(src=tmppath, width=160)` in einem `ft.Tooltip` am `detail_status`-Control anzeigen. Thumbnail-Pfad in `entry["thumbnail_path"]` speichern.

**Neue Funktion:** `_generate_entry_thumbnail(entry)` in `player_sources_mixin.py`

**Commit:** `Add ffmpeg thumbnail preview for local video entries`

---

### F6: Status-Verlauf (Tooltip auf Statuszeile) · Effort: medium · ~45 min

**Fix:** `self._status_history: list[str]` (max. 20 Einträge, FIFO) bei jedem Schreiben auf `self.status.value` befüllen. Statuszeile in `ft.Tooltip`-Container einwickeln — Tooltip-Text zeigt die letzten Meldungen zeilenweise.

**Dateien:** `refactor/player/player_render_mixin.py` (Status-Widget-Aufbau), ggf. `player_grid.py`

**Commit:** `Add status message history via status bar tooltip`

---

## G-Serie — Offene TODOs aus TODO.md

### G1: rcw3 — Viewport-Refresh abschließen · Effort: low · ~20 min

**Status:** Hover-Handler und JpegStreamer laufen (per TODO.md). Geplante Schritte noch offen: Preview-Refresh-Logik für sichtbare Karten (nicht nur on-hover).

**Aktion:**
1. `refactor/roomcards/browser.py` und `browser_render.py` lesen
2. Entscheiden: automatische Vorschau für sichtbare Karten beim Tab-Öffnen → implementieren
3. Oder: aktueller Hover-only-Ansatz reicht → TODO als done markieren

**Commit:** `Complete rcw3: viewport-refresh or mark hover-only as sufficient`

---

### G2: volume-controls — Restaufgaben · Effort: medium · ~45 min

**Status:** Per-Player-Slider läuft (commit 08952bf). Noch offen:
- `on_change` → `on_change_end` (nicht per Pixel feuern)
- Master-Volume-Slider (alle Player gleichzeitig)
- Presets: 4 schnelle Buttons (25/50/75/100)

**Dateien:** `refactor/player/player_state_mixin.py` (Handler), `refactor/player/player_render_mixin.py` (UI)

**Commit:** `Volume: on_change_end, master slider, quick presets`

---

### G3: video-del — Integration in add_sources / download_strategy · Effort: medium · ~45 min

**Status:** Inventar erstellt (d96503c), `refactor/runtime/video_dl/` vorhanden (02ae2eb). Noch offen: nicht-Chaturbate HLS-Quellen und yt-dlp-Fallback korrekt routen.

**Vorgehen:**
- `download_strategy.py` — nicht-CB HLS-URLs auf `video_dl`-Runner routen (aktuell nur `hls_master` für CB)
- `add_sources()` — `file:///`-Quellen ohne Auflösungsversuch direkt akzeptieren
- Realtest: lokale Datei, externe HLS-URL, CB-Handoff

**Commit:** `Route non-CB HLS sources through video_dl and clean up add_sources`

---

### G4: av-sync — Analyse + Fix · Effort: high · ~2h

**Status:** Nur TODO angelegt (5dbf48c: aresample in HLS bereits ergänzt).

**Vorgehen:**
1. `refactor/runtime/dl_cb.py` und `hls_download.py` — Timestamp-Deltas bei Playback instrumentieren
2. AV-Drift reproduzieren (HLS + ffmpeg-Samples)
3. Korrektur: Sync-Offset oder `-avoid_negative_ts make_zero` prüfen (in `hls_download.py` bereits vorhanden)
4. Regressionstest in `_verify_player_grid.py`

**Commit:** `Improve AV-sync: instrumentation and timestamp correction`

---

### G5: roomcards-slow-refresh — Tag-Klick und Reset · Effort: medium · ~45 min

**Status:** Plan festgelegt, nichts implementiert.

**Problem:** Tag-Klicks reagieren erst nach mehreren Sekunden; Reset/Aktualisieren hinterlässt leere Ansicht.

**Fix:**
- `_on_tag_check_change()` / `reset_filters()` — sofort UI aktualisieren (mit letztem gültigem Payload in `self._last_room_payload`), danach Netzwerk-Reload
- `refresh_roomcard_images()` — bei leerem Ergebnis nicht Grid leeren, sondern Status setzen

**Dateien:** `refactor/roomcards/browser_actions.py`, `refactor/roomcards/browser_render.py`

**Commit:** `Fix roomcards: instant tag-filter response and non-blank reset`

---

### G6: yt-dlp Stream-URL-Auflösung für Nicht-CB-Seiten · Effort: medium · ~1h

**Problem:** URLs von Twitch, Stripchat, BongaCams, YouTube Live etc. werden nicht aufgelöst.

**Lösung:** `yt-dlp --get-url <url>` extrahiert die direkte Stream-URL (m3u8), die dann in flet_video geladen wird.

**Änderungen:**

1. `refactor/runtime/download_strategy.py` — neuer Typ `"ytdlp_stream"` für http(s)-URLs die nicht CB sind und nicht direkt auf `.m3u8` enden
2. `refactor/player/player_sources_mixin.py` — in `_resolve_playback_source()`:
   ```python
   result = subprocess.run(
       [resolve_command("yt-dlp"), "--get-url", "--no-playlist", src],
       capture_output=True, text=True, timeout=15
   )
   resolved = result.stdout.strip().splitlines()[0]
   if resolved.startswith("http"):
       return resolved
   ```
3. Fehlerfall: yt-dlp liefert nichts → `last_error` setzen, Quelle überspringen

**Unterstützte Seiten:** Twitch, Stripchat, BongaCams, YouTube Live, Kick + alle yt-dlp-Extraktoren.

**Verifikation:**
```powershell
python -m py_compile refactor/runtime/download_strategy.py refactor/player/player_sources_mixin.py
```

**Commit:** `Add yt-dlp stream URL resolution for non-Chaturbate sources`

---

---

## H-Serie — Datenbank / Persistenz

### H1: SQLite-Datenbank für Video-Metadaten · Effort: medium · ~1.5h

**Kontext:** Aktuell speichert `settings.py` abgeschlossene Downloads als JSON-Liste (`.download_history.json`, max. 200 Einträge). Kein Suchindex, kein Metadaten-Schema, keine Dauer, kein Thumbnail-Pfad.

**Ziel:** SQLite-Datenbank als Ersatz — unbegrenzte Einträge, schnelle Suche, erweiterbare Felder. Python `sqlite3` ist built-in, keine neue Abhängigkeit.

---

**H1a — Neues Modul `refactor/runtime/download_db.py`**

Datenbankpfad: `DATA_DIR / "downloads.db"` (neben den bestehenden `.json`-Dateien)

Schema:
```sql
CREATE TABLE IF NOT EXISTS downloads (
    id            INTEGER PRIMARY KEY,
    room          TEXT    NOT NULL,
    room_name     TEXT    NOT NULL,
    source_type   TEXT    NOT NULL DEFAULT '-',
    platform      TEXT    NOT NULL DEFAULT '',
    state         TEXT    NOT NULL DEFAULT 'finished',
    returncode    INTEGER NOT NULL DEFAULT 0,
    size_bytes    INTEGER NOT NULL DEFAULT 0,
    duration_sec  REAL,
    output_file   TEXT,
    thumbnail_path TEXT,
    notes         TEXT    NOT NULL DEFAULT '',
    started_at    TEXT    NOT NULL,
    ended_at      TEXT
)
```

Öffentliche API:
- `init_db() -> None` — DB + Tabelle anlegen falls nicht vorhanden
- `upsert_download(entry: dict) -> None` — INSERT OR REPLACE
- `load_downloads(limit=500, search: str | None = None) -> list[dict]` — SELECT mit optionalem LIKE-Filter auf room_name/output_file
- `migrate_from_json(json_path: Path) -> int` — liest bestehende JSON, schreibt in DB, gibt Anzahl migrierter Einträge zurück

**platform**-Ableitung aus `room`-URL:
```python
def _derive_platform(room: str) -> str:
    if "chaturbate.com" in room: return "chaturbate"
    if "stripchat.com" in room:  return "stripchat"
    if "bongacams.com" in room:  return "bongacams"
    return "other"
```

---

**H1b — Integration in `refactor/runtime/settings.py`**

- `save_completed_download_history()` → zusätzlich `upsert_download()` für jeden Eintrag aufrufen
- `load_completed_download_history()` → primär aus DB laden (`load_downloads()`), JSON als Fallback wenn DB noch nicht existiert
- `MAX_COMPLETED_DOWNLOAD_HISTORY` bleibt für die JSON-Kompatibilität, gilt aber nicht mehr für die DB

---

**H1c — ffprobe-Dauer nach Download-Abschluss**

In `player_download_mixin.py` wo ein Download als `finished` markiert wird:
```python
async def _extract_duration(output_file: Path) -> float | None:
    ffprobe = resolve_command("ffprobe")
    if not ffprobe or not output_file.exists():
        return None
    proc = await asyncio.create_subprocess_exec(
        ffprobe, "-v", "quiet", "-show_entries", "format=duration",
        "-of", "json", str(output_file),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
    )
    out, _ = await proc.communicate()
    try:
        return float(json.loads(out)["format"]["duration"])
    except Exception:
        return None
```
Ergebnis in `entry["duration_sec"]` speichern und in DB schreiben.

---

**H1d — Migration beim ersten Start**

In `__main__.py` oder `player_grid.py` beim Start:
```python
from refactor.runtime.download_db import init_db, migrate_from_json
init_db()
if DOWNLOAD_HISTORY_CONFIG.exists():
    n = migrate_from_json(DOWNLOAD_HISTORY_CONFIG)
    if n > 0:
        print(f"[INFO] {n} Downloads aus JSON in DB migriert")
```

---

**Verifikation:**
```powershell
python -m py_compile refactor/runtime/download_db.py refactor/runtime/settings.py
python .\alt\archive\_verify_player_grid.py
```

Manuell: App starten, einen Download abschließen, prüfen ob `data/downloads.db` angelegt wurde und den Eintrag enthält (z.B. mit DB Browser for SQLite oder `python -c "import sqlite3; ..."`)

**Commit:** `Add SQLite download database with metadata schema and JSON migration`

---

## I-Serie — Komfort / Langzeitnutzung

### I1: Sitzungswiederherstellung · Effort: low · ~20 min

**Fix:** Beim Schließen aktive Quellen (alle `entry["original_src"]`) in `app_settings.json` unter Key `last_session_sources` schreiben. Beim nächsten Start prüfen ob der Key vorhanden ist → `ft.AlertDialog` anbieten: "Letzte Sitzung wiederherstellen? (N Quellen)". Bei Bestätigung: `add_sources(last_session_sources)`.

**Dateien:** `refactor/runtime/settings.py` (Lese/Schreib-Helfer), `refactor/player/player_window_mixin.py` (Schließen-Hook), `refactor/player/__main__.py` oder `player_grid.py` (Start-Dialog)

**Commit:** `Add session restore: offer to reopen last sources on startup`

---

### I5: Download-Warteschlange · Effort: medium · ~45 min

**Problem:** Alle Downloads starten sofort. Bei vielen gleichzeitigen Downloads (ohne aktive Player) Ressourcenkonkurrenz.

**Fix:** Konstante `MAX_CONCURRENT_DOWNLOADS = 3` in `player_download_mixin.py`. Zähle laufende Jobs (`returncode is None`). Wenn Limit erreicht → neuen Job in `self._download_queue: list[dict]` stellen statt sofort zu starten. Nach jedem Job-Abschluss Queue prüfen und nächsten starten.

**Dateien:** `refactor/player/player_download_mixin.py`, `refactor/player/player_recording_mixin.py`

**Commit:** `Add download queue with configurable concurrency limit`

---

### I6: DVR-Clip-Buffer · Effort: high · ~2h

**Problem:** Interessante Momente können nicht nachträglich gespeichert werden wenn vorher keine Aufnahme aktiv war.

**Fix:** Neuer Menüpunkt "Letzten Clip speichern (30s)..." im MORE_VERT-Menü für Live-Player. Startet ffmpeg mit `-t 30` auf den letzten 30 Sekunden des HLS-Streams via `hls_download` mit `-live_start_index -3` (HLS-Segments rückwärts). Ausgabe als `<room>_clip_<timestamp>.mkv` im Download-Verzeichnis.

**Neue Funktion:** `_save_dvr_clip(entry, duration_sec=30)` in `player_recording_mixin.py`

**Commit:** `Add DVR clip-save: capture last N seconds of live stream`

---

### I8: Silence-Detection nach Export · Effort: medium · ~45 min

**Kontext:** Erweiterung von F3 (Trim-Export). Nach dem Export optional `ffmpeg silencedetect` laufen lassen um Stellen >30s Stille als Schnittvorschläge zu liefern.

**Fix:** Im Export-Dialog (F3) optionale Checkbox "Stille erkennen nach Export". Nach Abschluss des ffmpeg-Exports:
```
ffmpeg -i <out> -af silencedetect=noise=-40dB:d=2 -f null - 2>&1
```
Ausgabe parsen → Zeitstempel in `ft.AlertDialog` anzeigen: "Gefundene Stille: 02:15–02:48, 07:30–08:01 — als Schnittmarken übernehmen?". Bestätigung öffnet Trim-Dialog vorausgefüllt.

**Neue Funktion:** `_detect_silence(file_path)` in `player_recording_mixin.py`

**Commit:** `Add silence detection after trim export`

---

### I9: Favoriten-Tab im Player · Effort: low · ~20 min

**Problem:** Gespeicherte Favoriten-Rooms sind nur über Roomcards erreichbar.

**Fix:** Neuer Tab oder Bereich im Player (z.B. neben der Quellliste) der die gespeicherten `roomcard_favorites` aus Settings als klickbare Kacheln zeigt. Klick → `add_sources([room_url])`. Daten sind in `refactor/runtime/settings.py` bereits vorhanden (Load-Funktion für Favoriten prüfen oder anlegen).

**Dateien:** `refactor/player/player_render_mixin.py` (Tab/Panel), `refactor/runtime/settings.py` (Favoriten-Lesen)

**Commit:** `Add favorites panel to player for quick room access`

---

## T16-Serie — Test-Suite-Restmigration

### T16-6: Live-Cache, Growing-File, Close-Window, Roomcards-Handoff · ~14 Fehler

**T16-6a — Live-Cache Verzeichnis:** Test erwartet Download-Dir, Code schreibt in Temp-Dir → kleinste Korrektur.

**T16-6b — Growing-File-Refresh (5 Tests):** Playlist-Reload-Logik geändert → Tests anpassen.

**T16-6c — Close-Window Live-Cache-Prompts (3 Tests):** Methode umbenannt → per grep finden und anpassen.

**T16-6d — Roomcards-Handoff (2 Tests):** Handoff-Signatur geändert → Mocks anpassen.

**Verifikation:**
```powershell
python .\alt\archive\_verify_player_grid.py
# Ziel: 0 Fehler
```

**Commit:** `T16-6: Fix live-cache, growing-file, close-window and handoff test drift`

---

## Verifikation (alle Schritte)

```powershell
python -m py_compile refactor/player/player_download_mixin.py refactor/player/player_dialogs_mixin.py refactor/player/player_render_mixin.py refactor/player/player_recording_mixin.py refactor/player/player_state_mixin.py refactor/roomcards/browser_actions.py refactor/roomcards/browser_render.py
python .\alt\archive\_verify_player_grid.py
```

---

## Empfohlene Reihenfolge in run_plan.ps1

| Batch | Steps | Grund |
|-------|-------|-------|
| 1 | E1, E2, F4 | keine Abhängigkeiten, verschiedene Dateien |
| 2 | E3 | Basis für F1, F2 (Dialog-Infra) |
| 3 | F1, F4, G1, G5 | unabhängig voneinander |
| 4 | F2, F3, F6 | Player-Card-Änderungen |
| 5 | F5, G2 | render + state |
| 6 | G3, G4 | download_strategy + av-sync |
| 7 | T16-6 | nach allen Code-Änderungen |

---

🔗 **Zurück zu:** [ROADMAP_INDEX.md](ROADMAP_INDEX.md)
