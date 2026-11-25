# Spezifikations- und Feature-Inventar: Bereich B & Bereich E

**Berichtersteller:** Survey Spec Miner 2  
**Datum:** 2026-10-08  
**Geltungsbereich:**
- **Bereich B:** Download & Aufnahme (FA-DL-01 bis FA-DL-28 inkl. FA-DL-18b)
- **Bereich E:** Querschnitt, Qualität & Non-blocking (FA-QS-01 bis FA-QS-12)

---

## 1. Übersicht & Primärquellen

Die Spezifikationsanalyse stützt sich auf folgende autoritative Quellen:
1. `E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md` (Verbindliche Nutzerentscheidungen und Richtlinien)
2. `E:\Projekte\PlayerGrid\docs\active\FUNKTIONALE_ANFORDERUNGEN.md` (Autoritative Funktionsspezifikation)
3. `E:\Projekte\PlayerGrid\docs\active\UMSETZUNGSPLAN.md` (Meilensteine, Schritte 1–5, 8, 10, 12)
4. Quellcode unter `src/`:
   - `src/runtime/settings.py` (Single State Store, Normalisierung, atomare I/O)
   - `src/runtime/download_strategy.py` (Klassifikation und Tool-Bedarf)
   - `src/runtime/dl_cb.py` (Aufnahme-Engine für Chaturbate/xHamster, 2K/1080p, Loudnorm, Cleanup)
   - `src/runtime/hls_download.py` (Direkter HLS-Downloader, A/V-Muxing, Sync-Filter)
   - `src/runtime/video_trim.py` (CLI für verlustfreies Schneiden)
   - `src/runtime/video_converter.py` (NVENC 4K -> 2K Downscaling)
   - `src/runtime/dvr_handoff.py` (DVR Ringpuffer & Handoff-Architektur)
   - `src/player/player_download_mixin.py` (Lifecycle, Downloadpanel, Duplikatschutz, Queue-Deaktivierung)
   - `src/player/player_recording_mixin.py` (Auto-Aufnahme, Keep/Delete, Speicherprüfung, Part-Bereinigung)
   - `src/player/room_keys.py` & `src/player/player_state_mixin.py` (Canonical Room Keys, Prozessbaum-Terminierung)
   - `src/ui/player_dialogs_mixin.py` (Sammeldialoge, Speichern/Löschen, Audio-Settings)
   - `src/ui/player_window_mixin.py` (Soft-Close, Beenden mit aktiven Aufnahmen, Non-blocking)
5. Test-Suiten:
   - `tests/ui/test_nonblocking_ui_handlers.py` (AST-Prüfung auf Flet Mainthread-Blocker)
   - `tests/verify_player_grid.py` (Unit-Verifier)
   - `tests/check_flet_api.py` (Flet 0.85/0.86 Kompatibilität)
   - `tests/verify_web_ui.py` (Playwright E2E)

---

## Features Discovered

### Bereich B: Download und Aufnahme (FA-DL-01 bis FA-DL-28)

| # | Category | Feature | Description | Inputs | Outputs | Error Behavior | Discovered Via |
|---|----------|---------|-------------|--------|---------|----------------|----------------|
| FA-DL-01 | Download | Quellenklassifikation & Strategie | Automatische Klassifizierung der URL via `download_strategy.py` in Chaturbate, xHamster, HLS-Master, HLS-Media, Datei oder HTTP. | URL-String (Room/HLS/File) | `DownloadStrategy` Objekt (Runner: `dl_cb`, `video_dl` oder `None`; required tools) | Fallback auf `unsupported` / `http_url`; fehlende Tools werden formatiert gemeldet. | `FUNKTIONALE_ANFORDERUNGEN.md`, `download_strategy.py` |
| FA-DL-02 | Download | Chaturbate / Web-URL Download | Starten von `yt-dlp` + `ffmpeg` via Runner `dl_cb.py`, Ausgabe als `.mkv` mit Zeitstempel-Namen im Download-Ordner. | Room-URL, Zielverzeichnis, optionale Metadaten | `.mkv` Videodatei, Protokoll in `data/` | Fehlermeldung in Statusleiste und UI; Prozess-Exitcode ungleich 0 markiert Job als `error`. | `FUNKTIONALE_ANFORDERUNGEN.md`, `dl_cb.py` |
| FA-DL-03 | Download | HLS Master-Playlist & Dateiname | Master-Playlist wählt Variante mit höchster Bandbreite / Auflösung (>=1080p). Benutzerdefinierter Dateiname ist nur hier im Dialog editierbar. | HLS Master-URL, optionaler Custom-Filename | `.mp4` / `.mkv` Video, gemuxt | Bei fehlenden Segmenten Retry; bei ungültiger Playlist Abbruch mit Fehlermeldung. | `FUNKTIONALE_ANFORDERUNGEN.md`, `hls_download.py` |
| FA-DL-04 | Download | Validierung des Download-Pfads | Zielverzeichnis wird portabel validiert (`settings.py::load_download_dir`); kein fest verdrahteter Pfad; automatische Ordnererstellung (`mkdir`). | Pfad-String oder leer | Validierter `Path` (Fallback auf `data/Downloads`) | Ungültige/unlesbare Pfade fallen sicher auf Standard-Downloadverzeichnis zurück. | `FUNKTIONALE_ANFORDERUNGEN.md`, `settings.py` |
| FA-DL-05 | Aufnahme | Auto-Aufnahme für Live-Streams | Automatisches Starten einer Aufnahme direkt in den Downloadordner, sobald ein Live-Stream geladen wird; Abfrage beim Schließen. | Live-Stream-Quelle in `add_sources()` | Hintergrund-Downloadjob, Eintrag in `active_downloads` | Wenn Tools fehlen: deutsche Statusmeldung ("Auto-Aufnahme nicht gestartet — Tool fehlt: ..."); Stream läuft normal weiter. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_recording_mixin.py` |
| FA-DL-06 | Aufnahme | Sichtbare Aufnahmefehler | Fehlgeschlagene Aufnahmen werden im Status und Downloadpanel rot als Fehler signalisiert, niemals fälschlich als Erfolg. | Fehlgeschlagener Subprozess / Returncode != 0 | Rote Status-Pille, Fehlertext, Log-Eintrag in `data/download_errors.log` | Fehlerstatus bleibt erhalten, `size_bytes` und Fehlercode werden angezeigt. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_download_mixin.py` |
| FA-DL-07 | Download | Download-Panel Realtime-Aktualisierung | Panel listet aktive und beendete Downloads auf; Aktualisierung erfolgt über asynchronen 1s-Loop (`_download_refresh_loop`). | State der Download-Jobs | Flet UI DataTable Controls, Fortschrittsbalken, Ratenanzeige | Exceptions im Refresh-Loop werden isoliert gefangen und im Runtime-Log protokolliert, ohne den Loop zu beenden. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_download_mixin.py` |
| FA-DL-08 | Aufnahme | Duplikatschutz: Exakt ein Recorder pro Raum | Canonical Room-Key Prüfung (`_find_active_download`, `room_keys.py`) verhindert Mehrfach-Recorder für denselben Raum über URL-Varianten. | Room-URL, Metadaten, Start-Key | Neuer Job nur bei Einzigartigkeit; sonst Bestätigungsdialog oder Abbruch | Verhindert parallele Recorder für denselben Raum; warnt Nutzer im UI. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_state_mixin.py`, `room_keys.py` |
| FA-DL-09 | Prozess | Kaskadiertes Prozessbaum-Beenden | Beim App-Ende oder Stop werden alle `ffmpeg`-, `yt-dlp`- und Recorder-Prozessbäume zweistufig beendet (`q\n` an stdin, dann `taskkill /T /F`). | `subprocess.Popen` Instanz, Timeout | Vollständig bereinigter Prozessbaum, keine Waisen im Task-Manager | Nach 1s Timeout greift harter Kill via OS; `_wait_for_process_exit` stellt Terminierung sicher. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_state_mixin.py` |
| FA-DL-10 | Download | Persistente Downloadliste | Liste beendeter Downloads wird persistent in `data/.download_history.json` gespeichert; gelöschte Einträge bleiben entfernt. | Liste der `completed_downloads` | Atomar geschriebene `.download_history.json` | Korrupte oder fehlende History erzeugt leere Liste; atomarer Write verhindert Korruption. | `FUNKTIONALE_ANFORDERUNGEN.md`, `settings.py` |
| FA-DL-11 | Download | Unbegrenzte Download-Parallelität | Downloads laufen unbegrenzt parallel; künstliche Beschränkung (`MAX_CONCURRENT_DOWNLOADS = 3`) und Queue-Warteschlange sind deaktiviert. | Beliebig viele parallele Download-Starts | Parallele Jobs ohne Verzögerung | Systemressourcen steuern Last; kein künstliches Blockieren im Code. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_download_mixin.py` |
| FA-DL-12 | Video | Video-Trim & 4K->2K Konvertierung | CLI-Tool zum verlustfreien Schneiden (`video_trim.py`) sowie GPU-basiertes Downscaling von 4K (>=2160p) zu 2K (1440p) via NVENC. | Videodatei `.mkv`/`.mp4`, Event-Log | Getrimmte / konvertierte Datei (`*_trimmed.mkv`, `*_2k.mkv`) | Wenn kein NVENC vorhanden: CPU-Fallback (`libx264`); bei Fehler bleibt Original unverändert. | `FUNKTIONALE_ANFORDERUNGEN.md`, `video_trim.py`, `video_converter.py` |
| FA-DL-13 | Handoff | DVR-Segment-Handoff (Reserve) | Modul zur atomaren Segmentübergabe (`.part` -> `os.replace`) und Heartbeat-Benachrichtigung für Ringpuffer-Wiedergabe. | Segmentpfad, Recording-Key | Atomar veröffentlichtes Segment, Heartbeat-JSON | Reservetechnologie, im Standard-Playerpfad bewusst nicht aktiv. | `FUNKTIONALE_ANFORDERUNGEN.md`, `dvr_handoff.py` |
| FA-DL-14 | Analyse | Silence- und Freeze-Erkennung | ffmpeg-Filter `silencedetect` und `freezedetect` erfassen Aussetzer und schreiben strukturierte JSON-Events in `data/download_errors.log`. | ffmpeg stderr Output | JSON-Zeilen in `download_errors.log` | Abbruch der Aufnahme ist absichtlich deaktiviert (`silence/freeze_detection_enabled = False`); Trimmen erfolgt nachträglich. | `FUNKTIONALE_ANFORDERUNGEN.md`, `dl_cb.py` |
| FA-DL-15 | Aufnahme | Dialog „Aufnahme behalten?“ (Speichern/Löschen) | Beim Schließen einer Karte mit Aufnahme verbindliche Abfrage mit Buttons „Speichern“ und „Löschen“; Löschen entfernt Datei und alle `.part*`. | Nutzerinteraktion im Dialog | Bei „Speichern“: Datei bleibt; bei „Löschen“: physikalische Löschung von Datenträger | Wenn Datei noch von ffmpeg gelockt ist: Retry-Schleife bis 1.5s via `_unlink_path_with_retries`. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_recording_mixin.py` |
| FA-DL-16 | UI | Sammel-Dialog „Aktive Downloads & Aufnahmen“ | Beim Beenden des Hauptfensters mit laufenden Aufnahmen: Dialog mit „Alle behalten“, „Alle löschen“, „Einzeln entscheiden“, „Abbrechen“. | Klick auf Schließen-X bei aktiven Aufnahmen | Batch-Entscheidung für alle aktiven Aufnahmen | Non-blocking Event-Handler; „Abbrechen“ setzt `_shutdown_started = False` zurück. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_dialogs_mixin.py` |
| FA-DL-17 | Aufnahme | Auto-Aufnahme nur für Live-Streams | Nur Live-Streamquellen werden automatisch aufgenommen; lokale Dateien (`file:///`) und direkte Mediendateien (`.mp4`) werden ignoriert. | URL der neuen Quelle | Boolescher Wert (`True` = Aufnahme gestartet) | Direkte Medien werden ohne Aufnahmestart abgespielt. | `FUNKTIONALE_ANFORDERUNGEN.md`, `download_strategy.py` |
| FA-DL-18 | Download | Downloadpanel Metriken & Aggregation | Dateigröße und Bandbreite aggregieren alle vorhandenen `.part*`-Segmente ein; gleitendes Mittel glättet Übertragungsrate. | Dateisystem-Stats der Output- und Part-Dateien | MB-Angaben, MBit/s Ratenanzeige im Panel | Unlesbare oder gelockte Dateien werden tolerant mit 0 Bytes gewertet. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_download_mixin.py` |
| FA-DL-18b | Metadaten | Metadaten-Finalisierung bei Abschluss | Bei Aufnahmeende werden exakte physikalische Dateigröße (`size_bytes`), Spieldauer via `ffprobe` (`duration_seconds`) und `ended_at` ermittelt. | Beendeter Downloadjob, Ausgabedatei | Aktualisierte Attribute in `job` und `completed_downloads` | Fehlt ffprobe oder Spieldauer unlesbar: `duration_seconds = None`, `size_bytes` aus Dateistat. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_download_mixin.py` |
| FA-DL-19 | UI | Panel-Aktionen vs. Dateilöschung | „Beendete leeren“ und „Aus Liste entfernen“ löschen nur die Listeneinträge; nur „Löschen“ im Dialog löscht physisch von Festplatte. | Klick auf Panel-Buttons | Modifizierte `completed_downloads` Liste | Dateisystem bleibt unberührt; Datensicherheit garantiert. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_download_mixin.py` |
| FA-DL-20 | Audio | Bewährte Audiobasis in `dl_cb.py` | Getrennter Download von Video- und Audiospur via yt-dlp, Zusammenführung mit ffmpeg, AAC-Audiocodierung und Loudness-Prüfung. | Stream-URL | Synchroner Videocontainer mit Stereo-AAC-Spur | Bei Audio-Verlust Fallback auf getrennten Stream-Download. | `FUNKTIONALE_ANFORDERUNGEN.md`, `dl_cb.py` |
| FA-DL-21 | Tool | Verlustfreies Video-Trim CLI | CLI `python -m src.runtime.video_trim`: Schneidet tote Freeze-/Silence-Blöcke aus Videodatei (`-c copy`), Schwellen 30s / 120s, `--dry-run`. | Eingabevideo, `download_errors.log` | Getrimmtes Video, Konsolenbericht | Fehlende oder leere Logdatei führt zu sauberer Meldung ohne Absturz. | `FUNKTIONALE_ANFORDERUNGEN.md`, `video_trim.py` |
| FA-DL-22 | Logging | Download-Logs nach EXE-Gate | Kompakte Nutzermeldungen in UI; Diagnosewerte in Support-Log. | Log-Meldungen | UI-Status & `runtime.log` | Zurückgestellt (Nutzerentscheidung); bleibt in aktuellem Zustand. | `FUNKTIONALE_ANFORDERUNGEN.md` |
| FA-DL-23 | Queue | Download-Queue Deaktivierung | Vollständige Stilllegung von Warteschlangen-Drosselungen im Quellcode (`player_download_mixin.py`). | Beliebige Downloadanzahl | Sofortiger paralleler Start | Keine Queue-Staus oder blockierte Jobs mehr. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_download_mixin.py` |
| FA-DL-24 | Qualität | Strikte 2K/1080p Auflösung & Loudnorm | Nur 2560x1440 und 1920x1080 werden geladen (kein sub-1080p Fallback); Loudnorm-Korrektur in `dl_cb.py` bei Messwerten unter -20 LUFS. | Room-URL, ffmpeg Analyse | Video in 1080p/1440p, normalisierter Ton (-16 LUFS) | Wenn weder 1440p noch 1080p verfügbar sind: Abbruch mit *„Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt.“*. | `FUNKTIONALE_ANFORDERUNGEN.md`, `dl_cb.py` |
| FA-DL-25 | UI | Download-Panel Layout | 3 Tabs (Aktiv, Behalten, Gelöscht), blaue Chips für Dateinamen, grüne Statuspillen, Spaltenköpfe in Großbuchstaben. | Download-Zustände | Flet Tab- und DataTable-Elemente | Keine Null-Pointer; saubere Formatierung bei fehlenden Werten. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_download_mixin.py` |
| FA-DL-26 | Muxing | Audio/Video-Synchronität | ffmpeg-Filter beim Muxen: `aresample=async=1:min_hard_comp=0.1`, `-avoid_negative_ts make_zero`, `-c:a aac`. | Video- und Audiostreams | Synchron gemuxte Ausgabedatei | Verhindert A/V-Desynchronisation bei Netzwerk-Jitter und Fragmentverlust. | `FUNKTIONALE_ANFORDERUNGEN.md`, `hls_download.py` |
| FA-DL-27 | Konfiguration | Ausschluss Cookies & SQLite | Keine Cookie-Verwaltung für Login-Seiten (YAGNI); kein SQLite (Single State Store Konvention `settings.py`). | – | – | Explizit abgewählt / verworfen. | `FUNKTIONALE_ANFORDERUNGEN.md` |
| FA-DL-28 | Speicher | Speicherwarnung unter 5 GB | Prüfung des freien Speicherplatzes (`LOW_DISK_SPACE_THRESHOLD_BYTES = 5 GB`); warnt im Status, startet Aufnahme dennoch; kein stilles Löschen bei Crash. | Freier Festplattenspeicher | Deutsche Statuswarnung ("Achtung: Wenig Speicherplatz...") | Aufnahme läuft trotz Warnung an; Datei wird bei App-Ende oder Crash stets behalten. | `FUNKTIONALE_ANFORDERUNGEN.md`, `player_recording_mixin.py` |

---

### Bereich E: Querschnitt, Qualität & Non-blocking (FA-QS-01 bis FA-QS-12)

| # | Category | Feature | Description | Inputs | Outputs | Error Behavior | Discovered Via |
|---|----------|---------|-------------|--------|---------|----------------|----------------|
| FA-QS-01 | Lokalisierung | Deutsche Benutzeroberfläche | Sämtliche sichtbaren Benutzeroberflächen-Texte (Labels, Menüs, Dialoge, Buttons, Tooltips, Statuszeilen) sind auf Deutsch. | Systemereignisse, UI-Strings | Deutsche UI-Texte | Englische Meldungen aus Dritttools werden übersetzt oder abgefangen. | `FUNKTIONALE_ANFORDERUNGEN.md`, `src/ui/`, `src/player/` |
| FA-QS-02 | Architektur | Single Source of Truth für Einstellungen | `src/runtime/settings.py` ist die einzige Persistenzstelle (`data/.app_settings.json`). Alle Schlüssel in `DEFAULT_APP_SETTINGS` und `normalize_app_settings()`. | JSON-Einstellungen | Normalisiertes Einstellungs-Dict | Unbekannte oder fehlerhafte Werte werden auf Standardwerte normalisiert. | `FUNKTIONALE_ANFORDERUNGEN.md`, `settings.py` |
| FA-QS-03 | Pfade | Portable Pfadauflösung | Alle Pfade laufen über `app_path()` / `resource_path()`; funktioniert transparent aus dem Quellverzeichnis und aus `dist/PlayerGrid.exe`. | Relative Pfadfragmente | Absolute `Path`-Objekte | Fängt abweichende Arbeitsverzeichnisse und PyInstaller `_MEIPASS` sicher ab. | `FUNKTIONALE_ANFORDERUNGEN.md`, `core.py` |
| FA-QS-04 | Prozesse | Standardisierte Kindprozess-Befehle | Kindprozesse werden portabel über `build_main_entry_command()` gestartet (Python-Interpreter vs. EXE-Subkommandos). | Subprozess-Argumente | Vollständiges Befehls-Array (`list[str]`) | Verhindert Aufrufe des Windows Store Python-Alias. | `FUNKTIONALE_ANFORDERUNGEN.md`, `core.py` |
| FA-QS-05 | Threading | Strikt non-blocking UI-Eventhandler | Flet-UI-Eventhandler dürfen den Hauptthread niemals blockieren (kein ungeschütztes `.wait()`, `time.sleep()`, kein synchroner Subprozess). | UI-Events (Klicks, Tasten) | Asynchrone / thread-basierte Abarbeitung | AST-Audit (`test_nonblocking_ui_handlers.py`) verifiziert Konformität statisch und zur Laufzeit. | `FUNKTIONALE_ANFORDERUNGEN.md`, `test_nonblocking_ui_handlers.py` |
| FA-QS-06 | Packaging | Vollständige Werkzeugbündelung | PyInstaller-Spec (`PlayerGrid.spec`) bündelt `ffmpeg`, `yt-dlp`, statische Web-Assets und Laufzeitbibliotheken (`flask`, `curl_cffi`, `pystray`, etc.). | Quellbaum, Build-Skript | Standalone Single-Folder / Portable Windows EXE | Geprüft durch `test_bundled_tools.py` und `--run-dist2-selftest`. | `FUNKTIONALE_ANFORDERUNGEN.md`, `PlayerGrid.spec` |
| FA-QS-07 | Runtime | Flet 0.85/0.86 API-Kompatibilität | Strikt kompatibel mit Flet Version 0.85.3 (geprüft gegen 52 `ft.*` Steuerelemente via `check_flet_api.py`). | Flet Control Aufrufe | Fehlerfreies Rendering ohne Deprecation-Warnungen | Inkompatible APIs werden durch `check_flet_api.py` vorab erkannt. | `FUNKTIONALE_ANFORDERUNGEN.md`, `check_flet_api.py` |
| FA-QS-08 | Verifikation | Manuelle Abnahmegrenzen | Ton, flüssige Videowiedergabe und echte Prozesse sind headless nicht beweisbar; Dokumentation des Ablaufs in `MANUAL_TEST_CHECKLIST_20260819.md`. | Reale Windows-Maschine | Manuelle QA-Checkliste | Ein grüner Testlauf ersetzt nicht die manuelle Gegenprobe im Fenster. | `FUNKTIONALE_ANFORDERUNGEN.md`, `UMSETZUNGSPLAN.md` |
| FA-QS-09 | Release | Release-Validierung DIST2 / DIST2B | Clean-Windows Validierung kommt **immer zuletzt** nach allen Feature-Lanes auf einem isolierten Windows-System ohne Dev-Tools. | Gebaute EXE, Test-Stream | Bestätigter Selftest-Report | Scheitert, wenn externe Bibliotheken oder Pfadabhängigkeiten fehlen. | `FUNKTIONALE_ANFORDERUNGEN.md`, `UMSETZUNGSPLAN.md` |
| FA-QS-10 | Architektur | Feste Produktentscheidungen | Player bleibt in Flet; Roomcards als separate Web-UI; Vorschau bildbasiert (MJPEG/JPEG); Flet-Dialog bleibt Fallback; DVR bleibt Reserve. | Architekturentscheidungen | Stabile Architekturrichtlinien | Verhindert unkoordinierte Redesigns oder Framework-Wechsel. | `FUNKTIONALE_ANFORDERUNGEN.md` |
| FA-QS-11 | Qualität | Hohe Testqualität & Red-before-Green | Jeder Bugfix benötigt reproduzierenden Red-Test vor dem Fix. Assertions prüfen konkrete Sollwerte; Tautologien sind verboten. | Testfälle, Bugreports | Zuverlässige automatisierte Regressionstests | Verhindert falsch-positive Tests wie `assert x or not x`. | `FUNKTIONALE_ANFORDERUNGEN.md`, `UMSETZUNGSPLAN.md` |
| FA-QS-12 | Regression | 100% Pass der Headless-Suite | Pytest, Flet-API Check, PlayerGrid-Verifier und Playwright Web-UI müssen vor Releases ausnahmslos zu 100% grün durchlaufen. | Headless Check Suite | `ALL HEADLESS CHECKS PASS` Status | Jeder einzelne Fehlschlag blockiert den Release. | `FUNKTIONALE_ANFORDERUNGEN.md`, `run_headless_checks.ps1` |

---

## Edge Cases

| # | Feature | Input / Bedingung | Beobachtetes & Spezifiziertes Verhalten |
|---|---------|-------------------|-----------------------------------------|
| EC-01 | Atomares Schreiben von Einstellungen | Gleichzeitiger Absturz oder Lesezugriff während des Schreibens von `.app_settings.json` oder `.download_history.json`. | Datei wird zuerst als `.json.tmp` geschrieben und anschließend mittels `Path.replace()` bzw. `os.replace()` atomar auf den Zielpfad verschoben. Keine unvollständigen JSON-Dateien möglich. |
| EC-02 | Physikalische Dateilöschung mit Windows-Sperren | Klick auf „Löschen“ im Dialog („Aufnahme behalten?“), während `ffmpeg` die `.mkv`-Datei oder `.part*`-Segmente noch kurzzeitig gelockt hält. | `_unlink_path_with_retries(path, timeout_seconds=1.5)` versucht das Löschen bis zu 1,5 Sekunden lang im 100-ms-Takt. Erst bei anhaltender Sperre wird eine saubere `RuntimeError`-Meldung geworfen. |
| EC-03 | Doppelte Recorder für denselben Raum | Starten von Raum X über die Web-UI, während Raum X bereits als Auto-Aufnahme oder manueller Download läuft (unter abweichender URL-Form, z.B. HLS vs. Room-URL). | `_find_active_download()` berechnet über `room_keys.py` den kanonischen Raumnamen und gleicht ihn gegen aktive Downloads ab. Der Start wird blockiert und der Nutzer per Dialog gewarnt. |
| EC-04 | Sammel-Dialog Schließen bei aktiven Aufnahmen | Nutzer klickt auf Fenster-Schließen (X), während mehrere Streams aufgenommen werden. | `_prompt_close_with_active_recordings()` öffnet einen nicht-blockierenden Flet-Dialog mit 4 Optionen: „Alle behalten“, „Alle löschen“, „Einzeln entscheiden“, „Abbrechen“. Bereits zuvor per Kartenmenü bestätigte Aufnahmen (`auto_keep_confirmed`) werden still behalten und erfordern keine Rückfrage. |
| EC-05 | Niedriger Festplattenspeicher (< 5 GB) | Freier Speicherplatz im Downloadverzeichnis liegt unter 5.368.709.120 Bytes (`LOW_DISK_SPACE_THRESHOLD_BYTES`). | `_warn_if_low_disk_space()` setzt eine Warnmeldung in die Statuszeile ("Achtung: Wenig Speicherplatz..."), die Aufnahme startet jedoch trotzdem. Bei App-Crash wird die Datei niemals stillschweigend gelöscht. |
| EC-06 | Sub-1080p Auflösung | Streamer sendet nur in 720p, 480p oder 360p. | `dl_cb.py` und `room_playback.py` prüfen strikt auf 2560x1440 und 1920x1080. Fallback auf geringere Auflösungen wird verweigert; es erscheint die deutsche Fehlermeldung: *„Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt.“*. |
| EC-07 | Vorzeitiger App-Absturz während Aufnahme | Prozessabsturz des Players ohne Nutzerinteraktion im Keep/Delete-Dialog. | Die Ausgabedatei verbleibt auf der Festplatte (wird niemals gelöscht). Beim nächsten Start liest `_restore_completed_downloads()` den Stand ein. |
| EC-08 | Transiente Netzwerkfehler beim Streamstart | HTTP 429, 503 oder Verbindungs-Timeout bei yt-dlp Metadatenabfrage. | `dl_cb.py` führt bis zu 3 Retries mit exponentiellem Backoff (2.0s, 4.0s) durch, bevor die Auflösungsstufe als fehlgeschlagen markiert wird. |
| EC-09 | 4K-Stream-Aufnahme (>= 2160p) | Aufnahme wird beendet und Datei ist größer als 5 MB mit Auflösung >= 2160p. | `_trigger_4k_downscale_if_needed()` startet einen asynchronen Hintergrundthread, der via NVENC (oder CPU libx264) verlustfrei nach 2K (1440p) transkodiert. |
| EC-10 | Soft-Close mit Hintergrundbereinigung | Schließen des Fensters nach getroffener Entscheidung. | `_finish_closing_window()` setzt sofort `window.visible = False` (sofortige visuelle Rückmeldung für den Nutzer) und stoppt Subprozessbäume non-blocking via `asyncio.to_thread()`. |
| EC-11 | **Gefundene Diskrepanz:** Spieldauer in History | Aufnahme wird beendet, `duration_seconds` via `ffprobe` ermittelt und in `completed_downloads` abgelegt. | `player_settings_mixin.py::_serialize_completed_downloads()` speichert `duration_seconds`. Aber in `src/runtime/settings.py::_normalize_completed_download_entry()` fehlt der Schlüssel `duration_seconds` im Rückgabe-Dict! Beim Speichern in `.download_history.json` wird die Spieldauer daher verworfen. |

---

## 2. Detaillierte Settings-Integritätsprüfung

### Vorgabe (FA-QS-02 & Regel 5)
`src/runtime/settings.py` ist der einzige State-Store für persistente Einstellungen (`.app_settings.json`). Jeder neue Schlüssel MUSS sowohl in `DEFAULT_APP_SETTINGS` als auch in `normalize_app_settings()` registriert sein.

### Status der Einstellungs-Schlüssel
Folgende 25 Schlüssel sind aktuell in `DEFAULT_APP_SETTINGS` und `normalize_app_settings()` synchronisiert:

1. `window_width` (int, min 640, max 7680)
2. `window_height` (int, min 640, max 7680)
3. `cols` (int, min 1, max 8)
4. `download_tab` (str, {"active", "kept", "deleted"})
5. `download_panel_collapsed` (bool)
6. `live_stream_mode` (str, immer "direct")
7. `download_dir` (str / Path, normalisiert mit Fallback)
8. `roomcard_refresh_interval_seconds` (int, {0, 5, 10, 15, 30, 60, 120})
9. `roomcard_fetch_limit` (int, {30, 60, 90, 180, 360})
10. `roomcard_favorites` (list[str], kleingeschriebene Raumnamen)
11. `download_prompt_on_complete` (bool)
12. `last_session_sources` (list[str])
13. `master_volume` (float, 0.0 – 100.0)
14. `default_player_volume` (float, 0.0 – 100.0)
15. `default_player_muted` (bool)
16. `roomcard_web_keywords` (str)
17. `roomcard_web_tags` (list[str])
18. `roomcard_web_tag_mode` (str, {"any", "all"})
19. `roomcard_window_width` (int, min 800, max 7680)
20. `roomcard_window_height` (int, min 600, max 4320)
21. `roomcard_preview_fps` (float, 1.0 – 30.0)
22. `silence_detection_enabled` (bool, default False)
23. `silence_abort_threshold_seconds` (int, default 120)
24. `freeze_detection_enabled` (bool, default False)
25. `freeze_abort_threshold_seconds` (int, default 120)
26. `loudness_measurement_enabled` (bool, default True)
27. `loudness_threshold_db` (float, default -20.0 dB)
28. `loudness_target_db` (float, default -16.0 LUFS)
29. `ui_scale` (float, 1.0 – 2.0)
30. `min_stream_height` (int, default 1080)

**Ergebnis:** Alle Schlüssel aus `DEFAULT_APP_SETTINGS` werden durch `normalize_app_settings()` validiert und typ-konvertiert.

---

## 3. AST Non-blocking UI Prüfung (FA-QS-05)

### Regel & Mechanismus
Gemäß FA-QS-05 dürfen Flet-UI-Eventhandler den Flet-Hauptthread niemals blockieren.
Die statische und dynamische Prüfung wird durch `tests/ui/test_nonblocking_ui_handlers.py` sichergestellt:
1. **Statische AST-Analyse**: Untersucht alle Funktionen und Event-Handler (`_on_*`, `on_*`, `choose`, Handler mit `click` / `change`) in `src/ui/`.
2. **Blocker-Detektion**:
   - `.wait()` Aufrufe (z. B. `threading.Event.wait()`)
   - `time.sleep()`
   - synchrone `subprocess.run()`, `check_call()`, `check_output()`
3. **Erlaubte Ausnahme**: Kontrollierter Thread-Check (`if threading.current_thread() is not threading.main_thread(): answered.wait(...)`), wenn eine Methode aus einem Hintergrundthread aufgerufen wird.
4. **Testergebnis**:
   - `tests/ui/test_nonblocking_ui_handlers.py`: **3 passed in 0.47s**.
   - `_confirm_duplicate` und `_prompt_close_with_active_recordings` blockieren den Flet-Hauptthread nachweislich unter 0.1 Sekunden.

---

## 4. Diskrepanzen & Lücken (Gaps) im Ist-Code

Bei der genauen Gegenüberstellung der Anforderungen mit dem Code in `src/` wurde folgende konkrete Diskrepanz identifiziert:

### Befund GAP-DL-01: Fehlende Persistenz von `duration_seconds` in `settings.py`
- **Soll-Vorgabe (FA-DL-18b):**
  *„Die exakte physikalische Dateigröße (size_bytes), die tatsächliche Video-Spieldauer (duration_seconds/length) sowie der End-Zeitstempel (ended_at) werden verbindlich in den completed_downloads und in der Historiendatei aktualisiert und gerendert.“*
- **Ist-Zustand im Code:**
  1. In `src/player/player_download_mixin.py:1035` wird `duration_seconds` via `ffprobe` (`probe_duration()`) korrekt im `job`-Objekt gesetzt.
  2. In `src/player/player_settings_mixin.py:118` serialisiert `_serialize_completed_downloads()` das Feld `"duration_seconds": job.get("duration_seconds")`.
  3. In `src/player/player_settings_mixin.py:162, 175` versucht `_restore_completed_downloads()` das Feld `"duration_seconds"` aus dem History-Eintrag wiederherzustellen.
  4. **ABER:** In `src/runtime/settings.py:880-925` filtert die Normalisierungsfunktion `_normalize_completed_download_entry()` das übergebene Dict. Die Rückgabe enthält:
     ```python
     return {
         "id": identifier,
         "room": room,
         "room_name": room_name,
         "source_type": source_type or "-",
         "state": state,
         "returncode": returncode,
         "kept": bool(value.get("kept", True)),
         "size_bytes": size_bytes,
         "speed_bytes_per_sec": 0.0,
         "output_file": output_file,
         "started_at": started_at,
         "ended_at": ended_at,
     }
     ```
     Hier fehlen `"duration_seconds"` und `"log_file"`.
  5. **Folge:** Sobald `save_completed_download_history()` aufgerufen wird, wird `duration_seconds` aus jedem Eintrag entfernt. Nach einem Neustart der Anwendung steht `duration_seconds` in der Download-Tabelle auf `None`.
- **Empfohlene Behebung:**
  In `src/runtime/settings.py::_normalize_completed_download_entry()` die Felder `duration_seconds` (als optionaler `float`) und `log_file` (als normalisierter Pfad) in das Rückgabe-Dictionary aufnehmen.

---

## 5. Empfehlungen für Meilensteine und Schnittstellen-Verträge

1. **Meilenstein-Grenzen:**
   - **M1 (Download & Aufnahme - Bereich B):** Behebung von `GAP-DL-01` (`duration_seconds` in `_normalize_completed_download_entry`), Absicherung der Duplikatschutz- und Löschlogik im Verifier.
   - **M2 (Querschnitt & Non-blocking - Bereich E):** Beibehaltung der 100% grünen Testbasis (Pytest 18/18, Verifier 255/255, Flet API 52/52, Playwright 13/13).
   - **M3 (Clean-Windows Release DIST2 / DIST2B):** Reiner Validierungs-Meilenstein, der strikt als letzter Schritt nach Abschluss aller Feature-Lanes ausgeführt wird.
2. **Schnittstellen-Verträge:**
   - **Download Job Record:**
     `{"id": int, "room": str, "room_name": str, "source_type": str, "state": str, "returncode": int, "kept": bool, "size_bytes": int, "duration_seconds": float | None, "output_file": Path | str | None, "log_file": Path | str | None, "started_at": str, "ended_at": str}`
   - **Keep/Delete Action Protocol:**
     Dialoge dürfen ausschließlich „Speichern“ und „Löschen“ anbieten. „Löschen“ muss ausnahmslos alle Segmente (`.mkv`, `.part*`, `.ytdl`) von der Festplatte entfernen.
