# Survey Report: Bereich C (Roomcards Web-UI FA-RC-01 bis FA-RC-30) & Test Baseline

**Agent**: Survey Explorer 3  
**Working Directory**: `E:\Projekte\PlayerGrid\.agents\teamwork\explorer_survey_3`  
**Datum / Zeit**: 2026-10-08T21:05:00Z  
**Referenzen**: `ORIGINAL_REQUEST.md`, `docs/active/FUNKTIONALE_ANFORDERUNGEN.md`, `docs/active/UMSETZUNGSPLAN.md`

---

## 1. Executive Summary

- **Bereich C Status**: Alle 30 funktionalen Anforderungen (**FA-RC-01 bis FA-RC-30**) sind im aktiven Codebase unter `src/roomcards/` und `src/player/` vollständig implementiert und durch automatisierte Tests abgedeckt.
- **Test Baseline Status**: **100% PASS** über alle 4 Verifikationssuiten hinweg:
  1. `pytest tests/`: **183 passed** (0 failed, 71.04 s)
  2. `tests/verify_player_grid.py`: **ALL PASS** (255 Verifier-Checks)
  3. `tests/check_flet_api.py`: **ALL PASS** (52 ft.*-Namen verifiziert für Flet 0.85.3)
  4. `tests/verify_web_ui.py`: **ALL PASS** (13 Playwright E2E-Browser-Szenarien)
- **Pfad-Klärung**: Die Anforderungsübersicht referenziert teilweise `src/web/`. Der aktive Produktivcode liegt architektonisch konsolidiert unter `src/roomcards/web/` (`index.html`, `static/app.js`, `static/style.css`) sowie `src/roomcards/` (`web_api.py`, `web_server.py`, `web_launcher.py`, `roomlist_client.py`, `preview_stream.py`).

---

## 2. Test Baseline Execution Results

Alle 4 geforderten Test-Suiten wurden mit dem Projekt-Interpreter `.\.venv\Scripts\python.exe` auf Windows ausgeführt.

| Test-Suite | Befehl | Ausführungszeit | Ergebnis | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Pytest Full Suite** | `.\.venv\Scripts\python.exe -m pytest tests\` | 71.04 s | 183 passed, 0 failed | **PASS (100%)** |
| **PlayerGrid Verifier** | `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py` | 1.31 s | 255/255 Checks bestanden | **PASS (100%)** |
| **Flet API Kompatibilität** | `.\.venv\Scripts\python.exe .\tests\check_flet_api.py` | 0.82 s | 52/52 API-Namen valide (Flet 0.85.3) | **PASS (100%)** |
| **Playwright Web-UI E2E** | `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py` | 27.2 s | 13/13 Szenarien bestanden | **PASS (100%)** |

### Exakte Details der Playwright Web-UI Suite (`tests/verify_web_ui.py`)
- `[PASS] web-ui: Seite laedt ohne Konsolen-/Page-Errors, Karten rendern`
- `[PASS] web-ui: Thumbnail nutzt room['img'], faellt nicht auf placeholder.svg zurueck`
- `[PASS] web-ui: aktiver Player-Room wird auf der passenden Karte sichtbar markiert`
- `[PASS] web-ui: Tab-Wechsel zu 0 Treffern zeigt echten Leerzustand statt alter Karten`
- `[PASS] web-ui: alle Zusatz-Tabs reagieren trotz langsamer API ohne neuen Abruf`
- `[PASS] web-ui: Favoritenbutton persistiert sichtbar und filtert Favoriten-Tab`
- `[PASS] web-ui: Ähnliche-Rooms zeigt nach Klick nur reale verwandte Karten`
- `[PASS] web-ui: Tag-Chip filtert Karten im Browser tatsaechlich (nicht nur auf Python-Ebene)`
- `[PASS] web-ui: Play-Button blockiert einen bereits laufenden Room (Overlay, kein Callback)`
- `[PASS] web-ui: genau ein Play-Button pro Karte, kein separater Download-Button`
- `[PASS] web-ui: Downloadverzeichnis-Leiste bleibt aus dem DOM entfernt`
- `[PASS] web-ui: Preview laedt erst bei Hover, nicht beim Seitenaufbau`
- `[PASS] web-ui: jeder sichtbare interaktive Control hat Request-, Callback- oder DOM-Wirkung`
- `[RESULT] ALL PASS`

### Exakte Details der Roomcards Pytest-Suite (`tests/roomcards/`)
Insgesamt 47 spezifische Unittests in `tests/roomcards/`:
- `test_active_players_event_sync.py`: 9 Tests (PID-Validierung, kaputtes JSON, None-Payloads, atomare Sync)
- `test_rcw3_handoff.py`: 1 Test (Handoff-Payload & Callback-Emittierung)
- `test_rcw3_preview.py`: 7 Tests (Guard gegen Doppel-Streamer, Streamer-Ersetzung, JpegStreamer Callback)
- `test_rcw4_web_api_preview.py`: 11 Tests (Endpoints, 404, Slow-Stream Negative Probe, Guard, fMP4-Endpoint, Inbox-Fallback)
- `test_roomlist_contract.py`: 3 Tests (API Contract Fields, Payload-Rejection, clean_tag HTML/URL Extraction)
- `test_web_api.py`: 12 Tests (SSRF/Loopback Rejection, Whitelist, Tab-Cache-Wiederverwendung, PID-Prüfung, Window-Size 400 Validation, Download-Dir Obfuscation)
- `test_web_api_e2e.py`: 3 Tests (Pagination Limit 90, Tag-Filter, Inbox Post)
- `test_web_subprocess.py`: 1 Test (Subprozess-Start & Asset Delivery)

---

## 3. Vollständiges Feature-Inventar: Bereich C (FA-RC-01 bis FA-RC-30)

| ID | Anforderung | Soll-Verhalten & Randbedingungen | Implementierungsort | Verifikationsmethode | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **FA-RC-01** | Web-UI ist Standard | Web-UI öffnet standardmäßig über Menü „Roomcards“ und CLI `--open-roomcards`. Flet-Dialog bleibt nur als Code-Fallback. | `src/player/__main__.py:140`<br>`src/ui/player_render_mixin.py:1543-1595`<br>`src/roomcards/web_server.py:161` | `verify_web_ui.py`<br>`verify_player_grid.py` | 🟢 Erfüllt |
| **FA-RC-02** | Einbindung eingebettet & standalone | Eingebettet: direkte Callbacks `on_open_room`/`on_download_room`. Standalone: atomare JSON-Inbox `data/.roomcards_inbox.json` mit Poll-Cycle. | `src/roomcards/web_api.py:48-56, 214-233`<br>`src/player/player_download_mixin.py:100-140`<br>`src/roomcards/web_launcher.py:43` | `tests/roomcards/test_rcw3_handoff.py`<br>`tests/roomcards/test_rcw4_web_api_preview.py` | 🟢 Erfüllt |
| **FA-RC-03** | Einstellungen nur über `settings.py` | Keine Nutzung von `localStorage` oder separaten Konfigurationsdateien. Zentrale Persistenz in `.app_settings.json`. | `src/roomcards/web_api.py:514-546`<br>`src/roomcards/web/static/app.js:211-250`<br>`src/runtime/settings.py` | `tests/roomcards/test_web_api.py` | 🟢 Erfüllt |
| **FA-RC-04** | Vier Haupt-Tabs | 4 Tabs: „Alle“, „Derzeit abgespielt“ (Aktivität), „Favoriten live“, „Favoriten offline“. | `src/roomcards/web/index.html:74-79`<br>`src/roomcards/web_api.py:34, 341-361`<br>`src/roomcards/web/static/app.js:835-845` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-05** | Favoritenverwaltung | Umschalten (★/☆) aktualisiert sofort ohne Full-Reload, speichert in Settings. Offline-Lookup via Keyword-Suche falls nicht im Basis-Feed. | `src/roomcards/web_api.py:277-301, 442-468`<br>`src/roomcards/web/static/app.js:319-345` | `tests/roomcards/test_web_api.py`<br>`verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-06** | Feed-Overrides | Respektiert `room_url`, `playback_source` und `download_source` aus dem Feed bei Übergabe an den Player. | `src/roomcards/web_api.py:491-495`<br>`src/roomcards/web/static/app.js:741-750, 783-795` | `tests/runtime/test_browser.py`<br>`verify_player_grid.py` | 🟢 Erfüllt |
| **FA-RC-07** | Auto-Refresh & Direktfilter | Automatischer Refresh (konfigurierbar 0, 5, 10, 15, 30, 60, 120s). Filteränderungen (Chips/Suche) greifen sofort. | `src/roomcards/web/index.html:24-35`<br>`src/roomcards/web/static/app.js:815-833` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-08** | 30 Tag-Chips | 30 vordefinierte Tag-Chips (`ROOMCARD_TAG_OPTIONS`) als Pillen (aktiv blau); Auswahl spiegelt sich in API-Parametern. | `src/roomcards/roomcards_state.py:10-50`<br>`src/roomcards/web_api.py:369`<br>`src/roomcards/web/static/app.js:147-188` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-09** | Extra-Tags Parsing & Deduplikation | Freitext-Tags kommagetrennt, Normalisierung, Deduplikation und Bereinigung von Präfixen/URLs. | `src/roomcards/web/static/app.js:46-87`<br>`src/roomcards/roomlist_client.py:298-313` | `tests/roomcards/test_roomlist_contract.py` | 🟢 Erfüllt |
| **FA-RC-10** | Filtermodus AND / OR | AND (`all`) = Schnittmenge, OR (`any`) = Vereinigung. Mathematisch $AND \le OR$. | `src/roomcards/roomlist_client.py:325-341`<br>`src/roomcards/web/index.html:16-22`<br>`src/roomcards/web/static/app.js:353` | `tests/roomcards/test_web_api_e2e.py`<br>`verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-11** | Mehrere Tags nacheinander | Schutz gegen Race Conditions: Ältere asynchrone Antworten überschreiben neuere Filterselektionen nicht. | `src/roomcards/web/static/app.js:170-179, 825-833` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-12** | Getrennte Suche & Tags | Stichwortsuche durchsucht Beschreibung und Benutzername; Tag-Suche wird getrennt über Hashtags gefiltert. | `src/roomcards/roomlist_client.py:388-389`<br>`src/roomcards/web/index.html:53-69`<br>`src/roomcards/web_api.py:377-400` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-13** | Ähnliche Rooms | Berechnet Ähnlichkeits-Score basierend auf Tags, Subjects, Show-Status und Land. Button „← Zurück zur Übersicht“. | `src/roomcards/web/static/app.js:435-507`<br>`src/roomcards/web/index.html:82` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-14** | Download-Verzeichnis ausgeblendet | Download-Ordner bewusst nicht in Web-UI wählbar (Entscheidung RB 07.09.). API-Endpoint `/api/download-dir` liefert max. 2 Segmente (Obfuskation). | `src/roomcards/web/static/app.js:251-260`<br>`src/roomcards/web_api.py:548-590` | `tests/roomcards/test_web_api.py`<br>`verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-15** | Room-Link öffnen mit Rückmeldung | Klick auf Play/Open gibt sofortige visuelle Statusrückmeldung („Live-Start für ... eingeleitet“). | `src/roomcards/web/static/app.js:739-775` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-16** | MJPEG Hover-Preview & Guard | Stream startet nur bei Hover (400ms Debounce). `PreviewStreamerGuard` stellt sicher: max. 1 Streamer backendweit. | `src/roomcards/web_api.py:79-153, 629-712`<br>`src/roomcards/web/static/app.js:588-607, 692-709` | `tests/roomcards/test_rcw3_preview.py`<br>`tests/roomcards/test_rcw4_web_api_preview.py` | 🟢 Erfüllt |
| **FA-RC-17** | Reservierung beim Start | Handoff reserviert Room für 30s (`_reserve_open_room`). Bei Fehler sofortige Freigabe (`_release_open_room`). | `src/roomcards/web_api.py:58-75, 483-511` | `tests/roomcards/test_web_api.py` | 🟢 Erfüllt |
| **FA-RC-18** | Fenstergröße & Debounce (P5) | Fenstergröße wird debounced (300ms) gespeichert. Werte unter 800×600 werden client- und serverseitig mit HTTP 400 blockiert. | `src/roomcards/web/static/app.js:281-305`<br>`src/roomcards/web_api.py:772-815` | `tests/roomcards/test_web_api.py`<br>`verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-19** | Fehler vs. Leertreffer | Bei Fehlern: „letzter Stand wird angezeigt“. Bei 0 echten Filtertreffern: klarer Leerzustand gerendert. | `src/roomcards/web/static/app.js:377-393, 402-410` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-20** | Deutsche Fehlermeldungen | Alle Fehlertexte in `web_api.py` in deutscher Sprache formuliert. | `src/roomcards/web_api.py:200, 455, 477, 582, 638, 793, 812` | `tests/roomcards/test_web_api.py` | 🟢 Erfüllt |
| **FA-RC-21** | HTML-Bereinigung Subjects (P6) | Rohe HTML-Tags (`<a href=...`) in `subject` und `topic` serverseitig via `strip_html()` bereinigt. | `src/roomcards/roomlist_client.py:317-323, 430-433` | `tests/roomcards/test_rcw4_web_api_preview.py`<br>`verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-22** | API-Limits | Max. 90 Rooms je Request. Höchstens ein Hashtag an Upstream übergeben; Rest clientseitig gefiltert. | `src/roomcards/roomlist_client.py:20-40`<br>`src/roomcards/README.md:50-56` | `tests/roomcards/test_roomlist_contract.py` | 🟢 Erfüllt |
| **FA-RC-23** | Privates Browserfenster | Standardmäßiges Öffnen im privaten Fenster (Brave, Edge, Chrome, Firefox) via `private=True`. | `src/runtime/browser.py:10-50`<br>`src/roomcards/web_server.py:167`<br>`src/ui/player_render_mixin.py:1593` | `tests/runtime/test_browser.py` | 🟢 Erfüllt |
| **FA-RC-24** | Subprozess-Terminierung | Roomcards-Serverprozess endet mit App; `_terminate_process_tree` (`taskkill /T /F`) gibt Port zuverlässig frei. | `src/roomcards/web_launcher.py:15-41, 151-152` | `tests/roomcards/test_web_subprocess.py`<br>`tests/runtime/test_terminate_process_tree.py` | 🟢 Erfüllt |
| **FA-RC-25** | Ereignisbasierte Aktiv-Sync | Schreiben in `data/.active_players.json` nur bei Start/Ende der Karte mit `app_pid`. API prüft `psutil.pid_exists(app_pid)`. Heartbeat-Loop stillgelegt. | `src/player/player_sources_mixin.py:517-526, 658, 694`<br>`src/runtime/settings.py:360-432`<br>`src/roomcards/web_api.py:316-338` | `tests/roomcards/test_active_players_event_sync.py`<br>`verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-26** | Tab „Derzeit abgespielt“ & Duplikat-Schutz | Ignoriert gesetzte Filter/Tags; zeigt alle aktiven Räume. Klick auf laufenden Raum blendet „Läuft bereits“ ein. | `src/roomcards/web_api.py:391-400, 484-490`<br>`src/roomcards/web/static/app.js:357-360, 724-737` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-27** | HTML-Bereinigung Tags/Subjects | Vollständige Bereinigung von URL-Fragmenten und Tags via `clean_tag()` und `strip_html()`. | `src/roomcards/roomlist_client.py:298-323, 428-433`<br>`src/roomcards/web/static/app.js:46-72` | `tests/roomcards/test_roomlist_contract.py`<br>`verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-28** | Hover-Vorschau für alle Karten | Funktioniert für alle Karten (nicht nur Favoriten). Mouseenter debounced, Mouseleave räumt Stream auf. Server läuft mit `threaded=True`. | `src/roomcards/web/static/app.js:588-607, 692-709`<br>`src/roomcards/web_server.py:90-101, 147-154` | `tests/roomcards/test_rcw3_preview.py`<br>`verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-29** | Lokaler Tab-Cache | Tab-Wechsel nutzt gecachte Roomlist des letzten erfolgreichen „Alle“-Abrufs; kein erneuter 20s API-Timeout. | `src/roomcards/web_api.py:410-421`<br>`src/roomcards/web/static/app.js:835-845` | `verify_web_ui.py` | 🟢 Erfüllt |
| **FA-RC-30** | Layout nach Vorlage | Toolbar mit Segmenten, Status rechts, Pill-Chips, 4 große Tabs, Karte mit LIVE-Badge und Zuschauerzahl, fließendes CSS Grid (`minmax(300px, 1fr)`). | `src/roomcards/web/index.html`<br>`src/roomcards/web/static/style.css`<br>`src/roomcards/web/static/app.js:531-712` | `verify_web_ui.py`<br>`verify_player_grid.py` | 🟢 Erfüllt |

---

## 4. Detaillierte Architekturanalyse & Schutzmechanismen

### 4.1. Ereignisbasierte Aktivitäts-Synchronisation (FA-RC-25, Schritt 11)
- **Problem im Altstand**: Vor Schritt 11 lief eine synchrone 1-Sekunden-Pumpschleife (`touch_main_app_heartbeat`) in `player_download_mixin.py` (`_download_refresh_loop`), die permanent I/O-Last auf die Festplatte erzeugte.
- **Ist-Zustand**:
  - `_sync_active_players_file()` in `src/player/player_sources_mixin.py` schreibt nur noch bei diskreten Lebenszyklus-Ereignissen:
    - Karte hinzugefügt (`add_sources` / Slot geladen)
    - Einzelkarte geschlossen (`remove_source` / `_remove_entry_from_layout`)
    - Alle Player gestoppt (`stop_all`)
  - Das Schreiben erfolgt atomar via `write_active_players()` in `src/runtime/settings.py` über eine temporäre Datei (`.tmp.<pid>_<timestamp>`) und `os.replace`.
  - Die Payload enthält:
    ```json
    {
      "app_pid": 12345,
      "timestamp": "2026-10-08T21:00:00Z",
      "active_player_keys": ["streamer1", "streamer2"]
    }
    ```
  - **Crash-Schutz**: Die Web-API (`read_active_players()`) prüft `psutil.pid_exists(int(app_pid))`. Ist der PlayerGrid-Hauptprozess abgestürzt oder hart beendet worden, liefert die API augenblicklich eine leere Liste `[]`.

### 4.2. Preview-Streamer Guard & Ressourcenkontrolle (FA-RC-16, FA-RC-28)
- **Problem im Altstand**: Bei schnellen Mausbewegungen über das Grid wurden dutzende ffmpeg-Prozesse gestartet. Zudem blockierte der Single-Threaded HTTP-Server, sobald eine MJPEG-Verbindung offen gehalten wurde.
- **Ist-Zustand**:
  - `PreviewStreamerGuard` in `src/roomcards/web_api.py` verwendet ein `threading.RLock()`.
  - Sobald ein neuer Preview-Request für einen Raum eingeht, stoppt `guard.can_start()` bzw. `guard.set_active()` sofort jeden zuvor laufenden Streamer und räumt den ffmpeg-Subprozess mit `proc.kill()` auf.
  - Zusätzlich sorgt clientseitig in `app.js` ein Debounce von **400 ms** auf `mouseenter` dafür, dass flüchtige Mausbewegungen gar keinen Request auslösen.
  - Beim Verlassen der Karte (`mouseleave`) wird das HTML-Attribut `src` komplett aus dem DOM entfernt (`removeAttribute('src')`), wodurch der Browser den Socket schließt und das Flask-Backend die Generator-Schleife via `finally: PreviewStreamerGuard.release(streamer)` sauber beendet.
  - Server laufen ausnahmslos mit `threaded=True`.

### 4.3. fMP4 Direct-Copy vs. MJPEG Streaming
- Neben dem Standard-MJPEG-Streamer (`/preview/<room_id>`, 15 FPS) verfügt das Backend über einen performanten fMP4-Streamer (`/preview-video/<room_id>` via `Mp4CopyStreamer`).
- Dieser kopiert Video-Pakete ohne Re-Encoding direkt mit `-c:v copy -movflags frag_keyframe+empty_moov+default_base_moof` und spart dadurch massive CPU-Ressourcen.

### 4.4. SSRF & Loopback-Schutz
- Die Web-API validiert benutzerdefinierte Feed-URLs (`_validate_feed_url`):
  - Protokolle beschränkt auf `http` / `https`.
  - Whitelist für bekannte Domains (`chaturbate.com`).
  - Für andere Hosts wird über `_is_safe_remote_host()` via `socket.getaddrinfo()` geprüft, dass keine Loopback- (`127.0.0.1`), privaten (`10.x`, `192.168.x`) oder Link-Local-IPs angesprochen werden können.

---

## 5. Diskrepanzen & Beobachtungen

1. **Pfad-Konvention**:
   - Die ursprüngliche Aufgabenstellung und manche Altdokumente erwähnen `src/web/`.
   - Der tatsächliche, aktive Code liegt vollständig unter `src/roomcards/web/`. Die Dateien in `src/roomcards/web/` (`index.html`, `static/style.css`, `static/app.js`) sind die einzigen aktiven Web-UI-Assets.
2. **Konsolidierung von Play- und Download-Buttons**:
   - In `app.js` (Zeile 665-675) wurden die separaten Buttons für „Live“ und „Download“ zu einem einzigen „▶ Play“-Button zusammengefasst, da `add_sources()` im Player bei Streams automatisch die Aufnahme startet (`auto_record_source()`).
   - Die API-Route `/api/open-room?action=download` bleibt im Backend vollständig erhalten und funktionsfähig (abgesichert für Standalone-Clients).
3. **Download-Verzeichnis-Auswahl in der Web-UI**:
   - Gemäß der bewussten Architekturentscheidung in FA-RC-14 existiert kein Download-Ordner-Auswahldialog in der Web-UI. Die Route `/api/download-dir` gibt aus Datenschutzgründen lediglich zwei Pfadsegmente zurück (z. B. `data/Downloads`).

---

## 6. Empfehlungen für Milestone-Grenzen & Schnittstellenverträge

1. **Strikte Beibehaltung der Single State Store Architektur**:
   - Neue Einstellungen dürfen niemals über `localStorage` im Browser abgelegt werden. Der Weg muss immer über `DEFAULT_APP_SETTINGS` -> `normalize_app_settings()` in `src/runtime/settings.py` und `/api/settings` laufen.
2. **Ereignisbasierte Synchronisation als Standard**:
   - Die Stilllegung der 1-Sekunden-Heartbeat-Pumpschleife hat sich bewährt. Jegliche neue Synchronisation zwischen Player und externen Tools/Web-UI sollte diesem ereignisbasierten Muster mit `app_pid`-Schutz folgen.
3. **Headless & Regression-Sicherheit**:
   - Bei Änderungen an `src/roomcards/` sollte immer mindestens die Kombination aus `tests/verify_web_ui.py` und `pytest tests/roomcards/` ausgeführt werden.
