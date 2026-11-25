# Funktionale Anforderungen PlayerGrid

> **Ziel-Spezifikation:** Beschreibt, wie die App funktionieren soll. Haken setzen = Anforderung erfüllt und nachgewiesen.
> Der Weg dorthin steht in [UMSETZUNGSPLAN.md](UMSETZUNGSPLAN.md).

**Stand:** 2026-10-08

## Dashboard

| Kennzahl | Anzahl |
| -------- | -----: |
| 🟢 Erfüllt | 69 |
| 🔴🟡 Offen / teilweise | 27 |
| 📌 Dauerregeln | 4 |
| ⚪ Reserve / zurückgestellt | 2 |
| 🚫 Verworfen | 3 |
| **Gesamt** | **105** |

**Umsetzungsgrad (erfüllt von erfüllt + offen): 72 %**

| Bereich | Erfüllt | Offen | Sonstige |
| ------- | ------: | ----: | -------: |
| [A. Player und Grid](#a-player-und-grid) | 18 | 9 | 2 |
| [B. Download und Aufnahme](#b-download-und-aufnahme) | 18 | 8 | 3 |
| [C. Roomcards (Web-UI und Flet-Dialog)](#c-roomcards-web-ui-und-flet-dialog) | 26 | 4 | 0 |
| [D. Tastenkürzel](#d-tastenkürzel) | 2 | 3 | 0 |
| [E. Querschnitt und Qualität](#e-querschnitt-und-qualität) | 5 | 3 | 4 |

**Legende:** 🟢 erfüllt · 🟡 teilweise / Test oder Gegenprobe fehlt · 🔴 offen · 📌 Dauerregel · ⚪ Reserve · 🚫 verworfen

## Inhalt

- [Offene Arbeit auf einen Blick](#offene-arbeit-auf-einen-blick)
- [Offene Entscheidungen](#offene-entscheidungen)
- [A. Player und Grid](#a-player-und-grid)
- [B. Download und Aufnahme](#b-download-und-aufnahme)
- [C. Roomcards (Web-UI und Flet-Dialog)](#c-roomcards-web-ui-und-flet-dialog)
- [D. Tastenkürzel](#d-tastenkürzel)
- [E. Querschnitt und Qualität](#e-querschnitt-und-qualität)
- [Hinweise zur Pflege](#hinweise-zur-pflege)

## Hinweise zur Lesart

- **Quelle:** woher die Anforderung stammt. „abgeleitet“ = nur aus README/Architektur-Doku, vom Nutzer zu bestätigen. `NUTZER 08.10.` hat Vorrang vor älteren Dokumenten.
- **Status:** übernimmt den Stand der Doku, außer wo „geprüft 08.10.“ steht. Ein Haken ist kein Testbeweis.
- **Test:** vorhandene Testdatei als Hinweis; `fehlt` = noch kein Test.
- IDs: `FA-<Bereich>-<Nr>`, nie wiederverwenden. Neue Funktion zuerst hier eintragen, dann implementieren und testen.

### Quellenkürzel

| Kürzel | Datei |
| ------ | ----- |
| RCW4 | `docs/archive/rcw4_prompts/INDEX.md` |
| VM | `docs/archive/VERIFICATION_MATRIX.md` (RC-01 … RC-11) |
| PR-x | `docs/archive/pr_plans/PR_PLAN_<x>_*.md` |
| README / ARCH / CL | `README.md` / `src/CLAUDE.md`, `CLAUDE.md` / `CHANGELOG.md` |
| RB | `docs/active/TODO_COPILOT_RUNBOOK.md`, `docs/active/TODO.md` |
| RECENT | `docs/active/RECENT_CHANGES.md` |
| BUG / FALT | frühere Fehlerübersicht bzw. Anforderungsliste, hier konsolidiert |
| NUTZER | Meldung/Entscheidung des Nutzers (Sitzung 08.10.2026) |

## Offene Arbeit auf einen Blick

- [ ] [FA-PL-04](#fa-pl-04) → [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)
- [ ] [FA-PL-05](#fa-pl-05) → [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)
- [ ] [FA-PL-06](#fa-pl-06) → [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)
- [ ] [FA-PL-12b](#fa-pl-12b)
- [ ] [FA-PL-12c](#fa-pl-12c)
- [ ] [FA-PL-17](#fa-pl-17) → [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)
- [ ] [FA-PL-24](#fa-pl-24)
- [ ] [FA-PL-26](#fa-pl-26) → [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)
- [ ] [FA-PL-25](#fa-pl-25)
- [ ] [FA-DL-07](#fa-dl-07) → [Schritt 4](UMSETZUNGSPLAN.md#schritt-4)
- [ ] [FA-DL-08](#fa-dl-08) → [Schritt 2](UMSETZUNGSPLAN.md#schritt-2)
- [ ] [FA-DL-09](#fa-dl-09) → [Schritt 3](UMSETZUNGSPLAN.md#schritt-3)
- [ ] [FA-DL-11](#fa-dl-11) → [Schritt 5](UMSETZUNGSPLAN.md#schritt-5)
- [ ] [FA-DL-12](#fa-dl-12)
- [ ] [FA-DL-15](#fa-dl-15) → [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)
- [ ] [FA-DL-18b](#fa-dl-18b) → [Schritt 3](UMSETZUNGSPLAN.md#schritt-3)
- [ ] [FA-DL-23](#fa-dl-23) → [Schritt 5](UMSETZUNGSPLAN.md#schritt-5)
- [ ] [FA-RC-18](#fa-rc-18) → [Schritt 6](UMSETZUNGSPLAN.md#schritt-6)
- [ ] [FA-RC-21](#fa-rc-21) → [Schritt 6](UMSETZUNGSPLAN.md#schritt-6)
- [ ] [FA-RC-25](#fa-rc-25)
- [ ] [FA-RC-27](#fa-rc-27) → [Schritt 6](UMSETZUNGSPLAN.md#schritt-6)
- [ ] [FA-TK-03](#fa-tk-03)
- [ ] [FA-TK-04](#fa-tk-04)
- [ ] [FA-TK-05](#fa-tk-05)
- [ ] [FA-QS-05](#fa-qs-05)
- [ ] [FA-QS-06](#fa-qs-06)
- [ ] [FA-QS-09](#fa-qs-09) → [Schritt 8](UMSETZUNGSPLAN.md#schritt-8)

## Offene Entscheidungen

**Entschieden & verbindlich (Stand 08.10.):**
- **Karten-Entfernung (FA-PL-04, FA-PL-26):** Sequentielles Nachrücken (Links-Shift) aller nachfolgenden Karten und dynamische Grid-Verkleinerung (`target_slots = max(1, current - 1)`). Das alte Konzept „letzten Slot in Lücke tauschen“ ist **überholt**.
- **Aufnahme behalten/löschen (FA-DL-15, FA-PL-26):** Einheitlicher Dialog mit den Schaltflächen **„Speichern“** (Datei bleibt im Zielordner) und **„Löschen“** (physikalische Löschung der `.mkv` und aller `.part*`-Segmente von Datenträger).
- **Lautstärkeregelung (FA-PL-13):** Sofortige synchrone Wirkung auf `video.volume`/`video.muted`. Das asynchrone Audio-Fading aus alten Archiv-Dokumenten ist **überholt**.
- **Auflösungs-Beschränkung (FA-PL-12c, FA-DL-24):** Strikt nur **2K (1440p)** oder **1080p**. Ein Fallback auf Auflösungen unter 1080p ist **überholt**; bei Nichtverfügbarkeit scheitert der Download/Start mit deutscher Meldung.
- **Download-Parallelität (FA-DL-11, FA-DL-23):** Unbegrenzte parallele Downloads. Künstliche Beschränkung (`MAX_CONCURRENT_DOWNLOADS = 3`) und Warteschlangen-Restcode werden deaktiviert/entfernt.
- **Tastenkürzel (FA-TK-01–FA-TK-05):** `Strg+O` (Datei), `Strg+L` (URL), `R` (Roomcards-Web-UI), `M` / `Leertaste` auf Hover-Player (mit `Umschalt` global).

**Noch in Prüfung / Klärung:**
- [ ] [FA-PL-12b](#fa-pl-12b): Gegenprobe im Dateisystem / Videoinspektion: Erzeugen stille ffmpeg-Kurzabbrüche Lücken in fertigen Aufnahmen? Danach Entscheidung über Reconnect-Badge.
- [ ] [FA-PL-24](#fa-pl-24): Timeout-Schwellenwert (Sekunden ohne Datenzuwachs), bis „Stream unterbrochen“ gemeldet wird.

## A. Player und Grid

- [x] <a id="fa-pl-01"></a>**FA-PL-01** 🟢 Mehrere Streams gleichzeitig in einem Grid abspielen (1–8 Spalten, Stepper −/+).
  - **Status:** erfüllt (abgeleitet)
  - **Quelle:** README, ARCH
  - **Test:** `verify_player_grid.py`, `test_player_grid_multi_stream.py`

- [x] <a id="fa-pl-02"></a>**FA-PL-02** 🟢 Quellen hinzufügen: URL, Datei, mehrere Quellen (eine pro Zeile), Chaturbate-Room-URL. Normalisierung über `to_media_src()`.
  - **Status:** erfüllt
  - **Quelle:** ARCH, PR-E3
  - **Test:** `test_pick_local_files.py`, `verify_player_grid.py`

- [x] <a id="fa-pl-03"></a>**FA-PL-03** 🟢 Playback-Auflösung: Room-URL wird in eine abspielbare Stream-URL umgewandelt (`room_playback.py`).
  - **Status:** erfüllt
  - **Quelle:** ARCH
  - **Test:** `verify_player_grid.py`

- [ ] <a id="fa-pl-04"></a>**FA-PL-04** 🟡 **Karten-Entfernung & Grid-Schrumpfung:** Beim Schließen eines Players rücken alle nachfolgenden Karten sequentiell nach links auf (Links-Shift); das Grid schrumpft (`target_slots = max(1, current - 1)`). Alle übrigen Karten behalten ihre Identität, Quelle und Abspielposition. (Hinweis: Das alte Konzept „letzten Slot in die Lücke tauschen“ ist überholt).
  - **Status:** teilweise: Fehler P2 gemeldet
  - **Beleg:** Screenshots [Grid vor dem Schließen](../img/20261008_grid_6_geladen_5_sichtbar.png), [Grid nach Schließen](../img/20261008_grid_nach_schliessen_a.png) (3 gleiche Videos)
  - **Quelle:** NUTZER 08.10., ARCH, VM
  - **Test:** `verify_player_grid.py:5213-5275`
  - **Plan:** [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)

- [ ] <a id="fa-pl-05"></a>**FA-PL-05** 🔴 Nach dem Schließen zeigt jede verbleibende Karte exakt ihre zugewiesene Quelle; keine Duplikate, keine vertauschten/falschen Streams.
  - **Status:** offen (P2)
  - **Beleg:** Screenshots [Gleicher Stream in 3 Playern](../img/20261008_grid_gleicher_stream_downloadpanel.png), [Grid nach Schließen (b)](../img/20261008_grid_nach_schliessen_b.png)
  - **Quelle:** NUTZER
  - **Test:** fehlt
  - **Plan:** [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)

- [ ] <a id="fa-pl-06"></a>**FA-PL-06** 🔴 Neue Streams lassen sich nach dem Schließen von Slots nahtlos weiter hinzufügen und laden.
  - **Status:** offen (P2/P3)
  - **Quelle:** NUTZER
  - **Test:** fehlt
  - **Plan:** [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)

- [x] <a id="fa-pl-07"></a>**FA-PL-07** 🟢 Pro Karte: Stumm, Pause/Abspielen, Wiedergabegeschwindigkeit, Zu Live springen, Slot maximieren, Vollbild (F11), erweiterte Steuerung, weitere Aktionen. Das native Flet-Overlay ist aus (`show_controls=False`); Hover blendet nur die eigenen Controls ein.
  - **Status:** erfüllt (abgeleitet)
  - **Quelle:** UI-Tooltips in `player_render_mixin.py`, FALT
  - **Test:** teilweise, `show_controls` und Shortcuts ohne Test (T7)

- [x] <a id="fa-pl-08"></a>**FA-PL-08** 🟢 Lautstärke: UI-Ereignis → Wert → `Video(volume, muted)` → Icon; Mute wirkt wirklich.
  - **Status:** erfüllt laut Doku
  - **Quelle:** VM, CL (G2)
  - **Test:** `test_media_state.py`, `verify_player_grid.py`

- [x] <a id="fa-pl-09"></a>**FA-PL-09** 🟢 Sitzung wiederherstellen (Quellen und Layout nach Neustart).
  - **Status:** erfüllt laut Doku
  - **Quelle:** PR-I1
  - **Test:** `test_settings_session_restore.py`

- [x] <a id="fa-pl-10"></a>**FA-PL-10** 🟢 Fenstergröße und Layout reagieren auf Änderungen (`page.on_resize`).
  - **Status:** erfüllt (abgeleitet)
  - **Quelle:** ARCH
  - **Test:** `verify_player_grid.py`

- [x] <a id="fa-pl-11"></a>**FA-PL-11** 🚫 ~~Hover-Thumbnail auf der Playerkarte.~~
  - **Status:** verworfen (bewusst, 08.10.); Hover-Vorschau gibt es nur in den Roomcards
  - **Quelle:** BUG
  - **Test:** –

- [x] <a id="fa-pl-12a"></a>**FA-PL-12a** 🚫 ~~Tag-Pills auf der Playerkarte (und Tag-Pills als Web-UI-Soll in FALT).~~
  - **Status:** verworfen (Entscheidung 08.10.); FALT-Eintrag ist damit überholt
  - **Quelle:** BUG, NUTZER
  - **Test:** –

- [ ] <a id="fa-pl-12b"></a>**FA-PL-12b** 🟡 Reconnect-Anzeige auf der Playerkarte. Ein Overlay „Verbindung verloren. Reconnect n/3“ existiert (`player_state_mixin.py:928-1053`); ein dauerhaftes Badge nicht. Logs vom 08.10. zeigen 49–63 stille ffmpeg-Kurzabbrüche je Aufnahme ohne Segmentwechsel.
  - **Status:** Entscheidung 08.10.: erst prüfen, ob in fertigen Aufnahmen Lücken entstehen; danach Badge ja/nein
  - **Quelle:** BUG
  - **Test:** –

- [ ] <a id="fa-pl-12c"></a>**FA-PL-12c** 🟡 Auflösung: nur 2K (2560×1440) oder 1080p (1920×1080) (Entscheidung 08.10.; bei Nichtverfügbarkeit scheitert der Download mit Meldung, **kein** „Min1080p“-Fallback). Ist-Stand: (1) Downloads, `dl_cb.py:262-266`: 1440, 1080, dann Fallback `height>=1080` (weicht ab, zu entfernen). (2) Wiedergabe: Einstellung `min_stream_height` (Standard 1080, `settings.py:73`, Dialog `player_dialogs_mixin.py:659`) filtert HLS-Varianten. (3) Web-UI: **nicht vorab prüfbar**, weil die Roomlist-Antwort keine Auflösung enthält; sie steht erst in der Master-Playlist. **Entscheidung 08.10.: Prüfung erst nach dem Klick auf Play (und Download).** Ist die Auflösung nicht 1440p/1080p, erscheint eine deutsche Meldung in der Web-UI, der Player wird nicht gestartet.
  - **Status:** teilweise
  - **Quelle:** NUTZER, BUG
  - **Test:** `verify_player_grid.py:1727-1729` (testet den Fallback als Soll, bei Änderung anpassen), `test_ui_improvements.py`

- [x] <a id="fa-pl-12d"></a>**FA-PL-12d** 🟢 Retry der Videodauer für lokale/wachsende Dateien: höchstens 3 Versuche mit 1,5 s Pause, danach einmal ffprobe (`player_render_mixin.py:275-333`). Kein Dauerabfragen.
  - **Status:** erfüllt (geprüft 08.10.)
  - **Quelle:** BUG
  - **Test:** fehlt (T7)

- [x] <a id="fa-pl-13"></a>**FA-PL-13** 🟢 Streams starten **stumm** (neue Streams immer `muted=True`, unabhängig vom Setting; Mute betrifft nur die Player-Lautstärke, nie den Audio-Track der Aufnahme; Regression vom 18.08. behoben); Entstummen und Lautstärkeregler wirken **sofort synchron** (direkt auf `video.muted`/`video.volume`). (Hinweis: Das asynchrone Audio-Fading aus alten Archiv-Dokumenten ist verworfen/überholt).
  - **Status:** erfüllt (Soll bestätigt)
  - **Quelle:** RB/TODO 26.09., RECENT 26.09., NUTZER 08.10.
  - **Test:** `test_media_state.py`, manuell (Ton nie automatisch prüfbar)

- [x] <a id="fa-pl-14"></a>**FA-PL-14** 🟢 Chaturbate-Wiedergabe lädt Video und Audio **gemeinsam** über die Edge-HLS-Master-Playlist (`/get_edge_hls_url_ajax/`); die Master-Playlist mit separaten Audiospuren (`#EXT-X-MEDIA:TYPE=AUDIO`) bleibt erhalten.
  - **Status:** erfüllt laut Doku
  - **Quelle:** RECENT 26.09., FALT
  - **Test:** `verify_player_grid.py`

- [x] <a id="fa-pl-15"></a>**FA-PL-15** 🟢 Neue Streams starten automatisch (Autoplay per `video.play()`, kein Start im Pausenzustand).
  - **Status:** erfüllt laut Doku
  - **Quelle:** RECENT 28.09., FALT
  - **Test:** fehlt

- [x] <a id="fa-pl-16"></a>**FA-PL-16** 🟢 Unterer Videobalken: Fortschritt, vergangene Zeit, Gesamtdauer, Endzeit; Play/Pause-Icon (▶ / ❚❚) folgt dem Zustand. Dateiname/Username steht nur in der oberen Leiste.
  - **Status:** erfüllt laut Doku
  - **Quelle:** RECENT 28.09.
  - **Test:** fehlt (T7)

- [ ] <a id="fa-pl-17"></a>**FA-PL-17** 🟡 Beim Nachrücken im Grid starten verbleibende Player **nicht** neu und springen nicht auf Position 0 (eindeutiger Karten-Key `player-card-<id>`).
  - **Status:** teilweise: P2 gemeldet
  - **Quelle:** RB/TODO 26.09., RECENT 26.09.
  - **Test:** `verify_player_grid.py:5213-5275`
  - **Plan:** [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)

- [x] <a id="fa-pl-18"></a>**FA-PL-18** 🟢 Wachsende Aufnahmedatei: Die Karte verbindet sich beim Start einer Live-Aufnahme automatisch mit dem lokalen Segment (`.part1.mkv`) und spielt ab dem ersten empfangenen Byte; kein zyklisches Neuladen der Playlist.
  - **Status:** erfüllt laut Doku
  - **Quelle:** RECENT 26.09., FALT
  - **Test:** fehlt

- [x] <a id="fa-pl-19"></a>**FA-PL-19** 🟢 Favorit direkt auf der Playerkarte markieren/entfernen (nur HTTP-Rooms mit Room-Namen; für lokale Dateien und HLS-URLs ohne Namen kein Button). Persistenz `roomcard_favorites`.
  - **Status:** erfüllt
  - **Quelle:** RB, TODO
  - **Test:** `verify_player_grid.py`

- [x] <a id="fa-pl-20"></a>**FA-PL-20** 🟢 Playback-only-Anbieter (Pornhub, phncdn, xHamster): Link wird über `yt-dlp -g` aufgelöst (erst `--impersonate chrome`, dann normal); Chrome-User-Agent und Referer gehen an `flet_video`; **kein Download-Knopf, keine Auto-Aufnahme**.
  - **Status:** erfüllt
  - **Quelle:** RECENT 21.09.
  - **Test:** `verify_player_grid.py`

- [x] <a id="fa-pl-21"></a>**FA-PL-21** 🟢 xHamster-Live-URLs (`xhamsterlive.com/<name>`, lokalisierte Subdomains) werden erkannt und zur aktuellen HLS-Master-Playlist aufgelöst; Wiedergabe und Aufnahme über die vorhandenen HLS-/ffmpeg-Pfade. Keine xHamster-Roomcards (Roomcards bleibt Chaturbate).
  - **Status:** erfüllt
  - **Quelle:** TODO 07.09., RECENT 07.09.
  - **Test:** `test_xhamster_live.py`

- [x] <a id="fa-pl-22"></a>**FA-PL-22** 🟢 Menü **Datei**: nur lokale Datei-Aktionen („Datei öffnen“, „Dateipfad eingeben“, „Dateiverlauf“) und Player-Steuerung. Menü **Aufnahmen**: Stream/URL-Aktionen („URL eingeben“, „URL-Verlauf“, „Mehrere Quellen“, „Letzte Aufnahme öffnen“, „Letzte 5 Aufnahmen laden“). URL- und Dateiverlauf sind getrennte Dialoge, deren Einträge direkt als Karten klickbar sind (Dateigröße, Datum, Status, Domain), ohne Auswahl-Checkboxen. Im `…`-Menü der Karte keine doppelten Einträge zu direkten Buttons (Stumm, Aufnahme jetzt behalten).
  - **Status:** erfüllt laut Doku
  - **Quelle:** TODO 26.09., RECENT 26.09., FALT
  - **Test:** fehlt (T7)

- [x] <a id="fa-pl-23"></a>**FA-PL-23** 🟢 Medientyp-Zustand `video`/`image`/`none`: Bild- und Pausenintervalle werden als Gaps protokolliert; bei `image` ist der Video-Control ausgeblendet. Nur explizite Adapter-Signale zählen (kein Bildmodus bei pausiertem Tab oder unverändertem Bild).
  - **Status:** erfüllt
  - **Quelle:** RECENT 21.09., TODO
  - **Test:** `test_media_state.py`

- [ ] <a id="fa-pl-24"></a>**FA-PL-24** 🔴 Stream hält im Player an (Entscheidung Nutzer 08.10., bewusst einfach): (1) Erkennung: es kommen keine Daten mehr an, d. h. die Aufnahmedatei wächst nicht mehr. (2) Danach ein Neustartversuch oder die Meldung „Stream unterbrochen“. (3) Abfrage an den Nutzer, was passieren soll. (4) Wird der Stream geschlossen, geht die Rückmeldung an die Web-UI (Raum nicht mehr aktiv, siehe FA-RC-25). Kein dauerndes Abfragen des Streamstatus über das Netz. Ist-Stand: Abfrage alle 60 s je nicht spielender Karte (`_refresh_entry_stream_statuses`, `PLAYER_STREAM_STATUS_RECHECK_SECONDS`), bis zu 3 Reconnects ohne Rückfrage.
  - **Status:** entschieden (Ablauf), Schwellenwert in Umsetzung zu definieren
  - **Quelle:** NUTZER 08.10.
  - **Test:** fehlt

- [ ] <a id="fa-pl-26"></a>**FA-PL-26** 🔴 **Player schließen (X) & Abschlussabfrage:** Die Karte verschwindet vollständig aus dem Grid, nachfolgende Karten rücken nach links auf und das Grid schrumpft. Bei laufender oder beendeter Aufnahme erscheint verbindlich die Abfrage **„Aufnahme behalten?“** mit den Schaltflächen **„Speichern“** und **„Löschen“**. Klick auf **„Löschen“** entfernt die `.mkv`-Videodatei und alle `.part*`-Segmente physisch von Datenträger. **„Speichern“** belässt die Datei im Downloadverzeichnis.
  - **Status:** entschieden & verbindlich (P2)
  - **Quelle:** NUTZER 08.10.
  - **Test:** fehlt
  - **Plan:** [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)

- [ ] <a id="fa-pl-25"></a>**FA-PL-25** 🟡 Lautstärke: Master-Regler für alle Player plus Regler je Player; effektive Lautstärke = Player × Master; Slider wirkt erst beim Loslassen (`on_change_end`). Master-Regler im Code vorhanden (`player_grid.py:332`, `_set_master_volume`). Presets (50/75/100 %) und Persistenz waren geplant, Stand ungeprüft.
  - **Status:** Master erfüllt; Presets/Persistenz ungeprüft
  - **Quelle:** Archiv `plan_refined_roadmap.md` Task 0-2
  - **Test:** `test_media_state.py`

## B. Download und Aufnahme

- [x] <a id="fa-dl-01"></a>**FA-DL-01** 🟢 Download über Dialog; Quelle wird über `download_strategy.py` klassifiziert (Chaturbate-Room, HLS-Master/-Media, HTTP-Medium, lokale Datei).
  - **Status:** erfüllt
  - **Quelle:** ARCH
  - **Test:** `verify_player_grid.py`, `test_player_download_mixin.py`

- [x] <a id="fa-dl-02"></a>**FA-DL-02** 🟢 Chaturbate/allgemeine URLs: `yt-dlp` + `ffmpeg`, Ausgabe `.mkv` mit Auto-Namen.
  - **Status:** erfüllt
  - **Quelle:** ARCH
  - **Test:** `test_dl_cb_errors.py`, `test_dl_cb_fallback.py`

- [x] <a id="fa-dl-03"></a>**FA-DL-03** 🟢 HLS: Master-Playlist wählt höchste Bandbreite; benutzerdefinierter Dateiname ist nur hier möglich.
  - **Status:** erfüllt
  - **Quelle:** ARCH
  - **Test:** `verify_player_grid.py`

- [x] <a id="fa-dl-04"></a>**FA-DL-04** 🟢 Download-Zielpfad wird validiert, kein hartkodierter Ausgabepfad.
  - **Status:** erfüllt laut Doku
  - **Quelle:** PR-fix_download_target_validation, ARCH
  - **Test:** `verify_player_grid.py`

- [x] <a id="fa-dl-05"></a>**FA-DL-05** 🟢 Auto-Aufnahme mit „Behalten/Löschen“-Entscheidung.
  - **Status:** erfüllt laut Doku
  - **Quelle:** CL (PR #37), `docs/archive/planning/plan_auto_record_keep_delete.md`
  - **Test:** Dialog „Aufnahme behalten?“ ohne Test (T7)

- [x] <a id="fa-dl-06"></a>**FA-DL-06** 🟢 Aufnahmefehler werden sichtbar (Status/Fehleranzeige), nie als Erfolg.
  - **Status:** erfüllt laut Doku
  - **Quelle:** VM
  - **Test:** `verify_player_grid.py`

- [ ] <a id="fa-dl-07"></a>**FA-DL-07** 🔴 Download-Panel zeigt aktive Downloads und aktualisiert sich laufend.
  - **Status:** offen (P3)
  - **Beleg:** Screenshot [Downloadpanel steht](../img/20261008_grid_gleicher_stream_downloadpanel.png) (Statuszeile bleibt stehen)
  - **Quelle:** NUTZER
  - **Test:** `test_player_grid_multi_stream.py:93-114` mockt `refresh_downloads` (T2)
  - **Plan:** [Schritt 4](UMSETZUNGSPLAN.md#schritt-4)

- [ ] <a id="fa-dl-08"></a>**FA-DL-08** 🔴 Pro Raum läuft höchstens **ein** Recorder (exakt einer, Mehrfachstarts werden abgefangen).
  - **Status:** offen (P4)
  - **Beleg:** Screenshots [Task-Manager Python](../img/20261008_taskmanager_python_recorder.png) (12 Recorder für 6 Räume), [Task-Manager ffmpeg](../img/20261008_taskmanager_ffmpeg_vorschau_aufnahme.png)
  - **Quelle:** NUTZER (12 Recorder für 6 Räume), FALT
  - **Test:** fehlt
  - **Plan:** [Schritt 2](UMSETZUNGSPLAN.md#schritt-2)

- [ ] <a id="fa-dl-09"></a>**FA-DL-09** 🟡 Beim Beenden der App enden alle Worker und ffmpeg-/yt-dlp-/`--run-recorder`-Prozesse über den ganzen Prozessbaum (`taskkill /T /F`); bei aktiven Aufnahmen wird vorher per Dialog gewarnt.
  - **Status:** erfüllt, Test grün; reale Gegenprobe (Task-Manager) offen (P1)
  - **Beleg:** Screenshot [Task-Manager ffmpeg-Waisen](../img/20261008_taskmanager_ffmpeg_waisen_nach_schliessen.png) (7 Waisenprozesse, 45 MBit/s)
  - **Quelle:** NUTZER, FALT
  - **Test:** `test_terminate_process_tree.py`
  - **Plan:** [Schritt 3](UMSETZUNGSPLAN.md#schritt-3)

- [x] <a id="fa-dl-10"></a>**FA-DL-10** 🟢 Downloadliste ist persistent; gelöschte Einträge kommen nach Neustart nicht zurück.
  - **Status:** erfüllt laut Doku
  - **Quelle:** VM RC-11
  - **Test:** pytest + Persistenz

- [ ] <a id="fa-dl-11"></a>**FA-DL-11** 🔴 Downloads laufen **unbegrenzt parallel**, keine künstliche Warteschlange (verbindliche Entscheidung Nutzer 08.10.). Das alte Code-Limit `MAX_CONCURRENT_DOWNLOADS = 3` und `_check_download_queue` sind per Kommentar zu deaktivieren.
  - **Status:** offen: Code-Anpassung ausstehend (P7), siehe FA-DL-23
  - **Quelle:** NUTZER 08.10., BUG, PR-I5
  - **Test:** fehlt
  - **Plan:** [Schritt 5](UMSETZUNGSPLAN.md#schritt-5)

- [ ] <a id="fa-dl-12"></a>**FA-DL-12** 🔴 Video kürzen (Trim) und Format konvertieren.
  - **Status:** erfüllt; Integration in UI offen (RB)
  - **Quelle:** Tests
  - **Test:** `test_video_trim.py`, `test_video_converter.py`

- [x] <a id="fa-dl-13"></a>**FA-DL-13** ⚪ DVR-Handoff (Clip-Puffer).
  - **Status:** implementiert, bewusst nicht eingehängt
  - **Quelle:** PR-I6, ARCH
  - **Test:** `dvr_handoff` getestet

- [x] <a id="fa-dl-14"></a>**FA-DL-14** 🟢 Stille- und Freeze-Erkennung: erkannte Blöcke werden als JSON in `data/download_errors.log` geloggt. Der Abbruch der Aufnahme ist implementiert, aber **bewusst deaktiviert** (`silence_detection_enabled`/`freeze_detection_enabled` = False), weil die Auswertung nachträglich per Trim erfolgen soll.
  - **Status:** erfüllt (Logging); Abbruch absichtlich aus
  - **Quelle:** PR-I8, Archiv `todo_runbook_erledigte_20260819.md` Punkte 15/20
  - **Test:** `test_silence_freeze_abort.py`

- [ ] <a id="fa-dl-15"></a>**FA-DL-15** 🔴 Beim Schließen einer Aufnahme-Karte erscheint verbindlich die Abfrage **„Aufnahme behalten?“** mit den Schaltflächen **„Speichern“** (Datei bleibt erhalten) und **„Löschen“** (Videodatei `.mkv` und alle `.part*`-Segmente werden physisch von Datenträger gelöscht), außer „Aufnahme jetzt behalten“ wurde vorher gewählt.
  - **Status:** entschieden & verbindlich (P2)
  - **Quelle:** NUTZER 08.10., TODO 26.09., RECENT 26.09., FALT
  - **Test:** `verify_player_grid.py`; Dialog selbst ohne Test (T7)
  - **Plan:** [Schritt 1](UMSETZUNGSPLAN.md#schritt-1)

- [x] <a id="fa-dl-16"></a>**FA-DL-16** 🟢 Beim Schließen des Fensters mit aktiven Aufnahmen: Dialog „Aktive Aufnahmen“ mit „Alle behalten“ und „Einzeln entscheiden“; Fenster schließt nicht kommentarlos. „Aufnahme jetzt behalten“ lässt die Aufnahme **weiterlaufen**, danach kein Dialog mehr für diesen Eintrag.
  - **Status:** erfüllt laut Doku; manuell zu prüfen
  - **Quelle:** MANUAL_TEST 3/4
  - **Test:** `verify_player_grid.py`

- [x] <a id="fa-dl-17"></a>**FA-DL-17** 🟢 Auto-Aufnahme nur für Live-/Streamquellen; direkte Mediendateien werden nicht erneut aufgenommen (expliziter Download bleibt möglich). Neue Live-Quellen werden direkt in den Downloadordner aufgenommen (Live-Cache-Modus **inaktiv**, bewusst im Code belassen).
  - **Status:** erfüllt
  - **Quelle:** TODO „Offene Kleinigkeiten“
  - **Test:** `verify_player_grid.py`

- [x] <a id="fa-dl-18"></a>**FA-DL-18** 🟢 Downloadpanel: Größe, Datenrate und Summen schließen `.part*`-Segmente laufender Aufnahmen ein; Geschwindigkeit per gleitendem Mittel geglättet; Status „Wartet“, „Läuft“, „Fertig“, „Gestoppt“, „Fehler“.
  - **Status:** erfüllt laut Doku
  - **Quelle:** TODO/RECENT 26.09., FALT
  - **Test:** `verify_player_grid.py`

- [ ] <a id="fa-dl-18b"></a>**FA-DL-18b** 🔴 **Metadaten-Finalisierung bei Abschluss:** Beim Beenden oder Stoppen einer Aufnahme (auch beim Beenden der Anwendung) wird der Job finalisiert. Die exakte physikalische Dateigröße (`size_bytes`), die tatsächliche Video-Spieldauer (`duration_seconds`/`length`) sowie der End-Zeitstempel (`ended_at`) werden verbindlich in den `completed_downloads` und in der Historiendatei aktualisiert und gerendert.
  - **Status:** offen: Soll vorgegeben (Nutzer 08.10.), Umsetzung im Code prüfen
  - **Quelle:** NUTZER 08.10.
  - **Test:** `player_download_mixin.py`
  - **Plan:** [Schritt 3](UMSETZUNGSPLAN.md#schritt-3)

- [x] <a id="fa-dl-19"></a>**FA-DL-19** 🟢 Panel-Aktionen „Beendete leeren“ und „Aus Liste entfernen“ entfernen nur Listeneinträge, **nicht** die Dateien; der Behalten/Gelöscht-Status wird gespeichert. „Löschen“ im Abschlussdialog entfernt dagegen die gerade beendete Aufnahme.
  - **Status:** erfüllt
  - **Quelle:** TODO „Offene Kleinigkeiten“
  - **Test:** `verify_player_grid.py`

- [x] <a id="fa-dl-20"></a>**FA-DL-20** 🟢 `dl_cb.py` nutzt die bewährte Audiobasis `5d877f4` (getrennter Video-/Audio-Download, AAC-Muxing, Loudness-Normalisierung, Retry/Fallback). Die Grid-Audiowiedergabe ist davon unabhängig.
  - **Status:** erfüllt
  - **Quelle:** TODO, RECENT 07.09.
  - **Test:** `test_dl_cb_*.py`

- [x] <a id="fa-dl-21"></a>**FA-DL-21** 🟢 Video-Trim (CLI `python -m src.runtime.video_trim`): aus Silence/Freeze-Events tote Sequenzen verlustfrei (`-c copy`) entfernen; Schwellen 30 s Stille / 120 s Freeze; Überlappungen zusammenführen, Abschnitte < 1 s verwerfen; `--dry-run`; fehlende/leere Logdatei ohne Absturz; Ablauf: erst Download ohne Abbruch, danach Trim. Der Pfad zur Aufnahme muss im Event stehen (nie aus der URL raten).
  - **Status:** erfüllt (CLI); UI-Dialog später
  - **Quelle:** RB
  - **Test:** `test_video_trim.py`

- [x] <a id="fa-dl-22"></a>**FA-DL-22** ⚪ Download-Logs werden **nach dem EXE-Gate** auf kompakte Nutzermeldungen reduziert; Diagnosewerte bleiben in einem begrenzten Support-Log. Vorher nicht umsetzen.
  - **Status:** zurückgestellt (Nutzer)
  - **Quelle:** TODO
  - **Test:** –

- [ ] <a id="fa-dl-23"></a>**FA-DL-23** 🔴 **Download-Queue-Deaktivierung:** Gemäß Nutzerentscheidung (08.10.) werden verbliebene Queue-Reste (`MAX_CONCURRENT_DOWNLOADS`, `_check_download_queue`) in `player_download_mixin.py` per Kommentar deaktiviert, sodass alle Downloads ohne künstliches Limit sofort starten.
  - **Status:** entschieden (P7), zur Umsetzung in Schritt 5
  - **Quelle:** NUTZER 08.10., RECENT 26.09., Code
  - **Test:** fehlt
  - **Plan:** [Schritt 5](UMSETZUNGSPLAN.md#schritt-5)

- [x] <a id="fa-dl-24"></a>**FA-DL-24** 🟢 Quellen mit Host-Adapter laufen über den eigenen Extraktor `video_dl/` (HLS, sidx, `host_adapter`); Lautheitsnormalisierung läuft nur automatisch in `dl_cb.py::_apply_loudnorm()` (Messung, Normalisierung nur unter Schwelle −20 LUFS); das frühere Opt-in-Modul `audio_normalize.py` wurde am 18.08. entfernt (Nutzerentscheidung, doppelte Normalisierung; Archiv `alt/unused_src_20260818/runtime/`). Der Referer `https://chaturbate.com` wird nur für Chaturbate-Quellen gesetzt. (Hinweis: Der in alten Diagrammen erwähnte Fallback unter 1080p ist **überholt**, verbindlich gilt `FA-PL-12c`).
  - **Status:** erfüllt (ohne <1080p Fallback)
  - **Quelle:** NUTZER 08.10., `project_diagrams.svg`
  - **Test:** –

- [x] <a id="fa-dl-25"></a>**FA-DL-25** 🟢 Download-Panel nach Entwurf `player_grid_final.png`: Tabs in eigener Zeile unter der Kopfzeile, linksbündig, Underline am aktiven Tab; Spaltenköpfe in Großbuchstaben (ROOM/TYP/GELADEN/DATEI); Dateiname als blauer Chip; „Geladen“ grün; Status als grüne Pille mit Punkt. Tab „Aktiv“ hat bewusst 9 statt 4 Spalten (zusätzlich #, Status, Start, Dauer, Rate); „Behalten“ und „Gelöscht“ 4 Spalten. **Keine** „leer“-Platzhalter und **keine** zustandsabhängigen Kartenrahmen (Nutzerentscheidung 18.08.). Schriftgrößen des Entwurfs nicht übernommen (Maßstab unklar).
  - **Status:** erfüllt laut Archiv
  - **Quelle:** Archiv `aenderungen_custom_tabs.md`
  - **Test:** fehlt

- [x] <a id="fa-dl-26"></a>**FA-DL-26** 🟢 Audio/Video-Sync beim Muxen getrennter Video-/Audio-Streams in `hls_download.py` und `dl_cb.py`: `aresample=async=1:min_hard_comp=0.1`, `-avoid_negative_ts make_zero`, Audio als AAC.
  - **Status:** erfüllt laut Archiv
  - **Quelle:** Archiv `todo_runbook_erledigte_20260819.md` Punkt 9
  - **Test:** Tests nicht erneut geprüft

- [x] <a id="fa-dl-27"></a>**FA-DL-27** 🚫 ~~Keine Cookie-Unterstützung für Login-/altersgeprüfte Quellen (nur Chaturbate und YouTube im Einsatz; Nutzerentscheidung 18.07., YAGNI). Bei Bedarf `--cookies-from-browser`/`--cookies` in `dl_cb.py::_ytdlp_cmd()`. Keine Tooltip-Historie auf Playerkarten (verworfen 18.07.). Kein SQLite-Downloadspeicher (verworfen, Konvention „einziger State-Store“).~~
  - **Status:** verworfen/zurückgestellt
  - **Quelle:** Archiv `todo_runbook_erledigte_20260819.md` Punkte 8/10/13
  - **Test:** –

- [x] <a id="fa-dl-28"></a>**FA-DL-28** 🟢 Auto-Aufnahme (Plan 10.07.): läuft nur für Live-/Stream-Quellen direkt ins eingestellte Download-Verzeichnis (kein Temp); keine Abschalt-Einstellung; **Warnung unter 5 GB freiem Speicher** (`LOW_DISK_SPACE_THRESHOLD_BYTES`), die Aufnahme startet trotzdem; **ohne Antwort (Absturz/App-Ende) wird die Datei behalten, nie stillschweigend gelöscht**; kein Dialog ohne vorhandene Datei; Dialog zeigt Dateiname und -größe. Der Record-Toggle-Button (F2) ist damit obsolet.
  - **Status:** erfüllt laut Archiv (Warnung im Code vorhanden: `player_recording_mixin.py:414,461`)
  - **Quelle:** Archiv `plan_auto_record_keep_delete.md`
  - **Test:** Dialog ohne Test (T7)

## C. Roomcards (Web-UI und Flet-Dialog)

- [x] <a id="fa-rc-01"></a>**FA-RC-01** 🟢 Web-UI ist Standard (Menü „Roomcards“, `--open-roomcards`); Flet-Dialog bleibt Fallback.
  - **Status:** erfüllt
  - **Quelle:** ARCH
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-02"></a>**FA-RC-02** 🟢 Einbindung eingebettet (Callbacks) und standalone (`--roomcards-only`, Inbox/Heartbeat).
  - **Status:** erfüllt
  - **Quelle:** RCW4 0.1
  - **Test:** `test_rcw3_handoff.py`

- [x] <a id="fa-rc-03"></a>**FA-RC-03** 🟢 Einstellungen nur über `settings.py` (kein `localStorage`, keine neue Config-Datei).
  - **Status:** erfüllt
  - **Quelle:** RCW4 0.2
  - **Test:** `test_web_api.py`

- [x] <a id="fa-rc-04"></a>**FA-RC-04** 🟢 Vier Tabs: Alle, Aktivität („Derzeit abgespielt“), Favoriten live, Favoriten offline.
  - **Status:** erfüllt
  - **Quelle:** RCW4 1
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-05"></a>**FA-RC-05** 🟢 Favoriten: Toggle, Filter, Offline-Lookup; Stern/Karte/Tab ändern sich sichtbar und bleiben nach Neustart.
  - **Status:** erfüllt
  - **Quelle:** RCW4 2, VM RC-06
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-06"></a>**FA-RC-06** 🟢 Feed-Overrides `room_url`/`playback_source`/`download_source` werden berücksichtigt.
  - **Status:** erfüllt
  - **Quelle:** RCW4 3
  - **Test:** `test_browser.py`

- [x] <a id="fa-rc-07"></a>**FA-RC-07** 🟢 Vollständiger Auto-Refresh der Datenliste (30 s), Filteränderung wirkt sofort.
  - **Status:** erfüllt
  - **Quelle:** RCW4 4, VM RC-05
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-08"></a>**FA-RC-08** 🟢 30 vordefinierte Tag-Chips mit An/Aus-Zustand; Auswahl entspricht dem Request. (Die Tag-**Pills auf der Playerkarte** sind verworfen, FA-PL-12a.)
  - **Status:** erfüllt
  - **Quelle:** RCW4 5, VM RC-03
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-09"></a>**FA-RC-09** 🟢 Extra-Tags: Parsing mit Deduplikation.
  - **Status:** erfüllt
  - **Quelle:** RCW4 6
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-10"></a>**FA-RC-10** 🟢 Filtermodus AND (Schnittmenge) / OR (Vereinigung); AND ≤ OR.
  - **Status:** erfüllt
  - **Quelle:** VM RC-01
  - **Test:** API + Playwright

- [x] <a id="fa-rc-11"></a>**FA-RC-11** 🟢 Mehrere Tags nacheinander: ältere Antworten überschreiben keine neueren.
  - **Status:** erfüllt
  - **Quelle:** VM RC-02
  - **Test:** Playwright mit Verzögerung

- [x] <a id="fa-rc-12"></a>**FA-RC-12** 🟢 Stichwortsuche in Beschreibung/Betreff und Benutzername; Tagsuche getrennt.
  - **Status:** erfüllt
  - **Quelle:** VM RC-04
  - **Test:** API + Playwright

- [x] <a id="fa-rc-13"></a>**FA-RC-13** 🟢 Ähnliche Rooms.
  - **Status:** erfüllt
  - **Quelle:** RCW4 7
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-14"></a>**FA-RC-14** 🟢 Download-Verzeichnis: in der Roomcards-Web-UI **bewusst nicht** wählbar (Entscheidung, RB 07.09.); der Ordner wird über das Downloads-Menü der Haupt-App und den gemeinsamen Settings-Store konfiguriert. Der API-Endpunkt `/api/download-dir` bleibt für Standalone-Nutzung.
  - **Status:** erfüllt im Sinne der Entscheidung
  - **Quelle:** RB „Feature-Lücken Web-UI“, RCW4 8
  - **Test:** `test_web_api.py`

- [x] <a id="fa-rc-15"></a>**FA-RC-15** 🟢 Room-Link öffnen mit Statusrückmeldung.
  - **Status:** erfüllt
  - **Quelle:** RCW4 9
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-16"></a>**FA-RC-16** 🟢 Hover-Preview (MJPEG), kein Laden vor Hover, höchstens ein Streamer gleichzeitig.
  - **Status:** erfüllt
  - **Quelle:** RCW4 10, VM RC-08
  - **Test:** `test_rcw3_preview.py`, `test_rcw4_web_api_preview.py` (Test mit `404 oder 400`, T4)

- [x] <a id="fa-rc-17"></a>**FA-RC-17** 🟢 Play auf freien Room führt bis zu sichtbarer Playerkarte; Reservierung wird bei Fehlschlag freigegeben.
  - **Status:** erfüllt laut Doku
  - **Quelle:** VM RC-09, RC-10
  - **Test:** API + Integration

- [ ] <a id="fa-rc-18"></a>**FA-RC-18** 🟡 Fenstergröße der Web-UI wird gespeichert; Server lehnt Werte unter 800×600 mit 400 ab (so im Archiv vorgesehen). Der Client darf solche Werte daher nicht senden.
  - **Status:** teilweise: Client sendet ungültige Werte (P5)
  - **Beleg:** Screenshot [Web-UI: HTTP 400](../img/20261008_webui_window_size_400.png) (14× 400er Fehler in DevTools)
  - **Quelle:** RCW4 11, Archiv `todo_runbook_details_archive_20260718.md` Punkt 11, NUTZER
  - **Test:** `verify_player_grid.py` (Server-Seite), `verify_web_ui.py` (Negativfall fehlt)
  - **Plan:** [Schritt 6](UMSETZUNGSPLAN.md#schritt-6)

- [x] <a id="fa-rc-19"></a>**FA-RC-19** 🟢 Fehler und Leertreffer: „letzter Stand wird angezeigt“.
  - **Status:** erfüllt
  - **Quelle:** RCW4 12
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-20"></a>**FA-RC-20** 🟢 Deutsche Fehlermeldungen in `web_api.py`.
  - **Status:** erfüllt
  - **Quelle:** RCW4 13
  - **Test:** `test_web_api.py`

- [ ] <a id="fa-rc-21"></a>**FA-RC-21** 🟡 Beschreibung/`subject` zeigt kein rohes HTML/`href`; erlaubte Links sicher (FALT: `subject` wird serverseitig bereinigt).
  - **Status:** teilweise: `subject` wird nicht bereinigt (P6)
  - **Beleg:** Screenshot [Web-UI: Rohes HTML](../img/20261008_webui_window_size_400.png) (`<a href="/tag/asian/">` als sichtbarer Text)
  - **Quelle:** VM RC-07, NUTZER, FALT
  - **Test:** Playwright für Tags, nicht für `subject`
  - **Plan:** [Schritt 6](UMSETZUNGSPLAN.md#schritt-6)

- [x] <a id="fa-rc-22"></a>**FA-RC-22** 🟢 API-Limits: max. 90 Rooms je Seite, ein Hashtag an die API; Rest clientseitig.
  - **Status:** erfüllt
  - **Quelle:** ARCH
  - **Test:** `test_roomlist_contract.py`, `verify_live_contract.py`

- [x] <a id="fa-rc-23"></a>**FA-RC-23** 🟢 Privates Browserfenster optional (`--roomcards-private`).
  - **Status:** erfüllt
  - **Quelle:** README
  - **Test:** –

- [x] <a id="fa-rc-24"></a>**FA-RC-24** 🟢 Roomcards-Prozess endet mit der App, Port wird frei.
  - **Status:** erfüllt laut Doku
  - **Quelle:** VM
  - **Test:** `test_web_subprocess.py`

- [ ] <a id="fa-rc-25"></a>**FA-RC-25** 🔴 „Aktiv“-Markierung in der Web-UI ereignisbasiert (Entscheidung Nutzer 08.10.): Startet ein Stream im Player, wird der Raum als aktiv in die Datei geschrieben; wird die Karte **geschlossen**, wird er entfernt (Rückmeldung an die Web-UI). Geschrieben wird nur bei Start/Ende, nicht im Sekundentakt. Die Datei enthält die Prozess-ID der App; ist der Prozess tot (Absturz), gilt nichts mehr als aktiv. Ersetzt den 1-s-Heartbeat (`touch_main_app_heartbeat` in `_download_refresh_loop`). „Aktiv“ = Karte offen; ein angehaltener Stream bleibt aktiv, bis der Nutzer ihn schließt (Ablauf siehe FA-PL-24). Keine Roomlist- oder Zustandsabfragen als Ersatz. Ist-Stand: Heartbeat-Datei `.main_app_heartbeat` mit `active_player_keys` jede Sekunde; „aktiv“ = Karte mit Raumname im Grid, unabhängig davon, ob der Stream läuft.
  - **Status:** offen (Umbau, noch nicht geplant)
  - **Quelle:** NUTZER
  - **Test:** fehlt

- [x] <a id="fa-rc-26"></a>**FA-RC-26** 🟢 Tab „Derzeit abgespielt“ zeigt unabhängig von Filtern und Tags alle aktuell im Player aktiven Räume (Platzhalter, wenn nicht im Feed); Play auf einen bereits laufenden Room zeigt „Läuft bereits“, öffnet keinen zweiten Player.
  - **Status:** erfüllt laut Doku
  - **Quelle:** RECENT 26.09., MANUAL_TEST 5
  - **Test:** `verify_web_ui.py`

- [ ] <a id="fa-rc-27"></a>**FA-RC-27** 🔴 Rohe HTML-Tags (`<a href="/tag/foo/">`) werden über `clean_tag()` (Backend `roomlist_client.py` und Frontend) als Klartext-Tags dargestellt.
  - **Status:** erfüllt (für Tags); `subject` offen (P6)
  - **Quelle:** RECENT 26./28.09., FALT
  - **Test:** Playwright
  - **Plan:** [Schritt 6](UMSETZUNGSPLAN.md#schritt-6)

- [x] <a id="fa-rc-28"></a>**FA-RC-28** 🟢 Hover-Vorschau (Web-UI und Flet) funktioniert für **alle** aktiven Roomcards, nicht nur Favoriten; `src` wird erst bei mouseenter gesetzt (mit Verzögerung/Debounce gegen ffmpeg-Stürme bei schnellen Mausbewegungen) und bei mouseleave entfernt (Verbindung sofort schließen, Thumbnail wiederherstellen); `app.run(threaded=True)`, damit offene MJPEG-Verbindungen die Seite nicht blockieren.
  - **Status:** erfüllt
  - **Quelle:** RECENT 26./28.09., RB, FALT, Commit 4554f35
  - **Test:** `test_rcw3_preview.py`

- [x] <a id="fa-rc-29"></a>**FA-RC-29** 🟢 Tab-Wechsel nutzt nach erfolgreichem „Alle“-Abruf die lokale Roomlist (kein erneuter Timeout je Klick). Roomcards bleibt auf den Chaturbate-Feed beschränkt.
  - **Status:** erfüllt
  - **Quelle:** TODO 07.09.
  - **Test:** `verify_web_ui.py`

- [x] <a id="fa-rc-30"></a>**FA-RC-30** 🟢 Gestaltung Web-UI nach Entwurf `docs/reference/roomcards_design.png` (archiviert unter `docs/archive/`): Werkzeugleiste mit „Ansicht“/„Einstellungen“, beschriftete Auswahlfelder „Tag-Modus“/„Bild“/„Limit“, Status rechtsbündig, Suchzeile „Suche“/„Tags“, Tag-Chips als Pillen (aktiv blau), vier große Tabs („Downloads & Live“, „Favoriten offline“ u. a.); Karte mit LIVE-Kennzeichen oben links, Zuschauerzahl unten rechts im Bild, Metazeile „Zuschauer · Ort“, Stern als Überlagerung im Bild. Limit-Auswahl wird an die Anfrage gebunden. Größenwerte des Entwurfs wurden bewusst **nicht** übernommen (Maßstab unklar); das Raster ist fließend (`auto-fill, minmax(300px, 1fr)`).
  - **Status:** erfüllt laut Archiv
  - **Quelle:** Archiv `aenderungen_custom_tabs.md`, `roomcards_aenderungen.md` (18.08.)
  - **Test:** `verify_web_ui.py`; Test „Startseite und Assets werden ausgeliefert“

## D. Tastenkürzel

- [x] <a id="fa-tk-01"></a>**FA-TK-01** 🟢 Tastenkürzel Player (`player_grid.py:629-684`): **M** fokussierten/Hover-Player stumm/laut (mit `Umschalt+M` alle); **Leertaste** Pause/Abspielen des fokussierten/Hover-Players (mit `Umschalt+Leertaste` alle); **1–8** Spaltenanzahl; **F** / **F11** Vollbild; **Esc** Vollbild verlassen bzw. Dialog schließen; **D** Downloadpanel ein/aus; **R** Roomcards; **Strg+O** Datei öffnen; **Strg+L** URL laden; **Strg+W** aktiven/letzten Player schließen (inkl. P2-Schließlogik); **Strg+,** Einstellungen. Bei offenem Dialog wirkt nur Esc.
  - **Status:** erfüllt (Soll bestätigt)
  - **Quelle:** NUTZER 08.10., Code
  - **Test:** fehlt (T7)

- [x] <a id="fa-tk-02"></a>**FA-TK-02** 🟢 Tastenkürzel Roomcards-Web-UI (`app.js:857-893`): **/** oder **S** Stichwortfeld; **R** Liste neu laden; **1–4** Tabs (Alle, Aktivität, Favoriten live, Favoriten offline); **Esc** Eingabefeld verlassen bzw. Filter zurücksetzen; **Enter** Filter anwenden. Bei aktiver Eingabe in Textfeldern sind Tastenkürzel deaktiviert.
  - **Status:** erfüllt laut Code (Soll bestätigt)
  - **Quelle:** Code, NUTZER 08.10.
  - **Test:** fehlt

- [ ] <a id="fa-tk-03"></a>**FA-TK-03** 🔴 **R-Shortcut einheitlich auf Web-UI:** **R** im Player öffnet die Standard-Web-UI (`open_roomcards_web`). Der veraltete Direktaufruf des Flet-Dialogs (`open_roomcards_dialog()`) wird korrigiert.
  - **Status:** offen: R soll Web-UI öffnen
  - **Quelle:** Code `player_grid.py:275-280` vs. `:678`
  - **Test:** fehlt

- [ ] <a id="fa-tk-04"></a>**FA-TK-04** 🔴 **Strg+W Schließ-Sicherheit:** Strg+W nutzt denselben Schließ-Pfad wie der Klick auf das X der Karte (inkl. Nachrücken, Schrumpfen und Abfrage „Aufnahme behalten? Speichern / Löschen“ bei laufender Aufnahme, siehe FA-PL-26).
  - **Status:** offen (an Schließlogik P2 koppeln)
  - **Quelle:** NUTZER 08.10., Code
  - **Test:** fehlt

- [ ] <a id="fa-tk-05"></a>**FA-TK-05** 🔴 **Hover- vs. Global-Shortcuts für Ton und Playback:** **M** und **Leertaste** wirken vorrangig auf den Player unter dem Mauszeiger; wenn kein Player gehovert ist, wirken sie auf alle Player. **Umschalt+M** (alle stumm/laut) und **Umschalt+Leertaste** (alle Pause/Abspielen) wirken immer global.
  - **Status:** entschieden (08.10.), zur Umsetzung
  - **Quelle:** NUTZER 08.10.
  - **Test:** fehlt

## E. Querschnitt und Qualität

- [x] <a id="fa-qs-01"></a>**FA-QS-01** 🟢 Alle sichtbaren Texte deutsch.
  - **Status:** erfüllt (abgeleitet)
  - **Quelle:** ARCH
  - **Test:** –

- [x] <a id="fa-qs-02"></a>**FA-QS-02** 🟢 Persistenz nur über `settings.py` (`.app_settings.json`); neue Schlüssel in `DEFAULT_APP_SETTINGS` **und** `normalize_app_settings()`.
  - **Status:** erfüllt
  - **Quelle:** ARCH
  - **Test:** `test_settings_session_restore.py`

- [x] <a id="fa-qs-03"></a>**FA-QS-03** 🟢 Pfade über `app_path()`/`resource_path()`; läuft aus Quelle und aus `dist\PlayerGrid.exe`.
  - **Status:** erfüllt (abgeleitet)
  - **Quelle:** ARCH
  - **Test:** DIST2 offen (RB)

- [x] <a id="fa-qs-04"></a>**FA-QS-04** 🟢 Child-Prozesse über `build_main_entry_command()`.
  - **Status:** erfüllt
  - **Quelle:** ARCH
  - **Test:** `verify_player_grid.py`

- [ ] <a id="fa-qs-05"></a>**FA-QS-05** 🔴 UI-Handler blockieren den Flet-Hauptthread nie (kein `.wait()`, `time.sleep()`, Netzwerk- oder Prozess-Warten im Handler; langsame Arbeit läuft async oder im Hintergrund). Prüfung: Mustersuche nach blockierenden Aufrufen in Handlern; sie findet nur bekannte Muster und beweist kein „friert nie ein“. Archiv-Fund: Deadlock durch `threading.Event().wait(60)` in `_prompt_recording_keep_action`.
  - **Status:** offen: Test fehlt
  - **Quelle:** ARCH, Archiv `todo_runbook_details_archive_20260718.md`, NUTZER 08.10.
  - **Test:** fehlt

- [ ] <a id="fa-qs-06"></a>**FA-QS-06** 🔴 Windows-Verpackung bündelt `ffmpeg` und `yt-dlp`.
  - **Status:** erfüllt laut Doku, Selbsttest offen (DIST2/DIST2B)
  - **Quelle:** README, ARCH
  - **Test:** manuell

- [x] <a id="fa-qs-07"></a>**FA-QS-07** 🟢 Flet 0.85/0.86 kompatibel (`>=0.85,<0.87`).
  - **Status:** erfüllt
  - **Quelle:** CLAUDE.md
  - **Test:** `check_flet_api.py`

- [x] <a id="fa-qs-08"></a>**FA-QS-08** 📌 Verifikation: Ton und echte Aufnahmeprozesse sind strukturell nur manuell prüfbar; der manuelle Ablauf steht in `MANUAL_TEST_CHECKLIST_20260819.md`. Ein grüner Testlauf gilt dafür nicht als Beweis. Bei UI-/Prozessänderungen ist eine manuelle Gegenprobe im echten Fenster (Karten, Task-Manager-Prozesszahl) nötig.
  - **Status:** gilt dauerhaft
  - **Quelle:** RB „Bekannte Testgrenzen“, FALT
  - **Test:** manuell
  - **Plan:** [Schritt 8](UMSETZUNGSPLAN.md#schritt-8)

- [ ] <a id="fa-qs-09"></a>**FA-QS-09** 🔴 Release-Reihenfolge: DIST2/DIST2B (Clean-Windows-Validierung) kommt **immer zuletzt**, nach allen Feature-Lanes; Kriterien: EXE startet ohne Installation, Roomcards durchsuchbar, Live-Stream in den Player, Download aus gepackter App, gebündeltes Tool funktioniert, Player-Handoff funktioniert.
  - **Status:** offen (extern/manuell)
  - **Quelle:** RB, TODO
  - **Test:** `--run-dist2-selftest`
  - **Plan:** [Schritt 8](UMSETZUNGSPLAN.md#schritt-8)

- [x] <a id="fa-qs-10"></a>**FA-QS-10** 📌 Produktentscheidungen: Player bleibt in Flet; Roomcards als separate Web-UI erlaubt; Vorschau bildbasiert (JPEG/MJPEG, kein Video-Container in den Cards); der Flet-Roomcards-Dialog wird erst abgelöst, wenn die Web-UI feature-vollständig ist (bis dahin Fallback). `dvr_handoff.py` bleibt Reserve.
  - **Status:** gilt
  - **Quelle:** RB „Feste Produktentscheidungen“, DVR_HANDOFF
  - **Test:** –

- [x] <a id="fa-qs-11"></a>**FA-QS-11** 📌 Testqualität: Jeder Bugfix hat einen reproduzierenden Red-Test vor dem Fix (Red-before-Green). Assertions prüfen konkrete Soll-Werte, keine Tautologien (z. B. `x is True or x == False`).
  - **Status:** gilt
  - **Quelle:** FALT, REVIEW_PROMPT_STRICT, globale Regeln
  - **Test:** –
  - **Plan:** [Schritt 7](UMSETZUNGSPLAN.md#schritt-7)

- [x] <a id="fa-qs-12"></a>**FA-QS-12** 📌 Die Headless-Suite (`tests/run_headless_checks.ps1`: pytest, Flet-API, PlayerGrid-Verifier, Web-UI-Playwright) muss vor jedem Release vollständig grün sein; `ALL HEADLESS CHECKS PASS` gilt nur für lokale automatisierte Abdeckung.
  - **Status:** gilt
  - **Quelle:** FALT, ARCH
  - **Test:** `tests/last_headless_run.log`
  - **Plan:** [Schritt 8](UMSETZUNGSPLAN.md#schritt-8)

## Hinweise zur Pflege

- [ ] Zeilen mit Status „erfüllt (abgeleitet)“ oder „laut Doku“ gegen Code und Test prüfen und auf „geprüft <Datum>“ setzen.
- [ ] Zeilen mit Test `fehlt` in den [Umsetzungsplan](UMSETZUNGSPLAN.md#schritt-8) übernehmen.
- [ ] Dashboard-Zahlen nach größeren Änderungen aktualisieren.
