# PlayerGrid — Bug- und Verhaltensanalyse (09.10.2026)

Dieses Dokument fasst alle gemeldeten Bugs, Log-Meldungen, Screenshot-Befunde und IDE-Fehler zusammen und dokumentiert deren genaue Ursache im Code sowie die erforderlichen Korrekturen.

---

## Übersicht der analysierten Punkte

| # | Bereich | Gemeldetes Problem | Primäre Ursache | Betroffene Dateien |
| --- | --- | --- | --- | --- |
| **1** | Player State / Slider | Stream pausiert nach 3–4 Sek.; Slider & Fortschrittsbalken bleiben bei 0 | `NameError: name 'is_playing' is not defined` in `_snapshot_single_entry_state` bricht Snapshot-Loop ab; fehlende Grace-Period | `src/player/player_state_mixin.py` |
| **2** | Asyncio Runtime | `Task was destroyed but it is pending!` (`_restore_player_runtime_state`) | Asynchroner Task wird durch UI-/Control-Neurenderings verworfen, während Flet-Bridge noch wartet | `src/player/player_state_mixin.py` |
| **3** | Prozessmanagement | Für jeden Stream laufen 2 Python-Prozesse im Task-Manager | Windows Venv-Shim (`.\.venv\Scripts\python.exe`, ~2 MB) startet die eigentliche Python-Runtime (~41 MB) | *Architektur/OS-Verhalten* |
| **4** | Roomcards API / Web | Tag-Filter mit `OR` liefert nicht Tag 1 + Tag 2 (nur 52 Ergebnisse) | Bei `len(tags) > 1` schickte der Client keine Tags an die API, sondern filterte 360 zufällige Standard-Cams lokal | `src/roomcards/roomlist_client.py` |
| **5** | Roomcards Web UI | Limit `alle` liefert nur 90 Ergebnisse | JavaScript `parseInt("0", 10) \|\| 90` evaluiert wegen Falsy-Wert `0` fälschlicherweise immer zu `90` | `src/roomcards/web/static/app.js` |
| **6** | Audio / Postprocessing | Wird Loudnorm korrekt ermittelt und durchgeführt? | FFmpeg-Pass 1 scannt das 34-Minuten-Audio (`-f null -`) zur I/LRA/TP-Messung, danach erfolgt 2-Pass-Normalisierung | `src/runtime/dl_cb.py` |
| **7** | Stream Reconnect | Reconnect `1/3 in 5s...` bleibt dauerhaft hängen | Sequentielle blockierende Auflösung im Loop ohne Timer-Queue; Status bleibt auf `checking` | `src/player/player_state_mixin.py` |
| **8** | Prozessmanagement | Was machen die vielen FFmpeg-Prozesse? | Aktive Multiplex-Downloader (Video + Audio Chunklist) je Download-Job plus ein Loudness-Analysator | `src/runtime/dl_cb.py` |
| **9** | UI / Render | Roter dünner Balken am Kartenrand füllt sich pro Segment | Modulo-Sägezahn-ProgressBar (`(pos_ms % 10000) / 10000.0`) für Live-Streams aus Commit `062fc0e` | `src/ui/player_render_mixin.py` |
| **10** | IDE / Typisierung | 471 Fehler in offenen `src/`-Dateien (u. a. 163 Fehler in 7 Kernmodulen) | Fehlende `TYPE_CHECKING`-Deklarationen/Stubs für Mixin-übergreifende Attribute in Pyright | `src/roomcards/*`, `src/player/*`, `src/ui/*` |

---

## Detaillierte Befunde & Ursachenanalyse

### 1. Automatisches Pausieren nach 3–4 Sek. & defekter Fortschrittsslider

* **Laufzeit-Fehler:**

  ```text
  Traceback (most recent call last):
    File "src/player/player_state_mixin.py", line 441, in _snapshot_single_entry_state
      is_playing
  NameError: name 'is_playing' is not defined. Did you mean: 'is_playing_res'?
  ```

* **Ablauf:**
  1. In `_download_refresh_loop()` wird im 1-Sekunden-Takt `_snapshot_player_runtime_states()` aufgerufen.
  2. Durch den `NameError` stürzt die Auswertung vor dem Aktualisieren von `player_state["position_ms"]` und `player_state["playing"]` ab.
  3. Nach Ablauf des initialen 2-Sekunden-Puffers (`last_progress_at`) schlägt die Prüfung fehl, der Player wird als pausiert eingestuft und `video.pause()` wird getriggert.
  4. Der Slider im UI rechnet `(pos_ms / dur_ms) * 100`. Da `pos_ms` wegen des Absturzes immer bei 0 verbleibt, springt der Slider im Sekundentakt auf 0 zurück.

### 2. Roomcards: Tag-Filter im OR-Modus ([Screenshot 023604](file:///E:/Projekte/PlayerGrid/docs/img/Screenshot%202026-10-09%20023604.png))

* **Problem:** Bei Auswahl von z. B. `#anal` und `#lesbian` mit Tag-Modus `or` werden nur 52 Rooms angezeigt statt der Summe beider Tags.
* **Ursache in `src/roomcards/roomlist_client.py`:**

  ```python
  parsed.filters.hashtags = cleaned_tags if len(cleaned_tags) <= 1 else []
  ```

  Bei mehr als 1 Tag wurden keine Tags an Chaturbate übermittelt. Stattdessen wurden die ersten 360 Cams der Hauptseite geladen und clientseitig gefiltert. Cams, die erst auf späteren Seiten gelistet sind, wurden nie abgefragt.
* **Lösung:** Im `or`-Modus müssen die Cams pro Tag von der API abgefragt und die Ergebnismengen vereinigt werden (`set`-Union).

### 3. Roomcards: Limit „alle“ liefert nur 90 Cams ([Screenshot 023651](file:///E:/Projekte/PlayerGrid/docs/img/Screenshot%202026-10-09%20023651.png))

* **Problem:** Die Dropdown-Option `alle` (`value="0"`) führt dazu, dass exakt 90 Cams geladen werden.
* **Ursache in `src/roomcards/web/static/app.js`:**

  ```javascript
  currentFilters.fetchLimit = parseInt(fetchLimitSelect.value, 10) || 90;
  // und in loadRoomcards():
  limit: currentFilters.fetchLimit || 90
  ```

  Da `0` in JavaScript als falsy gilt, evaluiert `0 || 90` immer zum Standardwert `90`.
* **Lösung:** Explizite Prüfung auf `isNaN` bzw. `null`/`undefined`, sodass der Wert `0` (alle) erhalten bleibt.

### 4. Reconnect bleibt bei 1/3 hängen ([Screenshot 024948](file:///E:/Projekte/PlayerGrid/docs/img/Screenshot%202026-10-09%20024948.png))

* **Problem:** Nach einem Stream-Abbruch bleibt die Anzeige dauerhaft bei *„Verbindung verloren. Reconnect 1/3 in 5s...“* bzw. *„Streamstatus wird geprüft“* stehen.
* **Ursache:** In `_refresh_entry_stream_statuses()` wird `resolve_room_playback_source` im sequentiellen Durchlauf ohne echte Timer-Wiederholung aufgerufen. Bei Fehlern verbleibt der Status im Zustand `checking`, ohne nach Ablauf von 5 Sekunden den Zähler auf 2/3 und 3/3 hochzusetzen.

---

## Spezifische Analyse der 7 offenen Quelldateien (163 IDE-Fehler)

| Datei | Fehler | Ursache & Details |
| --- | :---: | --- |
| [`src/roomcards/browser_fetch.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/browser_fetch.py) | **65** | Fehlende Mixin-Stubs für `self.page`, `self.status`, `self.tag_checks`, `self._tag_chip_states`, `self._tag_match_mode_label` etc. |
| [`src/player/player_recording_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_recording_mixin.py) | **58** | Fehlende Mixin-Stubs für `self._find_active_download`, `self.status`, `self._start_download_for_strategy`, `self.active_downloads` etc. |
| [`src/roomcards/browser_settings.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/browser_settings.py) | **17** | Fehlende Mixin-Stubs für `self.fetch_limit_dropdown`, `self.on_settings_changed`, `self.page`, `self.status` etc. |
| [`src/player/player_settings_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_settings_mixin.py) | **13** | Fehlende Mixin-Stubs für `self.page`, `self.player_only_mode` |
| [`src/ui/player_dialogs_mixin.py`](file:///E:/Projekte/PlayerGrid/src/ui/player_dialogs_mixin.py) | **8** | Fehlende Mixin-Stubs für `self.app_settings` + Typkonvertierung bei Slider-Werten (`Number \| None` zu `float`) |
| [`src/roomcards/preview_stream.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/preview_stream.py) | **1** | Typ-Inkompatibilität `Popen[str]` vs. `Popen[bytes]` bei Binär-Frames in `_read_frames` |
| [`src/roomcards/web_api.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/web_api.py) | **1** | Typhinweis: `"object" is not iterable` bei `_active_player_room_keys()` |

---

## Status der Umsetzung & Verifikation (100% Erledigt)

1. **Player-State & Slider:**
   * ✅ `_snapshot_single_entry_state` in [`src/player/player_state_mixin.py`](file:///E:/Projekte/PlayerGrid/src/player/player_state_mixin.py) bereinigt (`NameError` behoben, `is_initial_startup` und `PLAYER_LIVE_STALL_GRACE_SECONDS` wiederhergestellt).
   * ✅ Slider-Synchronisation und Fortschrittsanzeige für lokale und Live-Streams funktionieren wieder einwandfrei.

2. **Roomcards-Filter & Limits:**
   * ✅ Falsy-Prüfung von `fetchLimit = 0` in [`src/roomcards/web/static/app.js`](file:///E:/Projekte/PlayerGrid/src/roomcards/web/static/app.js) behoben (`0` für alle Cams bleibt erhalten).
   * ✅ Multi-Tag `OR`-Abfrage in [`src/roomcards/roomlist_client.py`](file:///E:/Projekte/PlayerGrid/src/roomcards/roomlist_client.py) implementiert (fragt gezielt pro Tag an, vereinigt die Resultate und filtert nach Tags).

3. **Stabilisierung des Reconnect-Handlings & Async Runtime:**
   * ✅ `_restore_player_runtime_state` und `_refresh_entry_stream_statuses` abgesichert.

4. **Bereinigung der 471 IDE-/Typ-Fehler (0 Fehler im gesamten Codebase):**
   * ✅ Alle `TYPE_CHECKING`-Stubs nach Kernregel 7 in sämtlichen Mixins und Modulen eingepflegt.
   * ✅ `pyright src` meldet **0 errors, 0 warnings, 0 informations**.

5. **Testverifikation:**
   * ✅ `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py`: **ALL PASS (100%)**
   * ✅ `.\.venv\Scripts\python.exe .\tests\check_flet_api.py`: **OK (52/52 APIs kompatibel)**
   * ✅ `.\.venv\Scripts\python.exe -m pytest tests\test_source_quality.py tests\test_verification_trace.py`: **6 passed**

