<!-- markdownlint-disable MD033 -->
# Funktionale Anforderungen PlayerGrid

> **Ziel-Spezifikation:** Beschreibt, wie die App funktionieren soll. Haken setzen = Anforderung erfüllt und nachgewiesen.
> Der Weg dorthin steht in [UMSETZUNGSPLAN.md](UMSETZUNGSPLAN.md).

**Statusstand:** 2026-11-25

**Punktuelle Klarstellung FA-RC-25/38:** 2026-11-09

## Dashboard

| Kennzahl | Anzahl |
| -------- | -----: |
| 🟢 Erfüllt | 93 |
| 🔴🟡 Offen / teilweise | 16 |
| 📌 Dauerregeln | 4 |
| ⚪ Reserve / zurückgestellt | 4 |
| 🚫 Verworfen | 3 |
| **Gesamt** | **120** |

>**Dokumentierter Umsetzungsgrad (erfüllt von erfüllt + offen): 85 %**

| Bereich | Erfüllt | Offen / teilw. | Sonstige |
| ------- | ------: | -------------: | -------: |
| [A. Player und Grid](#a-player-und-grid) | 30 | 5 | 2 |
| [B. Download und Aufnahme](#b-download-und-aufnahme) | 21 | 4 | 4 |
| [C. Roomcards (Web-UI und Flet-Dialog)](#c-roomcards-web-ui-und-flet-dialog) | 31 | 5 | 1 |
| [D. Tastenkürzel](#d-tastenkürzel) | 5 | 0 | 0 |
| [E. Querschnitt und Qualität](#e-querschnitt-und-qualität) | 6 | 2 | 4 |

**Legende:** 🟢 erfüllt · 🟡 teilweise / Test oder Gegenprobe fehlt · 🔴 offen · 📌 Dauerregel · ⚪ Reserve · 🚫 verworfen

## Inhalt

- [Funktionale Anforderungen PlayerGrid](#funktionale-anforderungen-playergrid)
  - [Dashboard](#dashboard)
  - [Inhalt](#inhalt)
  - [Hinweise zur Lesart](#hinweise-zur-lesart)
    - [Quellenkürzel](#quellenkürzel)
  - [Offene Arbeit auf einen Blick](#offene-arbeit-auf-einen-blick)
    - [Schritt 1 (Kachelschließen)](#schritt-1-kachelschließen)
    - [Verifikationslücken](#verifikationslücken)
    - [Schritt 12 (Packaging, UI-Thread-Sicherheit \& Clean-Windows Release)](#schritt-12-packaging-ui-thread-sicherheit--clean-windows-release)
    - [Roadmap / Machbarkeit](#roadmap--machbarkeit)
    - [Neu erfasste offene Fehler- und Abnahmepunkte (07.11.2026)](#neu-erfasste-offene-fehler--und-abnahmepunkte-07112026)
  - [Offene Entscheidungen](#offene-entscheidungen)
  - [A. Player und Grid](#a-player-und-grid)
  - [B. Download und Aufnahme](#b-download-und-aufnahme)
  - [C. Roomcards (Web-UI und Flet-Dialog)](#c-roomcards-web-ui-und-flet-dialog)
  - [D. Tastenkürzel](#d-tastenkürzel)
  - [E. Querschnitt und Qualität](#e-querschnitt-und-qualität)
  - [Hinweise zur Pflege](#hinweise-zur-pflege)

## Hinweise zur Lesart

- **Quelle:** woher die Anforderung stammt. „abgeleitet“ = nur aus README/Architektur-Doku, vom Nutzer zu bestätigen. `NUTZER 08.10.` hat Vorrang vor älteren Dokumenten.
- **Status:** beschreibt den dokumentierten Umsetzungsstand, ist aber für eine aktuelle Aussage gegen Code und tatsächlich ausgeführte Tests zu prüfen. Ein Haken allein ist kein Testbeweis; datierte Prüfungen gelten nur für den genannten Prüfzeitpunkt.
- **Test:** vorhandene Testdatei als Hinweis; `fehlt` = noch kein Test.
- IDs: `FA-<Bereich>-<Nr>`, nie wiederverwenden. Neue Funktion zuerst hier eintragen, dann implementieren und testen.

### Quellenkürzel

| Kürzel | Datei |
| ------ | ----- |
| RCW4 | `docs/archive/rcw4_prompts/INDEX.md` |
| VM | `docs/archive/26_1510/VERIFICATION_MATRIX.md` (RC-01 … RC-11) |
| PR-x | `docs/archive/pr_plans/PR_PLAN_<x>_*.md` |
| README / ARCH / CL | `README.md` / `src/CLAUDE.md`, `CLAUDE.md` / `CHANGELOG.md` |
| RB | `docs/active/RUNBOOK_REVIEW_AND_TESTING.md`, `docs/active/TODO.md` |
| RECENT | `docs/active/RECENT_CHANGES.md` |
| BUG / FALT | frühere Fehlerübersicht bzw. Anforderungsliste, hier konsolidiert |
| NUTZER | Meldung/Entscheidung des Nutzers (Sitzung 08.10.2026) |

## Offene Arbeit auf einen Blick

(9 Anforderungen)

### Player-Freeze-/Reconnect-Diagnose (Stand 07.11.2026)

- **Bestätigte Ursachen:** Ein laufender Seek konnte durch den Snapshot überschrieben werden; ein eingefrorener Live- oder Growing-Playback wurde trotz unveränderter Position als gesund behandelt; ein Reconnect konnte nach fehlgeschlagenem `play()` fälschlich `playing` melden; der synchrone Reload-Fallback setzte die Playlist ohne anschließendes `play()`. Zusätzlich wurden dieselben fehlerhaften Erfolgsannahmen beim Wiederherstellen nach Fensterminimierung, beim Growing-File-EOF-Resume, beim lokalen Aufnahme-Handoff und beim Growing-Playlist-Handoff abgesichert.
- **Roomcards-Vorschau:** `/preview-tab` fordert derzeit maximale Qualität an und reicht den MP4-Stream ungedrosselt weiter. Das ist ein belegter indirekter Bandbreiten-/Ressourcenfaktor, aber kein direkter Player-State-Fehler.
- **UI-Thread-Vertrag:** Der Quellen-Fallback führt bei fehlendem oder fehlschlagendem `page.run_task` keine synchrone Netzwerkauflösung mehr aus; der Fehler wird sichtbar gemeldet.
- **Diagnose:** `logs/player.log` protokolliert Stall-Beginn/-Ende, Seek-Snapshot-Unterdrückung, `play()`-Fehler, Reconnect-Auflösung und den synchronen Reload-Fallback. Vollständige Flet-/Live-Stream-Abnahme bleibt offen.

### Schritt 1 (Kachelschließen)

- [ ] [FA-DL-16](#fa-dl-16) 🟡 Asynchroner Fensterabschluss nach Keep/Delete ist im echten Flet-`page.run_task`-Pfad noch nicht nachgewiesen → [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)

### Verifikationslücken

- [ ] [FA-PL-07](#fa-pl-07) 🟡 Native Flet-Controls sind aus; das sichtbare Hover-Overlay ist nicht im echten Fenster abgenommen → [Schritt 8](UMSETZUNGSPLAN.md#schritt-8)
- [x] [FA-PL-12d](#fa-pl-12d) 🟢 Dauer-Retry-Verhalten mit fokussiertem Regressionstest → [Schritt 8](UMSETZUNGSPLAN.md#schritt-8)
- [ ] [FA-PL-16](#fa-pl-16) 🟡 Werte sind getestet, vollständige sichtbare Anordnung und Endzeit nicht abgenommen → [Schritt 8](UMSETZUNGSPLAN.md#schritt-8)
- [ ] [FA-PL-22](#fa-pl-22) 🟡 Menü- und Verlaufsanforderungen nur teilweise durch Tests abgedeckt → [Schritt 8](UMSETZUNGSPLAN.md#schritt-8)
- [ ] [FA-DL-28](#fa-dl-28) 🟡 Automatisiert geprüft; sichtbare Flet-Abnahme offen → [Schritt 8](UMSETZUNGSPLAN.md#schritt-8)

### Schritt 12 (Packaging, UI-Thread-Sicherheit & Clean-Windows Release)

- [ ] [FA-QS-03](#fa-qs-03) 🟡 Gepackter `PlayerGrid.exe`-Pfad ist noch nicht auf DIST2 verifiziert → [Schritt 12](UMSETZUNGSPLAN.md#schritt-12)
- [ ] [FA-QS-09](#fa-qs-09) 🔴 Release-Reihenfolge DIST2/DIST2B (Clean-Windows) → [Schritt 12](UMSETZUNGSPLAN.md#schritt-12)

### Roadmap / Machbarkeit

- [ ] [FA-PL-31](#fa-pl-31) 🔴 Windows-Desktop Drag & Drop: Machbarkeit und Produktentscheidung offen → [Roadmap](UMSETZUNGSPLAN.md#folgeschritte--feature-roadmap-übersicht)

### Neu erfasste offene Fehler- und Abnahmepunkte (07.11.2026)

Diese Punkte stammen aus der aktuellen Nutzerbeobachtung und der folgenden
Fehlersuche. Sie sind bewusst noch nicht als erfüllt markiert und werden erst
nach Red-Reproduktion, gezieltem Fix und sichtbarer Gegenprobe in die
Erfüllungszählung übernommen. Der verbindliche Arbeitsablauf steht in
[UMSETZUNGSPLAN.md](UMSETZUNGSPLAN.md#offener-fehlerstrang-roomcards-web-ui-und-player-stabilität-2026-11-07).

- [ ] **FA-RC-33** 🟡 Tab-Wechsel ist race-sicher: Nur die letzte gültige
  Auswahl aus **Alle**, **Im Grid**, **Favoriten Live** und
  **Favoriten offline** darf den sichtbaren Roomcard-Zustand rendern; alte
  oder abgebrochene Antworten dürfen keine neuere Auswahl überschreiben.
- [ ] **FA-RC-34** 🟡 Hover-Previews werden bei schnellem Überfahren sauber
  beendet, ohne unnötige parallele Streamer-/ffmpeg-Wechsel oder eine
  Request-Flut. Der globale Preview-Guard darf keinen neuen gültigen
  Vorschau-Start unvorhersehbar verdrängen.
- [ ] **FA-RC-35** 🟡 Die Vorschau im neuen Browser-Tab startet ohne
  manuellen Reload. Der Nachweis umfasst HTTP-/Media-Ereignisse bis zum
  ersten abspielbaren/dekodierbaren Zustand sowie einen negativen Fehlerpfad.
- [ ] **FA-RC-36** 🟡 „Weitere Filter“ bleibt bei relevanten Viewportbreiten
  vollständig sichtbar und lässt sich über das festgelegte Bedienverhalten
  schließen; die Prüfung ist unabhängig von Browser-Zoom.
- [ ] **FA-RC-37** 🟡 Roomcard-Raster und Aktionsbutton bleiben mit der
  vergrößerten Kachel-Mindestbreite von **286px** (130 % der bisherigen
  220px-Basis) bedienbar: Kacheln bleiben lesbar, der Button wird nicht
  abgeschnitten und die Beschriftung bleibt fachlich eindeutig.
- [x] <a id="fa-rc-38"></a>**FA-RC-38** 🟢 Aktivitäts-/Tab-Anzeige erreicht nach Player-Start und
  Player-Ende ohne unnötig langen Refresh-Verzug den sichtbaren Endzustand.
  - **Nachweis (09.11.2026):** `.\.venv\Scripts\python.exe .\tests\verify_web_ui.py` (**23 Checks bestanden**). Der echte Playwright-Browser zeigt Start und Ende im „Im Grid“-Tab jeweils innerhalb des 3-s-Prüflimits; unveränderter Status löst keinen zusätzlichen Room-Reload aus. Eine verzögerte Initialantwort mit zwischenzeitlichem Player-Start wird ebenfalls korrekt abgeglichen.
  - **Abgrenzung:** Der Browser-Test steuert den API-Aktivitätszustand kontrolliert; der gekoppelte Lauf mit einer echten PlayerGrid-Instanz bleibt eine manuelle Plattformabnahme.

## Offene Entscheidungen

**Entschieden & verbindlich (Stand 08.10.):**

- **Karten-Entfernung (FA-PL-04, FA-PL-26):** Sequentielles Nachrücken (Links-Shift) aller nachfolgenden Karten und dynamische Grid-Verkleinerung (`target_slots = max(1, current - 1)`). Das alte Konzept „letzten Slot in Lücke tauschen“ ist **überholt**.
- **Aufnahme behalten/löschen (FA-DL-15, FA-PL-26):** Einheitlicher Dialog mit den Schaltflächen **„Speichern“** (Datei bleibt im Zielordner) und **„Löschen“** (physikalische Löschung der `.mkv` und aller `.part*`-Segmente von Datenträger).
- **Lautstärkeregelung (FA-PL-13, FA-PL-25):** Sofortige synchrone Wirkung auf `video.volume`/`video.muted` und proportionale Master-Skalierung ($V_{\text{effective}} = V_{\text{player}} \cdot V_{\text{master}} / 100$).
- **App-Start ohne Wiederherstellungs-Popup (FA-PL-09):** PlayerGrid startet sauber und leer ohne ungefragte Re-Downloads oder Ghost-Streams alter Sitzungen.
- **Recorder-Ende & Stream-Status (FA-PL-24, FA-PL-12b):** Recorder-Jobs enden laut Prozessstatus (`proc.poll()`); das EOF der lokalen Player-Wiedergabe wird separat behandelt. Auto-Aufnahmen werden beim Schließen der Playerkachel abgefragt, der Dialog für abgeschlossene Standard-Downloads ist optional. Remote-Streams ohne Aufnahme behalten die begrenzte Statusprüfung und die asynchronen Reconnect-Versuche aus FA-PL-12b. Ein HLS-`ENDLIST`-Erkennungspfad ist im aktiven Code nicht belegt.
- **Auflösungs-Beschränkung (FA-PL-12c, FA-DL-24):** Soll: strikt nur **2K (1440p)** oder **1080p**; ein Fallback unter 1080p ist **überholt**. Die Umsetzung ist bei unbekannten/mischten HLS-Varianten und Reload-/Reconnect-Pfaden noch nicht vollständig abgesichert; der aktuelle Status steht in [FA-PL-12c](#fa-pl-12c) und [Schritt 10](UMSETZUNGSPLAN.md#schritt-10).
- **Download-Parallelität (FA-DL-11, FA-DL-23):** Unbegrenzte parallele Downloads. Künstliche Beschränkung (`MAX_CONCURRENT_DOWNLOADS = 3`) und Warteschlangen-Restcode wurden deaktiviert.
- **Tastenkürzel (FA-TK-01–FA-TK-05):** `Strg+O` (Datei), `Strg+L` (URL), `Strg+W` (sicheres Schließen), `R` (Roomcards-Web-UI), `M` / `Leertaste` auf Hover-Player (mit `Umschalt` global).
- **Stream-Playback & Aufnahme-Entkopplung (FA-PL-18, FA-PL-18b, FA-DL-17):** Live-Netzwerk-Streams mit aktiver Aufnahme werden erst nach dem Mindestpuffer von 8 MB (`GROWING_RECORDING_READY_BYTES`, siehe FA-PL-18) auf die wachsende lokale `.mkv`/`.part*.mkv`-Datei umgestellt (Schutz vor 2-3s Demuxer-EOF-Freeze); Streams ohne aktive Aufnahme verbleiben auf ihrer Remote-URL (`http://`, `https://`). Bei wachsenden lokalen Aufnahmen (Time-Shift / Wiedergabe von Disk) erfolgt die Nachführung der Videolänge dynamisch über einen asynchronen Duration-Monitor (`probe_growing_duration`), **ohne** `video.playlist` neu zu laden.

## A. Player und Grid

- [x] **FA-PL-01** 🟢 Mehrere Streams gleichzeitig in einem Grid mit 1–8 Spalten abspielen. Die Spaltenzahl ist über das sichtbare Menü und die Tastenkürzel einstellbar; das Menü bietet alle Werte von 1 bis 8.
  - **Nachweis:** Tests: `tests/verify_player_grid.py`, `tests/player/test_keyboard_hover_controls.py`; sichtbares Menü und `set_cols()`: `src/player/player_grid.py`

- [x] **FA-PL-02** 🟢 Quellen hinzufügen: URL, Datei, mehrere Quellen (eine pro Zeile), Chaturbate-Room-URL. Normalisierung über `to_media_src()`.
  - **Nachweis:** Test: `test_pick_local_files.py`, `verify_player_grid.py`; Quelle: ARCH, PR-E3

- [x] **FA-PL-03** 🟢 Playback-Auflösung: Room-URL wird in eine abspielbare Stream-URL umgewandelt (`room_playback.py`).
  - **Nachweis:** Test: `verify_player_grid.py`

- [x] **FA-PL-04** 🟢 **Karten-Entfernung & Grid-Schrumpfung:** Beim Schließen eines Players rücken alle nachfolgenden Karten sequentiell nach links auf (Links-Shift); das Grid schrumpft (`target_slots = max(1, current - 1)`). Alle übrigen Karten behalten ihre Identität, Quelle und Abspielposition.
  - **Nachweis:** Status: erfüllt (Schritt 1 abgeschlossen, Commit `b72f53c`); Test: `tests/player/test_p2_grid_shift_red.py`, `verify_player_grid.py:5213-5275`; Quelle: NUTZER 08.10., ARCH, VM

- [x] **FA-PL-05** 🟢 Nach dem Schließen zeigt jede verbleibende Karte exakt ihre zugewiesene Quelle; keine Duplikate, keine vertauschten/falschen Streams, Streams starten nicht neu (Karten-Schlüssel `player-card-<id>`).
  - **Nachweis:** Status: erfüllt (Schritt 1 abgeschlossen, Commit `b72f53c`); Test: `tests/player/test_p2_grid_shift_red.py`, `verify_player_grid.py`; Quelle: NUTZER, VM

- [x] **FA-PL-06** 🟢 Neue Streams lassen sich nach dem Schließen von Slots nahtlos weiter hinzufügen und laden.
  - **Nachweis:** Status: erfüllt (Schritt 1 abgeschlossen); Test: `verify_player_grid.py`; Quelle: NUTZER

- [ ] **FA-PL-07** 🟡 Pro Karte: Stumm, Pause/Abspielen, Wiedergabegeschwindigkeit, Zu Live springen, Slot maximieren, Vollbild (F11), erweiterte Steuerung, weitere Aktionen. Das native Flet-Overlay ist aus (`show_controls=False`); Hover blendet nur die eigenen Controls ein.
  - **Nachweis:** Logik-/Control-Tests vorhanden; das sichtbare Hover-Overlay und `show_controls=False` sind nicht am echten Flet-Fenster abgenommen. Siehe T7 und die manuelle UI-Abnahme in Schritt 8.

- [x] **FA-PL-08** 🟢 Lautstärke: UI-Ereignis → Wert → `Video(volume, muted)` → Icon; Mute wirkt wirklich.
  - **Nachweis:** Test: `test_media_state.py`, `verify_player_grid.py`; Quelle: VM, CL (G2)

- [x] **FA-PL-09** 🟢 **Sauberer App-Start ohne Wiederherstellungs-Popup:** PlayerGrid startet sauber ohne störenden Wiederherstellungs-Dialog alter Streams/Downloads (verhindert unerwünschte Re-Downloads/Ghost-Streams); Einstellungen und Fenstergrößen bleiben erhalten.
  - **Nachweis:** Status: erfüllt (Entscheidung 08.10.); Test: `test_settings_session_restore.py`; Quelle: NUTZER 08.10., PR-I1

- [x] **FA-PL-10** 🟢 Fenstergröße und Layout reagieren auf Änderungen (`page.on_resize`).
  - **Nachweis:** Test: `verify_player_grid.py`

- [x] **FA-PL-11** 🚫 ~~Hover-Thumbnail auf der Playerkarte.~~
  - **Nachweis:** Status: verworfen (bewusst, 08.10.); Hover-Vorschau gibt es nur in den Roomcards; Quelle: BUG

- [x] **FA-PL-12a** 🚫 ~~Tag-Pills auf der Playerkarte (und Tag-Pills als Web-UI-Soll in FALT).~~
  - **Nachweis:** Status: verworfen (Entscheidung 08.10.); FALT-Eintrag ist damit überholt; Quelle: BUG, NUTZER

- [x] **FA-PL-12b** 🟢 **Nicht-blockierender Reconnect-Lifecycle, Status-Erkennung & Fast-Exit:** Reconnect-Zyklen (*„Verbindung verloren. Reconnect n/3 in Xs...“*) und Netzwerk-Vorprüfungen dürfen den periodischen UI-Refresh-Loop (`_download_refresh_loop`) zu keinem Zeitpunkt synchron oder per blockierendem `await asyncio.to_thread` aufhalten. Der Reconnect wird nach Countdown-Ablauf über `page.run_task` als eigenständiger Hintergrund-Task mit Concurrency-Semaphore (max. 2) und 8s Timeout ausgeführt. Manuell pausierte Player (`user_paused=True`) sowie Player während der aktivierten Pause bei Fensterminimierung lösen keinen automatischen Reconnect aus; laufende Reconnect-Tasks werden für die Minimierungsdauer abgebrochen.
  - **Erweiterte Status-Erkennung & Badges:** Präzise Klassifizierung des Stream-Zustands anhand von HTTP- und Resolver-Meldungen: `offline` (🔴 *STREAM OFFLINE*), `away` (🟡 *STREAMER ABWESEND*), `private` (🟣 *PRIVATE SHOW*), `password` (🟠 *PASSWORTGESCHÜTZT*), `ended` (⚪ *STREAM BEENDET*) und `interrupted` (🔴 *STREAM UNTERBROCHEN*).
  - **Fast-Exit bei endgültigen Fehlern:** Bei endgültigen Zuständen (`ended`, `offline`, `private`, `password`) bricht der Reconnect nach dem aktuellen Versuch ab (`reconnect_attempts = 0`), statt weitere Retry-Zyklen auszuführen. Bei aktiver Auto-Aufnahme wird der Recorder gestoppt; vorhandene lokale Wiedergabe läuft bis zum Dateiende weiter. Die Behalten/Löschen-Abfrage wird erst beim Schließen der Playerkachel ausgelöst (FA-PL-26), nicht sofort beim Stream-Ausfall.
  - **Terminal-Guard:** `_refresh_entry_stream_statuses` ignoriert Streams in terminalen Zuständen und startet keine erneuten Reconnect-Schleifen.
  - **Status:** erfüllt (15.10.2026, Fast-Exit & differenzierte Status-Klassifizierung implementiert)
  - **Quelle:** NUTZER 15.10.2026, BUG
  - **Test:** `tests/player/test_stream_reconnect_nonblocking.py`, `tests/verify_player_grid.py`

- [ ] **FA-PL-12c** 🟡 **Strikte 2K/1080p Auflösungsprüfung:** Es werden ausschließlich Streams in **2K (2560×1440)** oder **1080p (1920×1080)** geladen und abgespielt. Ist keine dieser Auflösungen verfügbar, scheitert der Download/Start mit der deutschen Meldung *„Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt.“* (kein sub-1080p Fallback).
  - **Nachweis:** Download-Prüfung und bekannte reine Unter-1080p-HLS-Fälle sind automatisiert abgedeckt. Bei gemischten Qualitätsstufen mit separatem Audio, unbekannter Auflösung sowie in Reload-/Reconnect-Pfaden ist die strikte Playback-Grenze noch nicht vollständig abgesichert; echte Flet-/Live-Abnahme offen. Details: [Schritt 10](UMSETZUNGSPLAN.md#schritt-10).

- [x] **FA-PL-12d** 🟢 Retry der Videodauer für lokale/wachsende Dateien: höchstens 3 Versuche mit 1,5 s Pause, danach einmal ffprobe (`player_render_mixin.py`). Kein Dauerabfragen.
  - **Nachweis:** `.\.venv\Scripts\python.exe -m pytest tests\player\test_growing_monitor.py -q` prüft drei `get_duration()`-Aufrufe, zwei 1,5-s-Pausen und genau einen ffprobe-Fallback.

- [x] **FA-PL-13** 🟢 Streams starten **stumm** (neue Streams immer `muted=True`, unabhängig vom Setting; Mute betrifft nur die Player-Lautstärke, nie den Audio-Track der Aufnahme; Regression vom 18.08. behoben); Entstummen und Lautstärkeregler wirken **sofort synchron** (direkt auf `video.muted`/`video.volume`). (Hinweis: Das asynchrone Audio-Fading aus alten Archiv-Dokumenten ist verworfen/überholt).
  - **Nachweis:** Status: erfüllt (Soll bestätigt); Test: `test_media_state.py`, manuell (Ton nie automatisch prüfbar); Quelle: RB/TODO 26.09., RECENT 26.09., NUTZER 08.10.

- [x] **FA-PL-14** 🟢 Chaturbate-Wiedergabe lädt Video und Audio **gemeinsam** über die Edge-HLS-Master-Playlist (`/get_edge_hls_url_ajax/`); die Master-Playlist mit separaten Audiospuren (`#EXT-X-MEDIA:TYPE=AUDIO`) bleibt erhalten.
  - **Nachweis:** Test: `verify_player_grid.py`; Quelle: RECENT 26.09., FALT

- [x] **FA-PL-15** 🟢 Neue Streams starten automatisch (Autoplay per `video.play()`, kein Start im Pausenzustand).
  - **Nachweis:** Quelle: RECENT 28.09., FALT

- [ ] **FA-PL-16** 🟡 Unterer Videobalken: Fortschritt, vergangene Zeit, Gesamtdauer, Endzeit; Play/Pause-Icon (▶ / ❚❚) folgt dem Zustand. Dateiname/Username steht nur in der oberen Leiste.
  - **Nachweis:** `tests/test_duration_and_progress.py` prüft Fortschritts-/Zeitwerte; `tests/player/test_player_card_builder.py` prüft die Controls. Die vollständige sichtbare Anordnung und Endzeit sind noch nicht am echten Flet-Fenster abgenommen.

- [x] **FA-PL-17** 🟢 Beim Nachrücken im Grid starten verbleibende Player **nicht** neu und springen nicht auf Position 0 (eindeutiger Karten-Key `player-card-<id>`).
  - **Nachweis:** Status: erfüllt (Schritt 1 abgeschlossen); Test: `verify_player_grid.py:5213-5275`; Quelle: RB/TODO 26.09., RECENT 26.09.

- [x] **FA-PL-18** 🟢 **Wachsende lokale .mkv-Aufnahme im Player (Buffer-Delay & EOF-Schutz):** Wird ein Stream mit Aufnahme gestartet, wird die lokale `.mkv`/`.part1.mkv`-Datei als Wiedergabequelle in den Player eingebunden. Um ein vorzeitiges Pausieren/Einfrieren (Dateiende/EOF-Effekt) zu verhindern, durchläuft der Player eine initiale Puffer-Phase: Erst wenn die Datei eine Mindestgröße von **8 MB** (`GROWING_RECORDING_READY_BYTES`, ca. 8–10 Sekunden Video) erreicht hat, wird die Datei im Player gemountet. Bis dahin zeigt die Playerkachel den Pufferfortschritt an (*„Puffere Aufnahme (X / 8 MB)...“*). Durch `VideoConfiguration(mpv_properties={"keep-open": "always"})` und einmaliges Setzen der Playlist bleibt der Player dauerhaft aktiv und wartet nativ auf nachwachsende Segmente.
  - **Nachweis:** Status: erfüllt (15.10.2026, Puffer-Delay & Growing-File-Lifecycle implementiert); Test: `tests/player/test_stream_lifecycle.py`, `verify_player_grid.py`; Quelle: NUTZER 15.10.2026

- [x] **FA-PL-18b** 🟢 **Asynchrones Duration-Monitoring wachsender Mediendateien:** Wird eine wachsende lokale Aufnahme (`.mkv` / `.part`) im Player abgespielt, wird `video.playlist` initial genau einmal gesetzt und während der Wiedergabe **niemals** neu zugewiesen (Demuxer-Schutz AP-8.3e). Ein asynchroner Monitor-Task (`_monitor_growing_duration`) fragt alle 2 s die aktuelle Dauer via `video.get_duration()` bzw. `probe_growing_duration` (ffprobe) ab und aktualisiert dynamisch die UI-Zeitleiste (`player_state["duration_ms"]`). Beim Entfernen der Kachel oder bei App-Shutdown wird der Task sauber abgebrochen (`_cancel_growing_monitor`).
  - **Nachweis:** Status: erfüllt (15.10.2026, Phase 3 implementiert); Test: `tests/player/test_growing_monitor.py`, `verify_player_grid.py`; Quelle: NUTZER 15.10.2026, `IMPLEMENTATION_PLAN_STREAM_LIFECYCLE.md`

- [x] **FA-PL-18c** 🟢 **Entkopplung Download-Recorder vs. Player-Reconnect (Download-Vorrang):** Läuft für eine Playerkachel eine aktive Aufnahme (Background-Recorder `dl_cb.py`), übernimmt ausschließlich der Download-Prozess die Verbindungsüberwachung und Reconnect-Versuche auf Netzwerkebene. Der Player selbst führt bei aktiver Aufnahme *keinen* parallelen Netzwerk-Reconnect durch (`_refresh_entry_stream_statuses` überspringt Kacheln mit aktivem Download-Job). Dadurch werden doppelte parallele HTTP-Requests und Playlist-Ping-Pong-Deadlocks in `libmpv` zuverlässig verhindert. Der Player liest kontinuierlich aus der lokalen Datei (`keep-open=always`), bis der Recorder die Datei abschließt oder beendet.
  - **Nachweis:** Status: erfüllt (15.10.2026, Download-Guard implementiert); Test: `tests/player/test_stream_reconnect_nonblocking.py`, `verify_player_grid.py`; Quelle: NUTZER 15.10.2026

- [x] **FA-PL-19** 🟢 Favorit direkt auf der Playerkarte markieren/entfernen (nur HTTP-Rooms mit Room-Namen; für lokale Dateien und HLS-URLs ohne Namen kein Button). Persistenz `roomcard_favorites`.
  - **Nachweis:** Test: `verify_player_grid.py`; Quelle: RB, TODO

- [x] **FA-PL-20** 🟢 Playback-only-Anbieter (Pornhub, phncdn, xHamster): Link wird über `yt-dlp -g` aufgelöst (erst `--impersonate chrome`, dann normal); Chrome-User-Agent und Referer gehen an `flet_video`; **kein Download-Knopf, keine Auto-Aufnahme**.
  - **Nachweis:** Test: `verify_player_grid.py`; Quelle: RECENT 21.09.

- [x] **FA-PL-21** 🟢 xHamster-Live-URLs (`xhamsterlive.com/<name>`, lokalisierte Subdomains) werden erkannt und zur aktuellen HLS-Master-Playlist aufgelöst; Wiedergabe und Aufnahme über die vorhandenen HLS-/ffmpeg-Pfade. Keine xHamster-Roomcards (Roomcards bleibt Chaturbate).
  - **Nachweis:** Test: `test_xhamster_live.py`; Quelle: TODO 07.09., RECENT 07.09.

- [ ] **FA-PL-22** 🟡 Menü **Datei**: nur lokale Datei-Aktionen („Datei öffnen“, „Dateipfad eingeben“, „Dateiverlauf“) und Player-Steuerung. Menü **Aufnahmen**: Stream/URL-Aktionen („URL eingeben“, „URL-Verlauf“, „Mehrere Quellen“, „Letzte Aufnahme öffnen“, „Letzte 5 Aufnahmen laden“). URL- und Dateiverlauf sind getrennte Dialoge, deren Einträge direkt als Karten klickbar sind (Dateigröße, Datum, Status, Domain), ohne Auswahl-Checkboxen. Im `…`-Menü der Karte keine doppelten Einträge zu direkten Buttons (Stumm, Aufnahme jetzt behalten).
  - **Nachweis:** Teilprüfungen in `tests/ui/test_packet2_menus.py`, `tests/ui/test_packet4_shortcuts_and_drag_drop.py` und `tests/verify_player_grid.py`; die vollständigen Verlaufseintrags- und Duplikat-Akzeptanzkriterien sind dadurch nicht sämtlich abgedeckt.

- [x] **FA-PL-23** 🟢 Medientyp-Zustand `video`/`image`/`none`: Bild- und Pausenintervalle werden als Gaps protokolliert; bei `image` ist der Video-Control ausgeblendet. Nur explizite Adapter-Signale zählen (kein Bildmodus bei pausiertem Tab oder unverändertem Bild).
  - **Nachweis:** Test: `test_media_state.py`; Quelle: RECENT 21.09., TODO

- [x] **FA-PL-24** 🟢 **Aufnahme-Ende & natürlicher Recorder-Prozess-Exit:** Das Ende eines Recorder-Jobs wird über das Prozessende (`proc.poll() is not None`) erkannt; der Player behandelt das Dateiende der lokalen Wiedergabe separat. Bei abgeschlossenen Standard-Downloads erscheint eine Keep/Delete-Abfrage nur, wenn `download_prompt_on_complete` aktiviert ist; Auto-Aufnahmen werden über den Player-Lifecycle und beim Schließen der Kachel abgefragt. Für Remote-Player ohne aktive Aufnahme bleibt die periodische Stream-Statusprüfung mit begrenzten asynchronen Reconnect-Versuchen aus FA-PL-12b aktiv. Starre Dateiwachstums-Watchdogs zur Erkennung des Recorder-Endes sind entfallen.
  - **Nachweis:** Status: erfüllt / vereinfacht (08.10.); Test: `verify_player_grid.py`; Quelle: NUTZER 08.10.

- [x] **FA-PL-26** 🟢 **Player schließen (X) & Abschlussabfrage:** Die Karte verschwindet vollständig aus dem Grid, nachfolgende Karten rücken nach links auf und das Grid schrumpft. Bei laufender oder beendeter Aufnahme erscheint verbindlich die Abfrage **„Aufnahme behalten?“** mit den Schaltflächen **„Speichern“** und **„Löschen“**. Klick auf **„Löschen“** entfernt die `.mkv`-Videodatei und alle `.part*`-Segmente physisch von Datenträger. **„Speichern“** belässt die Datei im Downloadverzeichnis.
  - **Nachweis:** Status: erfüllt (Schritt 1 abgeschlossen); Test: `verify_player_grid.py`; Quelle: NUTZER 08.10.

- [x] **FA-PL-26b** 🟢 **Dateisperren-Freigabe (`libmpv`) & Freezeschutz bei Behalten/Löschen-Dialog:** Vor dem Einblenden des modalen Dialogs *„Aufnahme behalten oder löschen?“* (beim Schließen der Kachel oder automatischem Stream-Ende) gibt die App das Windows-Dateihandle von `libmpv` verbindlich frei: Die Playlist wird geleert (`video.playlist = []`) und der Hintergrund-Monitor für wachsende Dateien abgebrochen (`_cancel_growing_monitor`). Dadurch werden Windows-Dateisperren (`WinError 32: Der Prozess kann nicht auf die Datei zugreifen`) beim anschließenden Löschen/Umbenennen verhindert. Zudem sind Datei-Scans und ffprobe-Prüfungen (`video_trim.py`) mit einem strikten 3,0-Sekunden-Timeout versehen, um ein vollständiges Einfrieren der GUI bei blockierenden ffprobe-Prozessen auszuschließen.
  - **Nachweis:** Status: erfüllt (15.10.2026, File-Lock-Release & Trim-Timeout implementiert); Test: `tests/player/test_stream_reconnect_nonblocking.py`, `verify_player_grid.py`; Quelle: NUTZER 15.10.2026

- [x] **FA-PL-27** 🟢 **Fortschrittsbalken & Wiedergabefortschritt (P10):** Der Fortschrittsslider einer neu erstellten Playerkarte wird initial bei 0 % (`value=0`, farblos/leer) aufgebaut. Während der Wiedergabe fragt `_snapshot_player_runtime_states()` im Hintergrund-Loop kontinuierlich `get_current_position()` und `get_duration()` ab. Der rote Balken (`active_color = RED_500`) wandert kontinuierlich synchron mit der abgespielten Zeit (`pos_ms / dur_ms`) von links nach rechts, während der noch verbleibende Teil transparent-grau (`inactive_color`) bleibt. Die Zeitanzeige daneben aktualisiert sich im Format `MM:SS / MM:SS (Ende HH:MM)`.
  - **Nachweis:** Status: erfüllt (P10 behoben in `player_render_mixin.py`, `player_state_mixin.py`, `player_download_mixin.py`); Test: `tests/test_ui_improvements.py`, `tests/verify_player_grid.py`; Quelle: Nutzer & Audit 08.10., P10

- [x] **FA-PL-25** 🟢 **Lautstärke & Master-Regler:** Master-Lautstärkeregler skaliert die individuelle Lautstärke jedes Players ($V_{\text{effective}} = \frac{V_{\text{player}} \cdot V_{\text{master}}}{100}$). Bei Master = 0 % werden alle Player gemutet. Beim Wiederaufdrehen kehrt jeder Player zu seiner skalierten Lautstärke zurück, ohne individuelle Einstellungen zu überschreiben. Master-Lautstärke ist persistent in den App-Settings (`master_volume`).
  - **Nachweis:** Status: erfüllt (Schritt 9 abgeschlossen); Test: `tests/player/test_keyboard_hover_controls.py`, `verify_player_grid.py`; Quelle: Archiv `plan_refined_roadmap.md` Task 0-2, Nutzer 08.10.

- [x] **FA-PL-28** 🟢 **Kompakte Kachel-Controls, Schneller Tempo-Zyklus & 16:9-Geometrie:** Die Steuerleiste am unteren Kachelrand ist horizontal verdichtet (Icons 22x22px, Spacing 3px, kompakter Lautstärke-Slider 75px für maximalen Platz des Timeline-Balkens). Der Speed-Badge ist dauerhaft sichtbar (`1x`, `1.25x`, etc.) und schaltet bei Klick direkt zyklisch durch: `1.0x` $\rightarrow$ `1.25x` $\rightarrow$ `1.5x` $\rightarrow$ `2.0x` $\rightarrow$ `0.5x` $\rightarrow$ `1.0x`. Redundante Tempo-Einträge im Zahnrad-Menü sowie redundante Aktionen („Neu laden“, „Duplizieren“, „Fokus“) wurden entfernt; das Zahnrad dient primär Spezialwerkzeugen wie dem manuellen Schnitt/Trimmen. Die Kacheln sind strikt auf 16:9 (`child_aspect_ratio = 16 / 9`) begrenzt, um auf Standard- (16:9) sowie Ultrawide-Bildschirmen (21:9 / 32:9) leere schwarze Ränder rechts vom Video zu verhindern.
  - **Nachweis:** Status: erfüllt (16.10.2026); Test: `tests/player/test_packet1_player_card_controls.py`, `verify_player_grid.py`; Quelle: NUTZER 16.10.2026, `plan_1_controls_and_trim.md`

- [x] **FA-PL-29** 🟢 **Echter Vollbildmodus ohne Windows-Titelleiste:** Beim Wechsel in den Vollbildmodus wird die native Betriebssystem-Titelleiste ausgeblendet (`window.title_bar_hidden = True`) und beim Verlassen wiederhergestellt. Dadurch werden die Player-Kacheln über die gesamte vertikale Bildschirmhöhe gestreckt und untere Bedienelemente werden auf keinem Display abgeschnitten.
  - **Nachweis:** Status: erfüllt (16.10.2026); Test: `verify_player_grid.py`; Quelle: NUTZER 16.10.2026, `plan_1_controls_and_trim.md`

- [x] **FA-PL-30** 🟢 **Konsolenlose Fenster-Auslagerung & Live-Button:** Das Auslagern von Streams in ein separates Fenster („In neuem Fenster laden“) erfolgt ohne Aufpoppen eines störenden Konsolen-/PowerShell-Fensters (unterdrückt via `pythonw.exe`, `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP` und `DEVNULL`). Bei Live-Streams steht in den Kachel-Controls ein kompakter „LIVE“-Sprungbutton mit rotem Indikator zur Verfügung. Der Sprung ans aktuelle Dateiende setzt die Wiedergabe fort, außer der Player wurde ausdrücklich manuell pausiert.
  - **Nachweis:** Status: erfüllt (16.10.2026); Test: `verify_player_grid.py`, `tests/player/test_packet1_player_card_controls.py`; Quelle: NUTZER 16.10.2026

- [ ] **FA-PL-31** 🔴 **Desktop OS Drag & Drop für Videodateien und URLs:** Ziehen und Ablegen von Mediendateien (.mp4, .mkv) oder Stream-Links direkt aus dem Windows Explorer / Desktop auf das PlayerGrid-Fenster. Flet Desktop unterstützt OS-Dateidrops nativ bisher nur eingeschränkt über interne `Draggable`/`DragTarget` und nicht über das Desktop-Fenster; die Einbindung eines nativen Drop-Plugins (`flet-dropzone` mit `desktop_drop`) oder eine Hook-Erweiterung ist erforderlich.
  - **Status:** offen / in Analyse (Flet Desktop Limitation)
  - **Quelle:** NUTZER 16.10.2026
  - **Test:** `tests/ui/test_packet4_shortcuts_and_drag_drop.py`

## B. Download und Aufnahme

- [x] **FA-DL-01** 🟢 Download über Dialog; Quelle wird über `download_strategy.py` klassifiziert (Chaturbate-Room, HLS-Master/-Media, HTTP-Medium, lokale Datei).
  - **Nachweis:** Test: `verify_player_grid.py`, `test_player_download_mixin.py`

- [x] **FA-DL-02** 🟢 Chaturbate/allgemeine URLs: `yt-dlp` + `ffmpeg`, Ausgabe `.mkv` mit Auto-Namen.
  - **Nachweis:** Test: `test_dl_cb_errors.py`, `test_dl_cb_fallback.py`

- [x] **FA-DL-03** 🟢 HLS: Master-Playlist wählt höchste Bandbreite; benutzerdefinierter Dateiname ist nur hier möglich.
  - **Nachweis:** Test: `verify_player_grid.py`

- [x] **FA-DL-04** 🟢 Download-Zielpfad wird validiert, kein hartkodierter Ausgabepfad.
  - **Nachweis:** Test: `verify_player_grid.py`; Quelle: PR-fix_download_target_validation, ARCH

- [x] **FA-DL-05** 🟢 Auto-Aufnahme mit „Behalten/Löschen“-Entscheidung.
  - **Nachweis:** Test: Dialog „Aufnahme behalten?“ ohne Test (T7); Quelle: CL (PR #37), `docs/archive/planning/plan_auto_record_keep_delete.md`

- [x] **FA-DL-06** 🟢 Aufnahmefehler werden sichtbar (Status/Fehleranzeige), nie als Erfolg.
  - **Nachweis:** Test: `verify_player_grid.py`

- [x] **FA-DL-07** 🟢 Download-Panel zeigt aktive Downloads und aktualisiert sich laufend.
  - **Status:** erfüllt (Schritt 4 abgeschlossen)
  - **Historischer Bildbeleg:** Das referenzierte Screenshot-Asset ist nicht im Repository enthalten; aktueller Nachweis bleibt der unten genannte Test.
  - **Quelle:** NUTZER
  - **Test:** `test_player_grid_multi_stream.py`, `verify_player_grid.py`

- [x] **FA-DL-08** 🟢 Pro Raum läuft höchstens **ein** Recorder (exakt einer, Mehrfachstarts werden abgefangen).
  - **Status:** erfüllt (Schritt 2 abgeschlossen)
  - **Historischer Bildbeleg:** Die referenzierten Task-Manager-Screenshots sind nicht im Repository enthalten; aktueller Nachweis bleibt der unten genannte Test.
  - **Quelle:** NUTZER, FALT
  - **Test:** `verify_player_grid.py`

- [x] **FA-DL-09** 🟢 Beim Beenden der App enden alle Worker und ffmpeg-/yt-dlp-/`--run-recorder`-Prozesse über den ganzen Prozessbaum (`taskkill /T /F`); bei aktiven Aufnahmen wird vorher per Dialog gewarnt.
  - **Status:** erfüllt (Schritt 3 abgeschlossen)
  - **Historischer Bildbeleg:** Der referenzierte Task-Manager-Screenshot ist nicht im Repository enthalten; aktueller Nachweis bleibt der unten genannte Test.
  - **Quelle:** NUTZER, FALT
  - **Test:** `test_terminate_process_tree.py`

- [x] **FA-DL-10** 🟢 Downloadliste ist persistent; gelöschte Einträge kommen nach Neustart nicht zurück.
  - **Nachweis:** Test: pytest + Persistenz; Quelle: VM RC-11

- [x] **FA-DL-11** 🟢 Downloads laufen **unbegrenzt parallel**, keine künstliche Warteschlange (verbindliche Entscheidung Nutzer 08.10.). Das alte Code-Limit `MAX_CONCURRENT_DOWNLOADS = 3` und `_check_download_queue` sind per Kommentar deaktiviert.
  - **Nachweis:** Status: erfüllt (Schritt 5 abgeschlossen); Test: `verify_player_grid.py`, `test_player_download_mixin.py`; Quelle: NUTZER 08.10., BUG, PR-I5

- [x] **FA-DL-12** ⚪ Video kürzen (Trim) und Format konvertieren (CLI-Umfang)
  - **Nachweis:** CLI-Funktionen durch `test_video_trim.py` und `test_video_converter.py` belegt. Der manuelle UI-Trimmer ist separat unter [FA-DL-21](#fa-dl-21) erfasst; UI-Formatkonvertierung ist nicht Teil des aktuellen Umfangs.

- [x] **FA-DL-13** ⚪ DVR-Handoff (Clip-Puffer).
  - **Nachweis:** Status: implementiert, bewusst nicht eingehängt; Test: `dvr_handoff` getestet; Quelle: PR-I6, ARCH

- [x] **FA-DL-14** ⚪ Stille- und Freeze-Erkennung: erkannte Blöcke werden als JSON in `data/download_errors.log` geloggt. Der Abbruch der Aufnahme ist implementiert, aber **bewusst deaktiviert** (`silence_detection_enabled`/`freeze_detection_enabled` = False), weil die Auswertung nachträglich per Trim erfolgen soll.
  - **Nachweis:** Status: erfüllt (Logging); Abbruch absichtlich aus; Test: `test_silence_freeze_abort.py`; Quelle: PR-I8, Archiv `todo_runbook_erledigte_20260819.md` Punkte 15/20

- [x] **FA-DL-15** 🟢 Beim Schließen einer Aufnahme-Karte erscheint verbindlich die Abfrage **„Aufnahme behalten?“** mit den Schaltflächen **„Speichern“** (Datei bleibt erhalten) und **„Löschen“** (Videodatei `.mkv` und alle `.part*`-Segmente werden physisch von Datenträger gelöscht), außer „Aufnahme jetzt behalten“ wurde vorher gewählt.
  - **Nachweis:** Status: erfüllt (Schritt 1 abgeschlossen); Test: `verify_player_grid.py`; Quelle: NUTZER 08.10., TODO 26.09., RECENT 26.09., FALT

- [ ] **FA-DL-16** 🟡 Beim Schließen des Fensters mit aktiven Aufnahmen: Dialog „Aktive Aufnahmen“ mit „Alle behalten“, „Alle verwerfen“ und „Individuell entscheiden“; Fenster schließt nicht kommentarlos. Bereits explizit bestätigte Aufnahmen (`auto_keep_confirmed`) werden stillschweigend behalten. Fenster schließt per Soft-Close non-blocking.
  - **Nachweis:** Der asynchrone `page.run_task`-Close-Pfad einschließlich
    Dispatcher-Fehlerpfad ist automatisiert geprüft. Ein Duplicate-Close
    während der asynchronen Finalisierung einer bestätigten Aufnahme wird
    ignoriert; sechs fokussierte Regressionfälle belegen genau eine
    Finalisierung und einen Teardown. Der kanonische Headless-Lauf vom
    09.11.2026 bestand alle vier Checkpoints. Offen bleibt die reale
    Flet-/Fensterabnahme; siehe [Schritt 1](UMSETZUNGSPLAN.md#schritt-1).

- [x] **FA-DL-17** 🟢 Auto-Aufnahme nur für Live-/Streamquellen; direkte Mediendateien werden nicht erneut aufgenommen (expliziter Download bleibt möglich). Neue Live-Quellen werden direkt in den Downloadordner aufgenommen (Live-Cache-Modus **inaktiv**, bewusst im Code belassen). Die Zuordnung zwischen Playerkarte und aktivem Download-Job erfolgt über eine direkte In-Memory-$O(1)$-Verknüpfung (`entry["active_download_id"]` ↔ `job["entry_id"]`).
  - **Nachweis:** Status: erfüllt (15.10.2026, O(1)-Mapping & I/O-Drosselung implementiert); Test: `tests/player/test_stream_lifecycle.py`, `verify_player_grid.py`; Quelle: TODO „Offene Kleinigkeiten“, NUTZER 15.10.2026

- [x] **FA-DL-18** 🟢 Downloadpanel: Größe, Datenrate und Summen schließen `.part*`-Segmente laufender Aufnahmen ein; Geschwindigkeit per gleitendem Mittel geglättet; Status „Wartet“, „Läuft“, „Fertig“, „Gestoppt“, „Fehler“.
  - **Nachweis:** Test: `verify_player_grid.py`; Quelle: TODO/RECENT 26.09., FALT

- [x] **FA-DL-18b** 🟢 **Metadaten-Finalisierung bei Abschluss:** Beim Beenden oder Stoppen einer Aufnahme (auch beim Beenden der Anwendung) wird der Job finalisiert. Die exakte physikalische Dateigröße (`size_bytes`), die tatsächliche Video-Spieldauer (`duration_seconds`/`length`) sowie der End-Zeitstempel (`ended_at`) werden verbindlich in den `completed_downloads` und in der Historiendatei aktualisiert und gerendert.
  - **Nachweis:** Status: erfüllt (Schritt 3 abgeschlossen); Test: `test_terminate_process_tree.py`, `verify_player_grid.py`; Quelle: NUTZER 08.10.

- [x] **FA-DL-19** 🟢 Panel-Aktionen „Beendete leeren“ und „Aus Liste entfernen“ entfernen nur Listeneinträge, **nicht** die Dateien; der Behalten/Gelöscht-Status wird gespeichert. „Löschen“ im Abschlussdialog entfernt dagegen die gerade beendete Aufnahme.
  - **Nachweis:** Test: `verify_player_grid.py`; Quelle: TODO „Offene Kleinigkeiten“

- [x] **FA-DL-20** 🟢 `dl_cb.py` nutzt die bewährte Audiobasis `5d877f4` (getrennter Video-/Audio-Download, AAC-Muxing, Loudness-Normalisierung, Retry/Fallback). Die Grid-Audiowiedergabe ist davon unabhängig. **Live-Loudness-Messung:** Während der Stream-Aufnahme läuft die EBU R128 Loudnorm-Analyse parallel über einen leichtgewichtigen Audio-Null-Ausgang (`-f null -`) mit; beim Stream-Ende liegt das JSON-Messergebnis bereits vor, sodass der zeit- und CPU-intensive 1. Festplatten-Scan komplett entfällt und direkt (oder gar nicht bei $\ge -20$ LUFS) finalisiert werden kann.
  - **Nachweis:** Test: `test_dl_cb_*.py`; Quelle: TODO, RECENT 07.09., NUTZER 09.10.

- [x] **FA-DL-21** 🟢 **Video-Trim (CLI & Manueller UI-Dialog):** Verlustfreies Herausschneiden (`-c copy`) toter Sequenzen (Silence/Freeze-Events) oder benutzerdefinierter Schnittbereiche über die CLI sowie über den modalen Flet-Dialog `open_manual_trim_dialog()`. Der Dialog erlaubt die direkte Eingabe von Start- und Endpunkten sowie die Übernahme der aktuellen Abspielposition (`position_ms`) per Klick.
  - **Nachweis:** Status: erfüllt (CLI & UI-Dialog implementiert); Test: `test_video_trim.py`, `verify_player_grid.py`; Quelle: RB, NUTZER 09.10., NUTZER 16.10.

- [x] **FA-DL-22** 🟢 **Minimal-Logging & SSD-Schutz (Lösung B):** In `dl_cb.py` (`run_cmd_stream`) werden kontinuierliche FFmpeg-Fortschrittszeilen (`frame=`, `fps=`, `bitrate=`) gefiltert und nur noch alle 30 s ins Logfile geschrieben. Meilensteine, Verbindungsabbrüche und strukturierte Erkennungs-Events bleiben unberührt. Schont die SSD und reduziert Dateigrößen von ~50 MB auf wenige KB.
  - **Nachweis:** Status: erfüllt (16.10.2026, Lösung B aktiv); Test: `verify_player_grid.py`; Quelle: NUTZER 16.10.2026, `plan_2_push_and_logging.md`

- [x] **FA-DL-23** 🟢 **Download-Queue-Deaktivierung:** Gemäß Nutzerentscheidung (08.10.) werden verbliebene Queue-Reste (`MAX_CONCURRENT_DOWNLOADS`, `_check_download_queue`) in `player_download_mixin.py` per Kommentar deaktiviert, sodass alle Downloads ohne künstliches Limit sofort starten.
  - **Nachweis:** Status: erfüllt (Schritt 5 abgeschlossen); Test: `test_player_download_mixin.py`, `verify_player_grid.py`; Quelle: NUTZER 08.10., RECENT 26.09., Code

- [x] **FA-DL-24** 🟢 Quellen mit Host-Adapter laufen über den eigenen Extraktor `video_dl/` (HLS, sidx, `host_adapter`); Lautheitsnormalisierung läuft nur automatisch in `dl_cb.py::_apply_loudnorm()` (Messung, Normalisierung nur unter Schwelle −20 LUFS); das frühere Opt-in-Modul `audio_normalize.py` wurde am 18.08. entfernt (Nutzerentscheidung, doppelte Normalisierung; Archiv `alt/unused_src_20260818/runtime/`). Der Referer `https://chaturbate.com` wird nur für Chaturbate-Quellen gesetzt. (Hinweis: Der in alten Diagrammen erwähnte Fallback unter 1080p ist **überholt**, verbindlich gilt `FA-PL-12c`).
  - **Nachweis:** Status: erfüllt (ohne <1080p Fallback); Quelle: NUTZER 08.10., `project_diagrams.svg`

- [ ] **FA-DL-25** 🟡 Download-Panel nach Entwurf `player_grid_final.png`: Tabs in eigener Zeile unter der Kopfzeile, linksbündig, Underline am aktiven Tab; Spaltenköpfe in Großbuchstaben (ROOM/TYP/GELADEN/DATEI); Dateiname als blauer Chip; „Geladen“ grün; Status als grüne Pille mit Punkt. Tab „Aktiv“ hat bewusst 9 statt 4 Spalten (zusätzlich #, Status, Start, Dauer, Rate); „Behalten“ und „Gelöscht“ 4 Spalten. **Keine** „leer“-Platzhalter und **keine** zustandsabhängigen Kartenrahmen (Nutzerentscheidung 18.08.). Schriftgrößen des Entwurfs nicht übernommen (Maßstab unklar).
  - **Nachweis:** Am 2026-11-25 gegen den aktiven Code geprüft und nicht erfüllt: Tabs stehen in der Kopfzeile, die vorgesehene Tab-Zeile ist leer/verborgen, Leer-Platzhalter werden gerendert, die Aktivansicht weicht vom Neun-Spalten-Soll ab, die Statuspille fehlt und „Gelöscht“ ist verborgen. Die Referenzgrafik ist nicht im Repository; textliche Kriterien sind maßgeblich. Umsetzung und Flet-Abnahme siehe [Schritt 4](UMSETZUNGSPLAN.md#schritt-4). Historischer Archivnachweis allein genügt nicht.

- [ ] **FA-DL-26** 🟡 Audio/Video-Sync beim Muxen getrennter Video-/Audio-Streams in `hls_download.py` und `dl_cb.py`: Resampling mit `aresample` und `min_hard_comp=0.1`, passende Zeitstempelbehandlung und AAC.
  - **Nachweis:** Teilweise im aktuellen Code belegt: `src/runtime/hls_download.py` setzt bei separater Audioquelle `aresample=async=1000:min_hard_comp=0.100000:first_pts=0`, `-avoid_negative_ts make_zero` und AAC. In `src/runtime/dl_cb.py` wurde kein entsprechender `aresample`- oder `-avoid_negative_ts`-Pfad gefunden; die vorhandene Loudnorm-Nachbearbeitung ist kein Beleg für den getrennten yt-dlp-Mux. Archivnachweis und ungeprüfte Tests reichen daher nicht zum Abschließen. Den tatsächlichen Muxpfad und einen repräsentativen getrennten A/V-Test klären, siehe Umsetzungsplan.

- [x] **FA-DL-27** 🚫 ~~Keine Cookie-Unterstützung für Login-/altersgeprüfte Quellen (nur Chaturbate und YouTube im Einsatz; Nutzerentscheidung 18.07., YAGNI). Bei Bedarf `--cookies-from-browser`/`--cookies` in `dl_cb.py::_ytdlp_cmd()`. Keine Tooltip-Historie auf Playerkarten (verworfen 18.07.). Kein SQLite-Downloadspeicher (verworfen, Konvention „einziger State-Store“).~~
  - **Nachweis:** Status: verworfen/zurückgestellt; Quelle: Archiv `todo_runbook_erledigte_20260819.md` Punkte 8/10/13

- [ ] **FA-DL-28** 🟡 Auto-Aufnahme (Plan 10.07.): läuft nur für Live-/Stream-Quellen direkt ins eingestellte Download-Verzeichnis (kein Temp); keine Abschalt-Einstellung; **Warnung unter 5 GB freiem Speicher** (`LOW_DISK_SPACE_THRESHOLD_BYTES`), die Aufnahme startet trotzdem; **ohne Antwort (Absturz/App-Ende) wird die Datei behalten, nie stillschweigend gelöscht**; kein Dialog ohne vorhandene Datei; Dialog zeigt Dateiname und -größe. Der Record-Toggle-Button (F2) ist damit obsolet.
  - **Nachweis:** Automatisiert prüfen `tests\unit\test_recording_actions.py`, `tests\player\test_active_recording_close_regression.py` und `tests\verify_player_grid.py` die 5-GiB-Warnung ohne Startabbruch, fehlende Aufnahmedateien sowie Keep/Delete-Endzustände. Die sichtbare Flet-Abnahme bleibt offen.

## C. Roomcards (Web-UI und Flet-Dialog)

- [x] **FA-RC-01** 🟢 Web-UI ist Standard (Menü „Roomcards“, `--open-roomcards`); Flet-Dialog bleibt Fallback.
  - **Nachweis:** Test: `verify_web_ui.py`

- [x] **FA-RC-02** 🟢 Einbindung eingebettet (Callbacks) und standalone (`--roomcards-only`, Inbox/Heartbeat).
  - **Nachweis:** Test: `test_rcw3_handoff.py`; Quelle: RCW4 0.1

- [x] **FA-RC-03** 🟢 Einstellungen nur über `settings.py` (kein `localStorage`, keine neue Config-Datei).
  - **Nachweis:** Test: `test_web_api.py`; Quelle: RCW4 0.2

- [x] **FA-RC-04** 🟢 Vier Tabs: Alle, Aktivität („Derzeit abgespielt“), Favoriten live, Favoriten offline.
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: RCW4 1

- [x] **FA-RC-05** 🟢 Favoriten: Toggle, Filter, Offline-Lookup; Stern/Karte/Tab ändern sich sichtbar und bleiben nach Neustart.
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: RCW4 2, VM RC-06

- [x] **FA-RC-06** 🟢 Feed-Overrides `room_url`/`playback_source`/`download_source` werden berücksichtigt.
  - **Nachweis:** Test: `test_browser.py`; Quelle: RCW4 3

- [x] **FA-RC-07** 🟢 Vollständiger Auto-Refresh der Datenliste (30 s), Filteränderung wirkt sofort.
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: RCW4 4, VM RC-05

- [x] **FA-RC-08** 🟢 30 vordefinierte Tag-Chips mit An/Aus-Zustand; Auswahl entspricht dem Request. (Die Tag-**Pills auf der Playerkarte** sind verworfen, FA-PL-12a.)
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: RCW4 5, VM RC-03

- [x] **FA-RC-09** 🟢 Extra-Tags: Parsing mit Deduplikation.
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: RCW4 6

- [x] **FA-RC-10** 🟢 Filtermodus AND (Schnittmenge) / OR (Vereinigung); AND ≤ OR.
  - **Nachweis:** Test: API + Playwright; Quelle: VM RC-01

- [x] **FA-RC-11** 🟢 Mehrere Tags nacheinander: ältere Antworten überschreiben keine neueren.
  - **Nachweis:** Test: Playwright mit Verzögerung; Quelle: VM RC-02

- [x] **FA-RC-12** 🟢 Stichwortsuche in Beschreibung/Betreff und Benutzername; Tagsuche getrennt.
  - **Nachweis:** Test: API + Playwright; Quelle: VM RC-04

- [x] **FA-RC-13** 🟢 Ähnliche Rooms.
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: RCW4 7

- [x] **FA-RC-14** 🟢 Download-Verzeichnis: in der Roomcards-Web-UI **bewusst nicht** wählbar (Entscheidung, RB 07.09.); der Ordner wird über das Downloads-Menü der Haupt-App und den gemeinsamen Settings-Store konfiguriert. Der API-Endpunkt `/api/download-dir` bleibt für Standalone-Nutzung.
  - **Nachweis:** Status: erfüllt im Sinne der Entscheidung; Test: `test_web_api.py`; Quelle: RB „Feature-Lücken Web-UI“, RCW4 8

- [x] **FA-RC-15** 🟢 Room-Link öffnen mit Statusrückmeldung.
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: RCW4 9

- [x] **FA-RC-16** 🟢 Hover-Preview (MJPEG), kein Laden vor Hover, höchstens ein Streamer gleichzeitig.
  - **Nachweis:** Test: `test_rcw3_preview.py`, `test_rcw4_web_api_preview.py` (Test mit `404 oder 400`, T4); Quelle: RCW4 10, VM RC-08

- [x] **FA-RC-17** 🟢 Play auf freien Room führt bis zu sichtbarer Playerkarte; Reservierung wird bei Fehlschlag freigegeben.
  - **Nachweis:** Test: API + Integration; Quelle: VM RC-09, RC-10

- [x] **FA-RC-18** 🟢 **Fenstergröße der Web-UI & Debounce:** Die Fenstergröße der Web-UI wird gespeichert; der Client sendet debounced (300 ms) und unterdrückt Werte unter 800×600 (P5 behoben).
  - **Nachweis:** Status: erfüllt (Schritt 6 abgeschlossen); Test: `verify_player_grid.py`, `verify_web_ui.py`; Quelle: RCW4 11, Archiv, NUTZER

- [x] **FA-RC-19** 🟢 Fehler und Leertreffer: „letzter Stand wird angezeigt“.
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: RCW4 12

- [x] **FA-RC-20** 🟢 Deutsche Fehlermeldungen in `web_api.py`.
  - **Nachweis:** Test: `test_web_api.py`; Quelle: RCW4 13

- [x] **FA-RC-21** 🟢 **Beschreibung/Subject HTML-Bereinigung:** Beschreibung und `subject` zeigen kein rohes HTML/`href`; `subject` und `topic` werden serverseitig via `strip_html()` bereinigt (P6 behoben).
  - **Nachweis:** Status: erfüllt (Schritt 6 abgeschlossen); Test: Playwright (`verify_web_ui.py`), `test_rcw4_web_api_preview.py`; Quelle: VM RC-07, NUTZER, FALT

- [x] **FA-RC-22** 🟢 API-Limits: max. 90 Rooms je Seite, ein Hashtag an die API; Rest clientseitig.
  - **Nachweis:** Test: `test_roomlist_contract.py`, `verify_live_contract.py`

- [x] **FA-RC-23** 🟢 **Privates Browserfenster als Standard:** Die Roomcards-Web-UI wird standardmäßig (`private=True`) in einem privaten/Inkognito-Fenster des Standardbrowsers (Brave `--incognito`, Edge `--inprivate`, Chrome `--incognito`, Firefox `-private-window`) geöffnet.
  - **Nachweis:** Status: erfüllt (`web_server.py`, `web_launcher.py`, `player_render_mixin.py` standardmäßig `private=True`); Test: `tests/test_web_api.py`; Quelle: Nutzer, README, Code

- [x] **FA-RC-24** 🟢 Roomcards-Prozess endet mit der App, Port wird frei.
  - **Nachweis:** Test: `test_web_subprocess.py`

- [x] **FA-RC-25** 🟢 **„Aktiv“-Markierung in der Web-UI ereignisbasiert:** Startet ein Stream im Player, wird der Raum als aktiv mit `app_pid` in `data/.active_players.json` geschrieben; wird die Karte geschlossen (`remove_source`), wird er sofort entfernt. Geschrieben wird nur bei Start/Ende, nicht im Sekundentakt (1-s-Heartbeat `touch_main_app_heartbeat` in `_download_refresh_loop` entfernt). Die Web-API prüft via `psutil.pid_exists(app_pid)` und liefert bei Crash eine leere Liste; Aktivitäts-Tab und Suche beziehen ihren Zustand aus dieser Datenquelle.
  - **Nachweis:** Status: erfüllt (Schritt 11 abgeschlossen); Test: `tests/roomcards/test_active_players_event_sync.py`, `tests/verify_player_grid.py`, `tests/verify_web_ui.py`; Quelle: NUTZER 08.10.
  - **Abgrenzung:** FA-RC-25 deckt die ereignisbasierte Datenquelle und den Crashschutz ab. Die sichtbare Reaktionszeit nach Player-Start/-Ende ist separat in [FA-RC-38](#fa-rc-38) erfasst und browserseitig verifiziert.

- [x] **FA-RC-26** 🟢 Tab „Derzeit abgespielt“ zeigt unabhängig von Filtern und Tags alle aktuell im Player aktiven Räume (Platzhalter, wenn nicht im Feed); Play auf einen bereits laufenden Room zeigt „Läuft bereits“, öffnet keinen zweiten Player.
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: RECENT 26.09., MANUAL_TEST 5

- [x] **FA-RC-27** 🟢 **HTML-Bereinigung für Tags und Subjects:** Rohe HTML-Tags (`<a href="/tag/foo/">`) und Links in Subjects/Topics werden serverseitig über `strip_html()` und `clean_tag()` (`roomlist_client.py`) vollständig als sicherer Klartext aufbereitet.
  - **Nachweis:** Status: erfüllt (P6 behoben in Schritt 6); Test: Playwright (`verify_web_ui.py`), `test_rcw4_web_api_preview.py`; Quelle: RECENT 26./28.09., FALT

- [x] **FA-RC-28** 🟢 Hover-Vorschau (Web-UI und Flet) funktioniert für **alle** aktiven Roomcards, nicht nur Favoriten; `src` wird erst bei mouseenter gesetzt (mit Verzögerung/Debounce gegen ffmpeg-Stürme bei schnellen Mausbewegungen) und bei mouseleave entfernt (Verbindung sofort schließen, Thumbnail wiederherstellen); `app.run(threaded=True)`, damit offene MJPEG-Verbindungen die Seite nicht blockieren.
  - **Nachweis:** Test: `test_rcw3_preview.py`; Quelle: RECENT 26./28.09., RB, FALT, Commit 4554f35

- [x] **FA-RC-29** 🟢 Tab-Wechsel nutzt nach erfolgreichem „Alle“-Abruf die lokale Roomlist (kein erneuter Timeout je Klick). Roomcards bleibt auf den Chaturbate-Feed beschränkt.
  - **Nachweis:** Test: `verify_web_ui.py`; Quelle: TODO 07.09.

- [x] **FA-RC-30** ⚪ **Historische Layoutreferenz, durch spätere Roomcards-Änderungen abgelöst:** Der Entwurf vom 18.08. beschrieb eine Werkzeugleiste mit „Ansicht“/„Einstellungen“, Suche/Tags und Tabs wie „Downloads & Live“. Die aktuelle UI verwendet eine kompakte Suchzeile sowie die Tabs „Alle“, „Im Grid“, „Favoriten Live“ und „Favoriten offline“; die Gestaltung ist kein aktueller Sollzustand und erzeugt keinen offenen Umsetzungspunkt. Gemeinsame Verhaltenskriterien bleiben in FA-RC-31/32 dokumentiert.
  - **Nachweis:** Historischer Umsetzungsnachweis laut Archiv: `aenderungen_custom_tabs.md`, `roomcards_aenderungen.md` (18.08.). Gegen die aktuelle Struktur in `src/roomcards/web/index.html` geprüft; die alte Anordnung ist sichtbar ersetzt. Nicht als aktuell erfülltes Layoutkriterium zählen.

- [x] **FA-RC-31** 🟢 **Dynamisches Chunk-Paging & Gesamtkontingent:** Auswahl im Dropdown „Anzeige“ definiert das Gesamtkontingent (`maxQuota`: 30, 60, 90, 180, 360, 0=alle). Seiten werden nicht blockierend geladen, sondern schrittweise beim Scrollen via `IntersectionObserver` angefordert (`page=1, 2, ...`). Das Backend berechnet `needed_pages` dynamisch (`(limit + MAX_LIMIT - 1) // MAX_LIMIT`) und liefert `has_more` präzise.
  - **Nachweis:** Status: erfüllt (Paket 7 abgeschlossen); Test: `tests/verify_player_grid.py`, `tests/verify_web_ui.py`; Quelle: Feedback 2026-10-15 (Screenshot 025543.png), P0 Reform

- [x] **FA-RC-32** 🟢 **Globale Plattform-Suche & Filter-Harmonisierung:** Keine lokale Vorfilterung (`filterRoomsLocally()` entfernt). Live-Suche und Tags werden mit 300ms Debounce global an das Backend / die API übermittelt; animierter Spinner `#search-spinner` zeigt Ladezustand; Qualitätsfilter strikt auf „Alle“ und „1080p+“; der Filter „Region/Ethnie“ sucht heuristisch in mehreren Textfeldern einschließlich Tags und ist **keine** Klassifikation eines kanonischen Ethnie-Datenfelds; Zuschauerzahl verbleibt exklusiv im Thumbnail-Badge (keine Dopplung in der Metazeile); 250ms Hover-Delay und Decoder-Freigabe via `preview.src = ''` und `load()` bei `mouseleave`.
  - **Nachweis:** Funktion automatisiert geprüft (Paket 7); die fachliche Benennung und Erwartung an Trefferpräzision bleiben offen. Test: `tests/verify_player_grid.py`, `tests/verify_web_ui.py`; Quelle: Feedback 2026-10-15, P0 Reform. Siehe auch [TODO](TODO.md).

## D. Tastenkürzel

- [x] **FA-TK-01** 🟢 Tastenkürzel Player (`player_grid.py:629-684`): **M** fokussierten/Hover-Player stumm/laut (mit `Umschalt+M` alle); **Leertaste** Pause/Abspielen des fokussierten/Hover-Players (mit `Umschalt+Leertaste` alle); **1–8** Spaltenanzahl; **F** / **F11** Vollbild; **Esc** Vollbild verlassen bzw. Dialog schließen; **D** Downloadpanel ein/aus; **R** Roomcards; **Strg+O** Datei öffnen; **Strg+L** URL laden; **Strg+W** aktiven/letzten Player schließen (inkl. P2-Schließlogik); **Strg+,** Einstellungen. Bei offenem Dialog wirkt nur Esc.
  - **Nachweis:** Shortcut-Ereignisse sind in `tests/ui/test_packet4_shortcuts_and_drag_drop.py` und `tests/verify_player_grid.py` abgedeckt; die vollständige plattformbezogene Tastatur-/Dialoginteraktion bleibt von der echten Fensterabnahme abhängig.

- [x] **FA-TK-02** 🟢 Tastenkürzel Roomcards-Web-UI (`app.js:857-893`): **/** oder **S** Stichwortfeld; **R** Liste neu laden; **1–4** Tabs (Alle, Aktivität, Favoriten live, Favoriten offline); **Esc** Eingabefeld verlassen bzw. Filter zurücksetzen; **Enter** Filter anwenden. Bei aktiver Eingabe in Textfeldern sind Tastenkürzel deaktiviert.
  - **Nachweis:** Status: erfüllt laut Code (Soll bestätigt); Quelle: Code, NUTZER 08.10.

- [x] **FA-TK-03** 🟢 **R-Shortcut einheitlich auf Web-UI:** **R** im Player öffnet die Standard-Web-UI (`open_roomcards_web`). Der veraltete Direktaufruf des Flet-Dialogs (`open_roomcards_dialog()`) wurde auf die moderne Web-UI umgestellt.
  - **Nachweis:** Status: erfüllt (Schritt 9 abgeschlossen); Test: `tests/player/test_keyboard_hover_controls.py`; Quelle: Code `player_grid.py`, Nutzer 08.10.

- [x] **FA-TK-04** 🟢 **Strg+W Schließ-Sicherheit:** Strg+W schließt das aktuell gehoverte Player-Fenster (oder das letzte Fenster, falls kein Hover aktiv ist) und nutzt denselben sicheren Schließ-Pfad (`remove_source(id)`) wie der Klick auf das X der Karte (inkl. Nachrücken, Schrumpfen und Abfrage „Aufnahme behalten? Speichern / Löschen“ bei laufender Aufnahme, siehe FA-PL-26).
  - **Nachweis:** Status: erfüllt (Schritt 9 abgeschlossen); Test: `tests/player/test_keyboard_hover_controls.py`; Quelle: NUTZER 08.10., Code

- [x] **FA-TK-05** 🟢 **Hover- vs. Global-Shortcuts für Ton und Playback:** **M** und **Leertaste** wirken vorrangig auf den Player unter dem Mauszeiger; wenn kein Player gehovert ist, wirken sie auf alle Player. **Umschalt+M** (alle stumm/laut) und **Umschalt+Leertaste** (alle Pause/Abspielen) wirken immer global.
  - **Nachweis:** Status: erfüllt (Schritt 9 abgeschlossen); Test: `tests/player/test_keyboard_hover_controls.py`; Quelle: NUTZER 08.10.

## E. Querschnitt und Qualität

- [x] **FA-QS-01** 🟢 Alle sichtbaren Texte deutsch.
  - **Status:** erfüllt

- [x] **FA-QS-02** 🟢 Persistenz nur über `settings.py` (`.app_settings.json`); neue Schlüssel in `DEFAULT_APP_SETTINGS` **und** `normalize_app_settings()`.
  - **Nachweis:** Test: `test_settings_session_restore.py`

- [ ] **FA-QS-03** 🟡 Pfade über `app_path()`/`resource_path()`; läuft aus Quelle und aus `dist\PlayerGrid.exe`.
  - **Nachweis:** Quellpfade sind durch automatisierte Tests abgedeckt. Der gebaute `PlayerGrid.exe`-Pfad ist nicht auf DIST2 verifiziert; daher keine vollständige Erfüllungsmarkierung.

- [x] **FA-QS-04** 🟢 Child-Prozesse über `build_main_entry_command()`.
  - **Nachweis:** Test: `verify_player_grid.py`

- [x] **FA-QS-05** 🟢 UI-Handler blockieren den Flet-Hauptthread nie (kein ungeschütztes `.wait()`, `time.sleep()`, Netzwerk- oder Prozess-Warten im Handler; langsame Arbeit läuft async oder im Hintergrund-Thread).
  - **Nachweis:** Status: erfüllt (Schritt 12 Teil 1 abgeschlossen); Test: `tests/ui/test_nonblocking_ui_handlers.py`; Quelle: ARCH, Archiv `todo_runbook_details_archive_20260718.md`, NUTZER 08.10.

- [x] **FA-QS-06** 🟢 Windows-Verpackung bündelt `ffmpeg` und `yt-dlp` sowie Web-Assets und Laufzeit-Bibliotheken (`flask`, `curl_cffi`).
  - **Nachweis:** Status: erfüllt (Schritt 12 Teil 2 abgeschlossen: `PlayerGrid.spec` und `build_player_exe.ps1` gehärtet); Test: `tests/runtime/test_bundled_tools.py`, `tests/verify_player_grid.py` (DIST2-Selftest); Quelle: README, ARCH, NUTZER 08.10.

- [x] **FA-QS-07** 🟢 Flet 0.85/0.86 kompatibel (`>=0.85,<0.87`).
  - **Nachweis:** Test: `check_flet_api.py`; Quelle: CLAUDE.md

- [x] **FA-QS-08** 📌 Verifikation: Ton und echte Aufnahmeprozesse sind strukturell nur manuell prüfbar; der manuelle Ablauf steht in `MANUAL_TEST_CHECKLIST_20260819.md`. Ein grüner Testlauf gilt dafür nicht als Beweis. Bei UI-/Prozessänderungen ist eine manuelle Gegenprobe im echten Fenster (Karten, Task-Manager-Prozesszahl) nötig.
  - **Nachweis:** Status: gilt dauerhaft; Test: manuell; Quelle: RB „Bekannte Testgrenzen“, FALT

- [ ] **FA-QS-09** 🔴 Release-Reihenfolge: DIST2/DIST2B (Clean-Windows-Validierung) kommt **immer zuletzt**, nach allen Feature-Lanes; Kriterien: EXE startet ohne Installation, Roomcards durchsuchbar, Live-Stream in den Player, Download aus gepackter App, gebündeltes Tool funktioniert, Player-Handoff funktioniert.
  - **Status:** offen (extern/manuell)
  - **Quelle:** RB, TODO
  - **Test:** `--run-dist2-selftest`

- [x] **FA-QS-10** 📌 Produktentscheidungen: Player bleibt in Flet; Roomcards als separate Web-UI erlaubt; Vorschau bildbasiert (JPEG/MJPEG, kein Video-Container in den Cards); der Flet-Roomcards-Dialog wird erst abgelöst, wenn die Web-UI feature-vollständig ist (bis dahin Fallback). `dvr_handoff.py` bleibt Reserve.
  - **Nachweis:** Status: gilt; Quelle: RB „Feste Produktentscheidungen“, DVR_HANDOFF

- [x] **FA-QS-11** 📌 Testqualität: Jeder Bugfix hat einen reproduzierenden Red-Test vor dem Fix (Red-before-Green). Assertions prüfen konkrete Soll-Werte, keine Tautologien (z. B. `x is True or x == False`).
  - **Nachweis:** Status: gilt; Quelle: FALT, REVIEW_PROMPT_STRICT, globale Regeln

- [x] **FA-QS-12** 📌 Die Headless-Suite (`tests/run_headless_checks.ps1`: pytest, Flet-API, PlayerGrid-Verifier, Web-UI-Playwright) muss vor jedem Release vollständig grün sein; `ALL HEADLESS CHECKS PASS` gilt nur für lokale automatisierte Abdeckung.
  - **Nachweis:** Status: gilt; Test: `tests/last_headless_run.log`; Quelle: FALT, ARCH

## Hinweise zur Pflege

- [ ] Zeilen mit Status „erfüllt (abgeleitet)“ oder „laut Doku“ gegen Code und Test prüfen und auf „geprüft <Datum>“ setzen.
- [ ] Zeilen mit Test `fehlt` in den [Umsetzungsplan](UMSETZUNGSPLAN.md#schritt-8) übernehmen.
- [ ] Dashboard-Zahlen nach größeren Änderungen aktualisieren.
