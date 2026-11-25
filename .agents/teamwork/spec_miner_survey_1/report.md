# Spezifikations- und Feature-Inventar: Bereich A & Bereich D

**Rolle:** Survey Spec Miner 1  
**Datum:** 2026-10-08  
**Quellen:** `docs/active/FUNKTIONALE_ANFORDERUNGEN.md`, `docs/active/UMSETZUNGSPLAN.md`, `ORIGINAL_REQUEST.md`, Quellcode in `src/ui/`, `src/player/`, `src/runtime/`.

---

## 1. Executive Summary

Im Rahmen des Teamwork-Surveys wurden alle funktionalen Anforderungen für die Bereiche **A (Player & Grid: FA-PL-01 bis FA-PL-27)** sowie **D (Tastenkürzel: FA-TK-01 bis FA-TK-05)** vollständig erfasst, gegen die verbindlichen Soll-Vorgaben aus `FUNKTIONALE_ANFORDERUNGEN.md` (Stand 08.10.2026) abgeglichen und mit der tatsächlichen Implementierung in `src/ui/`, `src/player/` und `src/runtime/` gemappt.

### Wesentliche Kernpunkte:
- **Bereich A (Player & Grid):** 28 erfasste Anforderungen (inkl. 2 bewusst verworfener Alt-Konzepte FA-PL-11 und FA-PL-12a). Die P2-Schließlogik mit sequentiellem Links-Shift (`target_slots = max(1, current - 1)`), strikte 2K/1080p-Auflösung ohne sub-1080p Fallback, synchrone Lautstärkeregelung mit proportionalem Master-Regler ($V_{\text{effective}} = \frac{V_{\text{player}} \cdot V_{\text{master}}}{100}$), sauberes Beenden bei Stream-Ende mit physikalischer Löschung (.mkv + .part*) und P10-Fortschrittsbalken sind im Code vorhanden.
- **Bereich D (Tastenkürzel):** 5 Anforderungen (FA-TK-01 bis FA-TK-05). Hover- vs. Global-Shortcuts für Ton (`M` / `Umschalt+M`) und Playback (`Leertaste` / `Umschalt+Leertaste`), `Strg+W` sicheres Schließen, `R` auf moderne Web-UI und `Strg+O` / `Strg+L` / `Strg+,` sind verdrahtet.
- **Gefundene Diskrepanzen / Gaps (Bugs im aktiven Code):**
  1. **Tastenkürzel `D` (Download-Panel):** In `src/player/player_grid.py:679` ruft Taste `D` `self._toggle_download_panel()` auf. Diese Methode existiert auf `PlayerGridFlet` nicht; in `src/ui/player_window_mixin.py:222` heißt sie `toggle_download_panel(self, _=None)` (ohne Unterstrich). Drücken von `D` im Live-Betrieb führt zu einem `AttributeError`.
  2. **Vollbild & Escape-Inkonsistenz:** In `src/player/player_grid.py:681` prüft `Escape` `getattr(self.page.window, "full_screen", False)`. In `src/ui/player_render_mixin.py:534-540` wird jedoch `window.fullscreen` (ohne Unterstrich) gesetzt und gelesen. In Flet 0.85/0.86 lautet die native Eigenschaft `full_screen` (mit Unterstrich).

---

## Features Discovered

| # | Category | Feature | Description | Inputs | Outputs | Error Behavior | Discovered Via |
|---|----------|---------|-------------|--------|---------|----------------|----------------|
| 1 | Bereich A | FA-PL-01: Multi-Stream Grid | 1–8 Spalten im Raster abspielen, Stepper −/+ und Ziffern 1–8 | Stepper-Klick, Keys 1–8, `set_cols(n)` | Grid-Neuberechnung, Spaltenanzeige, Status `"Layout: n Spalten"` | Clamped auf 1–8 (`max(1, cols-1)`, `min(8, cols+1)`) | Spec FA-PL-01, `player_window_mixin.py:229` |
| 2 | Bereich A | FA-PL-02: Quellen hinzufügen | Quellen hinzufügen via URL, Datei, Mehrfach-Eingabe, Room-URL mit Normalisierung `to_media_src()` | Text, Pfad, URLs, Multi-Line | Entries im Grid, Playback-Start, Historie | Fehlerhafte Quellen werden gezählt (`skipped`), Statusmeldung | Spec FA-PL-02, `player_sources_mixin.py:270` |
| 3 | Bereich A | FA-PL-03: Playback-Auflösung | Chaturbate Room-URL auflösen via Edge-HLS Master-Playlist oder yt-dlp | Room-URL (`https://chaturbate.com/room/`) | Abspielbare HLS-Stream-URL | `RuntimeError` wenn Tool fehlt oder Auflösung ungültig | Spec FA-PL-03, `room_playback.py:88` |
| 4 | Bereich A | FA-PL-04: Links-Shift & Grid-Schrumpfung | Beim Schließen einer Karte rücken alle nachfolgenden Karten sequentiell nach links auf; Grid schrumpft dynamisch | Klick auf Schließen-X, `Strg+W` | Karte entfernt, Slots rücken auf, `grid.controls` aktualisiert | Ungültige ID wird ignoriert (No-op) | Spec FA-PL-04, `player_sources_mixin.py:621` |
| 5 | Bereich A | FA-PL-05: Karten-Identität nach Schließen | Verbleibende Karten behalten exakt ihre Quelle und Identität; kein Tausch, keine Duplikate, kein Neustart | Schließen einer Zwischenkarte | Verbleibende Karten behalten Stream und Position (`player-card-<id>`) | Verhindert Widget-Neuzuordnung in Flet | Spec FA-PL-05, `player_render_mixin.py:1340` |
| 6 | Bereich A | FA-PL-06: Nahtloses Nachladen | Nach dem Schließen von Karten können sofort neue Quellen hinzugefügt werden | `add_sources()` nach Schließen | Neue Karte mit neuer inkrementeller ID angehängt | Duplikat-Erkennung blockiert bereits laufende Streams | Spec FA-PL-06, `player_sources_mixin.py:363` |
| 7 | Bereich A | FA-PL-07: Pro-Karten-Steuerung & Hover | Stumm, Play/Pause, Tempo (0.5x–2.0x), Zu Live, Fokus, Vollbild, Menü `...`. Hover blendet Overlays ein; natives Overlay aus (`show_controls=False`) | Maus-Hover, Button-Klicks | UI-Overlays sichtbar/unsichtbar, Video-Aktionen ausgeführt | Ungültiges Video ignoriert Steuerbefehle | Spec FA-PL-07, `player_render_mixin.py:975, 1270` |
| 8 | Bereich A | FA-PL-08: Lautstärkeregelung | UI-Event → Slider → `video.volume`/`video.muted` → Icon-Synchronisation | Slider-Drag, Mute-Klick | Lautstärke sofort geändert, Icon `VOLUME_UP`/`VOLUME_OFF` | 0% setzt automatisch `muted=True` | Spec FA-PL-08, `player_state_mixin.py:189` |
| 9 | Bereich A | FA-PL-09: Sauberer App-Start | Startet leer ohne störendes Wiederherstellungs-Popup alter Streams/Downloads | App-Start ohne CLI-Quellen | Leeres Grid, Status „Bereit“, persistente Fenstergröße erhalten | Keine Geister-Streams alter Sitzungen | Spec FA-PL-09, `player_grid.py:91` |
| 10 | Bereich A | FA-PL-10: Responsive Resize | Fenstergröße und Layout reagieren dynamisch auf Größenänderung (`on_resize`) | Fenster-Resize-Event | Neuberechnung von Kachelbreite und Grid-Höhe, Speicherung | Minimum-Dimensionen abgefangen | Spec FA-PL-10, `player_window_mixin.py:46` |
| 11 | Bereich A | FA-PL-11: 🚫 Hover-Thumbnail | Bewusst verworfen (08.10.). Hover-Vorschau nur in Roomcards | – | Keine Vorschau auf Playerkarte | – | Spec FA-PL-11 (verworfen) |
| 12 | Bereich A | FA-PL-12a: 🚫 Tag-Pills | Bewusst verworfen (08.10.) | – | Keine Tag-Pills auf Playerkarte | – | Spec FA-PL-12a (verworfen) |
| 13 | Bereich A | FA-PL-12b: Reconnect-Verhalten | Reconnect-Overlay („Verbindung verloren. Reconnect n/3 in 5s...“) bei Netzwerkunterbrechung; max 3 Versuche | Stream-Lag / Unterbrechung | Automatischer Reconnect-Versuch; bei Erfolg Weiterlauf | Nach 3 Fehlversuchen Abbruchmeldung | Spec FA-PL-12b, `player_state_mixin.py:1008` |
| 14 | Bereich A | FA-PL-12c: Strikte 2K/1080p Prüfung | Ausschließlich Streams in 2K (1440p) oder 1080p laden; kein sub-1080p Fallback | Stream-Start / Download-Start | Stream akzeptiert falls 1440p/1080p | `RuntimeError`: „Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt.“ | Spec FA-PL-12c, `room_playback.py:157`, `dl_cb.py:333` |
| 15 | Bereich A | FA-PL-12d: Duration-Retry | Videodauer bei lokalen/wachsenden Dateien max. 3x mit 1,5s Pause abfragen, danach ffprobe Fallback | Lokale Datei geladen | Spieldauer für Zeitanzeige und Slider ermittelt | Dauer 0 bleibt „00:00“ ohne Endlosschleife | Spec FA-PL-12d, `player_render_mixin.py:277` |
| 16 | Bereich A | FA-PL-13: Stumm-Start & Synchrone Regelung | Neue Streams starten immer stumm (`muted=True`); Regelung wirkt sofort synchron ohne asynchrones Fading | Neuer Stream geladen | `video.muted=True`, sofortige Wirkung bei Mute/Unmute | Mute betrifft nur Player, nie Aufnahme-Audio | Spec FA-PL-13, `player_sources_mixin.py:400` |
| 17 | Bereich A | FA-PL-14: Chaturbate Master Edge-HLS | Lädt Video und Audio synchron über `/get_edge_hls_url_ajax/`; `#EXT-X-MEDIA:TYPE=AUDIO` bleibt erhalten | Chaturbate Room-URL | Master-Playlist mit Audio-Track | Fallback auf yt-dlp URL-Probe | Spec FA-PL-14, `room_playback.py:88` |
| 18 | Bereich A | FA-PL-15: Autoplay neuer Streams | Neue Streams starten automatisch (`autoplay=True`), kein Pausenstart | Quelle ins Grid laden | Video beginnt direkt abzuspielen | Streamfehler zeigen Status-Overlay | Spec FA-PL-15, `player_render_mixin.py:974` |
| 19 | Bereich A | FA-PL-16: Unterer Videobalken | Zeitanzeige `MM:SS / MM:SS (Ende HH:MM)`, roter Fortschrittsbalken, Play/Pause-Icon | Positionsevents, Timer-Loop | Synchroner Zeitfortschritt; Dateiname nur oben | Unbekannte Dauer zeigt „LIVE“ | Spec FA-PL-16, `player_render_mixin.py:817` |
| 20 | Bereich A | FA-PL-17: Kein Neustart bei Shift | Verbleibende Player behalten ihren Status, springen nicht auf 0 und starten nicht neu | Entfernen anderer Karten | Beibehaltung aller Video-Instanzen und Zeitstempel | Kein Re-Mount der Flet Video Controls | Spec FA-PL-17, `player_sources_mixin.py:646` |
| 21 | Bereich A | FA-PL-18: Wachsende Aufnahmedatei | Automatische Kopplung mit lokalem Segment (`.part1.mkv`) ab erstem Byte ohne Playlist-Reload-Schleife | Aufnahme gestartet | Player schaltet auf lokale Datei um sobald Byte > 0 | Leere Datei verbleibt temporär im Netzstream | Spec FA-PL-18, `player_sources_mixin.py:180` |
| 22 | Bereich A | FA-PL-19: Favoriten-Stern auf Karte | Favoriten markieren/entfernen direkt auf der Karte (nur HTTP-Rooms mit Name). Persistenz `roomcard_favorites` | Klick auf Stern-Icon | Icon wechselt `STAR`/`STAR_BORDER`, Speicherung in Settings | Für lokale Dateien / HLS ohne Name nicht sichtbar | Spec FA-PL-19, `player_render_mixin.py:655` |
| 23 | Bereich A | FA-PL-20: Playback-only Anbieter | Pornhub, phncdn, xHamster über yt-dlp auflösen; Chrome-UA & Referer an flet_video; kein Download-Button, keine Auto-Aufnahme | URL dieser Anbieter | Video-Wiedergabe mit HTTP-Headern | Kein Download-Start möglich | Spec FA-PL-20, `room_playback.py:26`, `player_sources_mixin.py:472` |
| 24 | Bereich A | FA-PL-21: xHamster-Live URLs | xHamsterLive-URLs erkennen und zur HLS-Master-Playlist auflösen; Wiedergabe und Aufnahme möglich | `xhamsterlive.com/<name>` | Stream lädt im Player und kann aufgenommen werden | Fehlgeschlagene Auflösung meldet Fehler | Spec FA-PL-21, `room_playback.py:221` |
| 25 | Bereich A | FA-PL-22: Menüs Datei & Aufnahmen | Datei: nur lokale Dateiaktionen & Playersteuerung. Aufnahmen: URL-Aktionen & Verläufe als Klickkarten ohne Checkboxen | Menü-Klick | Getrennte Dialoge mit Karten (Größe, Datum, Domain) | Leere Historie meldet Hinweistext | Spec FA-PL-22, `player_render_mixin.py:1384`, `player_dialogs_mixin.py:150` |
| 26 | Bereich A | FA-PL-23: Medientyp-Zustand | `MediaStateTracker` für `video`/`image`/`none`; Gap-Logging; Video bei Bild ausgeblendet | Medientyp-Wechsel | Protokollierung von Pausen/Standbildern in JSON-Log | Unbekannter Medientyp normalisiert zu `none` | Spec FA-PL-23, `media_state.py:1` |
| 27 | Bereich A | FA-PL-24: Stream-Ende & Prozess-Exit | Zuverlässige Erkennung des Streamendes über `proc.poll()` / `#EXT-X-ENDLIST`; Dialog „Aufnahme behalten?“ | Prozess endet / Stream offline | Status „STREAM BEENDET“, Angebot Speichern/Löschen | Beendeter Recorder wird aufgeräumt | Spec FA-PL-24, `player_state_mixin.py:1041` |
| 28 | Bereich A | FA-PL-25: Master-Lautstärke | Proportionale Master-Skalierung ($V_{\text{eff}} = \frac{V_p \cdot V_m}{100}$); Master 0% mutet alle; Persistenz `master_volume` | Slider `master_volume_slider` | Lautstärke aller Player skaliert; individuelle Slider erhalten | Negative/ungültige Werte werden normalisiert | Spec FA-PL-25, `player_state_mixin.py:257`, `settings.py:714` |
| 29 | Bereich A | FA-PL-26: Schließen & Abschlussabfrage | Karte schließt; bei aktiver/beendeter Aufnahme Dialog „Aufnahme behalten?“ („Speichern“ / „Löschen“ mit physikalischer Löschung) | Schließen-X / `Strg+W` | Dialog öffnet; „Löschen“ löscht `.mkv` und alle `.part*` physisch | Nicht gefundene Datei wird sauber geloggt | Spec FA-PL-26, `player_recording_mixin.py:224, 310` |
| 30 | Bereich A | FA-PL-27: Fortschrittsbalken (P10) | Slider initial 0%; roter Balken (`RED_500`) wandert mit Spieldauer; Zeitanzeige `MM:SS / MM:SS (Ende HH:MM)` | Position / Spieldauer Updates | Reagiert auf Spulen (Seek) und Zeitanzeige | Seeking sperrt temporär Auto-Updates (Anti-Jitter) | Spec FA-PL-27, `player_render_mixin.py:797, 1211` |
| 31 | Bereich D | FA-TK-01: Player Tastenkürzel | Ziffern 1–8, F/F11 Vollbild, Esc, D Panel, R Web-UI, Strg+O, Strg+L, Strg+W, Strg+, | Tastatur-Events im Flet-Fenster | Entsprechende Aktion ausgeführt; Dialog blockt andere | Nur Esc wirkt bei offenem Dialog | Spec FA-TK-01, `player_grid.py:615` |
| 32 | Bereich D | FA-TK-02: Roomcards Web-UI Shortcuts | `/` oder `S` Suchfeld, `R` Reload, `1–4` Tabs, `Esc` Blur/Reset, `Enter` Filter | Tastatur-Events im Web-Browser | Suchfeld fokussiert, Tabs gewechselt, Filter angewendet | Deaktiviert während Eingabe in Textfeldern | Spec FA-TK-02, `app.js:872` |
| 33 | Bereich D | FA-TK-03: R-Shortcut Web-UI | Taste `R` im Player öffnet die Standard-Web-UI (`open_roomcards_web`) | Taste `R` | Web-UI Browserfenster startet/fokussiert | Belegter Port startet auf nächstem Port | Spec FA-TK-03, `player_grid.py:676` |
| 34 | Bereich D | FA-TK-04: Strg+W Schließ-Sicherheit | `Strg+W` schließt gehoverten (oder letzten) Player über den sicheren Pfad `remove_source()` | `Strg+W` | Karte schließt, Links-Shift, Speichern/Löschen-Dialog | Wenn keine Karten geladen: No-op | Spec FA-TK-04, `player_grid.py:640` |
| 35 | Bereich D | FA-TK-05: Hover vs. Global Ton/Playback | `M` / `Leertaste` steuern Hover-Player (ohne Hover alle); `Umschalt+M` / `Umschalt+Leertaste` steuern immer alle | `M`, `Shift+M`, `Space`, `Shift+Space` | Einzelplayer oder alle Player stumm/laut bzw. Pause/Play | Keine Karten: No-op | Spec FA-TK-05, `player_grid.py:660` |

---

## Edge Cases

| # | Feature | Input | Observed Behavior |
|---|---------|-------|-------------------|
| 1 | FA-TK-04 (Strg+W) | `Strg+W` gedrückt, während keine Player im Grid geladen sind | `if self.entries:` fängt den Fall ab; keine Aktion, kein Fehler, stabiler Zustand. |
| 2 | FA-TK-01 (Shortcuts) | Beliebige Taste gedrückt, während ein Modal-Dialog aktiv ist (`_active_dialog`) | Alle Shortcuts sind gesperrt, außer `ESCAPE`, welcher den Dialog via `_close_dialog()` schließt. |
| 3 | FA-PL-26 (Schließen) | Karte schließen, wenn Aufnahme zuvor mit „Aufnahme jetzt behalten“ markiert wurde | Dialog „Aufnahme behalten?“ wird unterdrückt; Aufnahme wird stillschweigend finalisiert (`auto_keep_confirmed`). |
| 4 | FA-PL-25 (Master-Vol) | Master-Lautstärkeregler auf 0 % gezogen | Alle Player werden sofort stummgeschaltet (`video.muted = True`, `video.volume = 0.0`). Individuelle Reglerstände der Karten bleiben im State erhalten. |
| 5 | FA-PL-25 (Master-Vol) | Master-Lautstärkeregler von 0 % wieder aufgedreht (z. B. 80 %) | Alle Player kehren zu ihrer skalierten Lautstärke zurück ($V_p \cdot 80 / 100$), ohne überschrieben zu werden. |
| 6 | FA-PL-25 (Settings) | `master_volume` in Settings auf ungültigen String `"abc"` oder `None` gesetzt | `normalize_app_settings()` fällt robust auf den Standardwert `100.0` zurück. Negative Werte werden auf `0.0` begrenzt, Werte > 100 auf `100.0`. |
| 7 | FA-PL-12c (Auflösung) | Stream liefert nur 720p oder 480p (kein 1080p oder 1440p vorhanden) | Download/Wiedergabe bricht sofort ab mit `RuntimeError: "Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt."`. |
| 8 | FA-PL-02 / FA-DL-08 | Derselbe Room-URL wird zweimal zum Grid hinzugefügt | Duplikat-Erkennung in `add_sources()` erkennt Übereinstimmung in `original_src` oder `room_key`; zweiter Stream wird übersprungen (`skipped += 1`), kein doppelter Player/Recorder. |
| 9 | FA-PL-16 / FA-PL-27 | Stream ist ein Live-Stream ohne bekannte Spieldauer (`duration_ms == 0`) | Slider bleibt bei 0%, Zeitanzeige zeigt `"LIVE"` oder `"LIVE (MM:SS)"` statt fehlerhafter Endzeit-Berechnung. |
| 10 | FA-PL-12d (Duration) | Lokale Datei meldet anfangs keine Dauer über libmpv | Bis zu 3 Versuche im Abstand von 1,5 s; danach genau ein ffprobe-Aufruf (`probe_duration`). Falls beides fehlschlägt, bleibt Dauer 0 ohne CPU-Spike. |
| 11 | FA-TK-01 (Taste D) | Taste `D` gedrückt | **Bug beobachtet:** Code ruft `self._toggle_download_panel()` auf, Methode heißt aber `toggle_download_panel()` -> wirft `AttributeError`. |
| 12 | FA-TK-01 (Escape FS) | `Escape` bei aktivem Vollbildmodus gedrückt | **Inkonsistenz beobachtet:** `_on_keyboard_event` prüft `getattr(self.page.window, "full_screen", False)`, während `_toggle_window_fullscreen` `window.fullscreen` modifiziert. |
| 13 | FA-PL-04 (Grid-Shift) | Slot 1 von 6 Playern wird geschlossen | Slot 1 verschwindet; Slots 2–6 rücken auf die Plätze 1–5 vor; Grid schrumpft dynamisch von 6 auf 5 Plätze; keine Quellentauschung. |
| 14 | FA-PL-20 (Playback-only)| URL von Pornhub oder xHamster eingegeben | URL wird über yt-dlp aufgelöst; Karte hat weder Download-Button noch Auto-Aufnahme (`is_playback_only_source`). |
| 15 | FA-PL-19 (Favorit) | Lokale Videodatei (`file:///...`) wird abgespielt | Favoriten-Button wird auf der Karte nicht gerendert (`_player_favorite_key` liefert leeren String). |

---

## 3. Detailliertes Feature-Inventar (Soll vs. Ist)

### Bereich A: Player & Grid (FA-PL-01 bis FA-PL-27)

#### FA-PL-01: Multi-Stream Grid (1–8 Spalten)
- **Spezifikation:** Streams parallel in 1–8 Spalten darstellen. Stepper (−/+) in der Kopfzeile und Zifferntasten 1–8.
- **Ist-Zustand:** `src/player/player_grid.py:274-310` baut Stepper (`cols_dec_button`, `cols_val_container`, `cols_inc_button`). `src/ui/player_window_mixin.py:229-244` implementiert `set_cols(value)`.
- **UI-Texte (Deutsch):** Tooltips: `"Spalten verringern"`, `"Spalten erhöhen"`, Status: `"Layout: {self.cols} Spalten"`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-02: Quellen hinzufügen
- **Spezifikation:** URL, Datei, Mehrfach-Eingabe (zeilenweise), Chaturbate-Room. Normalisierung via `to_media_src()`.
- **Ist-Zustand:** `src/player/player_sources_mixin.py:270-516` implementiert `add_sources()`.
- **UI-Texte (Deutsch):** `"Stream {i} von {n} wird hinzugefügt …"`, `"{len(self.grid.controls)} Player geladen."`, `"{skipped} Quelle(n) übersprungen."`, `"Keine gültige Quelle erkannt."`, `"Quelle wird nicht unterstützt: {original_src}"`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-03: Playback-Auflösung
- **Spezifikation:** Chaturbate Room-URL auflösen in abspielbare Stream-URL (`room_playback.py`).
- **Ist-Zustand:** `src/player/room_playback.py:88-158` (`resolve_chaturbate_edge_hls` & `resolve_room_playback_source`).
- **UI-Texte (Deutsch):** `"Room-URL konnte nicht geladen werden: {exc}"`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-04 & FA-PL-05 & FA-PL-17: Sequentieller Links-Shift & Karten-Identität
- **Spezifikation:** Schließen eines Players führt zu sequentiellem Nachrücken (Links-Shift) aller nachfolgenden Karten. Grid schrumpft dynamisch (`target_slots = max(1, current - 1)`). Verbleibende Karten behalten Quelle, Identität und Abspielposition. Kein Tausch („Swap“), keine Duplikate, kein Neustart.
- **Ist-Zustand:** `src/player/player_sources_mixin.py:621-659` (`_remove_entry_from_layout`) führt `self.entries.pop(removed_index)` und `self.grid.controls = [e["card"] for e in self.entries]` durch. `src/ui/player_render_mixin.py:1340` nutzt `key=f"player-card-{entry_id}"`.
- **UI-Texte (Deutsch):** `"{len(self.grid.controls)} Player geladen."`.
- **Status:** Vollständig umgesetzt (Schritt 1 abgeschlossen, Commit `b72f53c`).

#### FA-PL-06: Nahtloses Nachladen
- **Spezifikation:** Neue Streams können nach dem Schließen ohne Restart hinzugefügt werden.
- **Ist-Zustand:** `next_entry_id` wird kontinuierlich hochgezählt; `add_sources` hängt neue Karten an `self.entries` an.
- **Status:** Vollständig umgesetzt.

#### FA-PL-07: Pro-Karten-Steuerung & Hover
- **Spezifikation:** Stumm, Pause/Play, Tempo (0.5x–2.0x), Zu Live, Slot maximieren, Vollbild (F11), erweiterte Steuerung (`...`), weitere Aktionen (Neu laden, Duplizieren, Ordner öffnen). Natives Flet-Overlay aus (`show_controls=False`). Hover blendet Overlays ein.
- **Ist-Zustand:** `src/ui/player_render_mixin.py:923-1380`.
- **UI-Texte (Deutsch):** Alle Tooltips und Menübeschriftungen sind zu 100% deutsch.
- **Status:** Vollständig umgesetzt.

#### FA-PL-08: Lautstärkeregelung
- **Spezifikation:** UI-Event → Slider → `video.volume`/`video.muted` → Icon. Mute wirkt sofort.
- **Ist-Zustand:** `src/ui/player_render_mixin.py:95-128`, `src/player/player_state_mixin.py:189-216`.
- **UI-Texte (Deutsch):** `"{label}: stumm."`, `"{label}: Ton an."`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-09: Sauberer App-Start ohne Wiederherstellungs-Popup
- **Spezifikation:** Keine störende Abfrage zur Wiederherstellung alter Sitzungen. Startet leer.
- **Ist-Zustand:** `src/player/player_grid.py:67-94`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-10: Responsive Layout-Anpassung
- **Spezifikation:** `on_resize` passt Fenstergröße und Raster dynamisch an.
- **Ist-Zustand:** `src/ui/player_window_mixin.py:46-54`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-11 & FA-PL-12a: Verworfen
- **Spezifikation:** Hover-Thumbnails und Tag-Pills auf Playerkarte sind per Nutzerentscheidung 08.10. verworfen.
- **Status:** Verworfen (inaktiv).

#### FA-PL-12b: Reconnect-Verhalten & Fehlerisolation
- **Spezifikation:** Reconnect-Overlay („Verbindung verloren. Reconnect n/3 in 5s...“) bei echten Lags. Max 3 Versuche.
- **Ist-Zustand:** `src/player/player_state_mixin.py:1008-1038`.
- **UI-Texte (Deutsch):** `"Verbindung verloren. Reconnect {n}/3 in 5s..."`, `"Wiederverbindung erfolgreich."`, `"(Reconnect 3x ohne Erfolg)"`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-12c: Strikte 2K/1080p Auflösungsprüfung
- **Spezifikation:** Nur 2K (1440p) und 1080p unterstützt. Kein sub-1080p Fallback. Deutsche Fehlermeldung.
- **Ist-Zustand:** `src/player/room_playback.py:132-158`, `src/runtime/dl_cb.py:333`.
- **UI-Texte (Deutsch):** `"Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt."`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-12d: Duration-Retry
- **Spezifikation:** Max 3 Versuche mit 1,5 s Pause, danach einmal ffprobe. Kein Dauerabfragen.
- **Ist-Zustand:** `src/ui/player_render_mixin.py:277-336`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-13: Streams starten stumm & Sofort-Lautstärke
- **Spezifikation:** Neue Streams starten immer `muted=True`. Regelung wirkt sofort synchron (kein Audio-Fade Delay).
- **Ist-Zustand:** `src/player/player_sources_mixin.py:394-401`, `src/ui/player_render_mixin.py:95-128`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-14: Chaturbate Audio & Edge-HLS Master Playlist
- **Spezifikation:** Edge HLS Master-Playlist (`/get_edge_hls_url_ajax/`) liefert Audio & Video gemeinsam.
- **Ist-Zustand:** `src/player/room_playback.py:88-116`, `src/player/player_sources_mixin.py:124-127`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-15: Autoplay neuer Streams
- **Spezifikation:** `video.autoplay = True` bei Kartenerstellung.
- **Ist-Zustand:** `src/ui/player_render_mixin.py:974`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-16: Unterer Videobalken
- **Spezifikation:** Zeit `MM:SS / MM:SS (Ende HH:MM)`, roter Fortschrittsbalken, Play/Pause Icon. Dateiname nur oben.
- **Ist-Zustand:** `src/ui/player_render_mixin.py:785-854, 1140-1149, 1211-1230`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-18: Wachsende Aufnahmedatei abspielen
- **Spezifikation:** Bindet wachsende `.part1.mkv` ab 1. Byte ein ohne Playlist-Loops.
- **Ist-Zustand:** `src/player/player_sources_mixin.py:180-269`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-19: Favoriten-Button auf Playerkarte
- **Spezifikation:** Stern-Button nur bei Chaturbate HTTP-Rooms mit Name. Persistenz in `roomcard_favorites`.
- **Ist-Zustand:** `src/ui/player_render_mixin.py:643-697, 1035-1052`.
- **UI-Texte (Deutsch):** `"Favorit gespeichert: {key}"`, `"Favorit entfernt: {key}"`, Tooltips `"Als Favorit markieren"` / `"Favorit entfernen"`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-20: Playback-only Anbieter
- **Spezifikation:** Pornhub, phncdn, xHamster über yt-dlp für Playback auflösen. Kein Download-Button, keine Auto-Aufnahme.
- **Ist-Zustand:** `src/player/room_playback.py:26-78`, `src/player/player_sources_mixin.py:472-476`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-21: xHamster-Live URLs
- **Spezifikation:** xHamsterLive URLs erkennen und auflösen. Aufnahme und Playback möglich.
- **Ist-Zustand:** `src/player/room_playback.py:221-270`, `src/player/player_sources_mixin.py:339-348`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-22: Menüs Datei und Aufnahmen & Klickkarten
- **Spezifikation:** Saubere Trennung Datei vs. Aufnahmen. URL- und Dateiverlauf als klickbare Karten ohne Checkboxen. Im `...`-Menü keine doppelten Buttons.
- **Ist-Zustand:** `src/ui/player_render_mixin.py:1384-1476`, `src/ui/player_dialogs_mixin.py:150-280`.
- **Status:** Vollständig umgesetzt. *(Hinweis: Menüeintrag heißt „Letzte 9 Aufnahmen laden“ für 3x3 Grid)*.

#### FA-PL-23: Medientyp-Zustand & Gaps
- **Spezifikation:** `MediaStateTracker` verwaltet `video`, `image`, `none` und schließt Gaps.
- **Ist-Zustand:** `src/runtime/media_state.py:1-79`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-24: Natürlicher Prozess-Exit & Stream-Ende
- **Spezifikation:** Erkennung über `proc.poll()`. Bietet Dialog „Aufnahme behalten?“ an.
- **Ist-Zustand:** `src/player/player_state_mixin.py:865, 898-903, 1041-1045`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-25: Master-Lautstärkeregler
- **Spezifikation:** Skalierung aller Player ($V_{\text{eff}} = \frac{V_p \cdot V_m}{100}$). Master 0% mutet alle. Persistenz `master_volume`.
- **Ist-Zustand:** `src/player/player_grid.py:318-334`, `src/player/player_state_mixin.py:257-281`, `src/runtime/settings.py:55, 714-716`.
- **UI-Texte (Deutsch):** Tooltip `"Master-Lautstärke"`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-26: Player schließen (X) & Speichern/Löschen-Dialog
- **Spezifikation:** Klick auf X schließt Karte mit Links-Shift und Grid-Schrumpfung. Bei Aufnahme Dialog mit Buttons „Speichern“ und „Löschen“. „Löschen“ entfernt `.mkv` und alle `.part*` physisch von Datenträger.
- **Ist-Zustand:** `src/player/player_sources_mixin.py:527-660`, `src/player/player_recording_mixin.py:224-352`.
- **UI-Texte (Deutsch):** Dialogtitel: `"Aufnahme behalten?"`, Buttons: `"Speichern"`, `"Löschen"`, Status: `"Aufnahme gelöscht: {name}"` / `"Aufnahme behalten: {name}"`.
- **Status:** Vollständig umgesetzt.

#### FA-PL-27: Fortschrittsbalken & Wiedergabefortschritt (P10)
- **Spezifikation:** Slider initial bei 0 % (`value=0`, farblos/leer). Roter Balken (`active_color = RED_500`) wandert mit der Spieldauer synchron. Format `MM:SS / MM:SS (Ende HH:MM)`.
- **Ist-Zustand:** `src/ui/player_render_mixin.py:797-854, 1211-1230`, `src/player/player_state_mixin.py:413-435`.
- **Status:** Vollständig umgesetzt.

---

### Bereich D: Tastenkürzel (FA-TK-01 bis FA-TK-05)

#### FA-TK-01: Tastenkürzel Player
- **Spezifikation:**
  - `M`: Hover-Player stumm/laut (mit `Umschalt+M` alle)
  - `Leertaste`: Hover-Player Pause/Play (mit `Umschalt+Leertaste` alle)
  - `1–8`: Spaltenanzahl direkt wählen
  - `F` / `F11`: Vollbild umschalten
  - `Esc`: Vollbild verlassen bzw. Dialog schließen
  - `D`: Downloadpanel ein/aus
  - `R`: Roomcards Web-UI öffnen
  - `Strg+O`: Datei öffnen
  - `Strg+L`: URL laden
  - `Strg+W`: Player sicher schließen (inkl. P2-Shift und Dialog)
  - `Strg+,`: Einstellungen öffnen
  - Bei offenem Dialog wirkt nur `Esc`.
- **Ist-Zustand:** `src/player/player_grid.py:615-684`.
- **Status:** Größtenteils umgesetzt, aber **zwei Bugs identifiziert**:
  1. **Bug `D`:** Ruft `self._toggle_download_panel()` auf, die Methode heißt aber `self.toggle_download_panel()`.
  2. **Inkonsistenz `Escape`:** Prüft `self.page.window.full_screen`, aber Vollbild-Toggle manipuliert `window.fullscreen`.

#### FA-TK-02: Tastenkürzel Roomcards-Web-UI
- **Spezifikation:** `/` oder `S` für Suchfeld, `R` Reload, `1–4` Tabs, `Esc` Reset/Blur, `Enter` Filter anwenden. Deaktiviert bei Texteingabe.
- **Ist-Zustand:** `src/roomcards/web/static/app.js:850-908`.
- **Status:** Vollständig umgesetzt (100% konform).

#### FA-TK-03: R-Shortcut auf Web-UI
- **Spezifikation:** `R` im Player öffnet moderne Web-UI (`open_roomcards_web()`).
- **Ist-Zustand:** `src/player/player_grid.py:676-677`.
- **Status:** Vollständig umgesetzt.

#### FA-TK-04: Strg+W Schließ-Sicherheit
- **Spezifikation:** `Strg+W` schließt Hover- oder letzten Player über denselben sicheren Pfad `remove_source(id)`.
- **Ist-Zustand:** `src/player/player_grid.py:640-652`.
- **Status:** Vollständig umgesetzt.

#### FA-TK-05: Hover vs. Global Ton & Playback
- **Spezifikation:** `M` und `Leertaste` steuern Hover-Player (bzw. alle wenn kein Hover). `Umschalt+M` und `Umschalt+Leertaste` steuern immer alle global.
- **Ist-Zustand:** `src/player/player_grid.py:660-669, 685-740`.
- **Status:** Vollständig umgesetzt.

---

## 4. Detaillierte Befunde & Gap-Analyse

### Gap 1 (Kritisch für Shortcut D): `AttributeError` bei Taste `D`
- **Datei:** `src/player/player_grid.py`, Zeile 679
- **Code:** `self._toggle_download_panel()`
- **Befund:** `PlayerWindowMixin` (Zeile 222 in `src/ui/player_window_mixin.py`) definiert die Methode als `def toggle_download_panel(self, _=None):` ohne führenden Unterstrich. Auf `PlayerGridFlet` existiert `_toggle_download_panel` nicht.
- **Auswirkung:** Drückt der Nutzer im Player-Fenster die Taste `D`, stürzt der Flet-Eventhandler mit `AttributeError: 'PlayerGridFlet' object has no attribute '_toggle_download_panel'` ab.
- **Ursache im Test:** In `tests/player/test_keyboard_hover_controls.py:184` wurde `grid_app._toggle_download_panel = lambda: called.append("panel")` manuell an die Fixture gemockt, wodurch der Test grün war, obwohl die Methode im Produktivcode falsch benannt ist.
- **Empfohlener Fix:** In `src/player/player_grid.py:679` Aufruf auf `self.toggle_download_panel()` ändern oder in `PlayerWindowMixin` einen Alias `_toggle_download_panel = toggle_download_panel` anlegen.

### Gap 2 (Funktional für Vollbild-Esc): Flet API Inkonsistenz bei Vollbild-Eigenschaft
- **Dateien:** `src/player/player_grid.py:681` vs. `src/ui/player_render_mixin.py:534-540`
- **Code in `player_grid.py`:**
  ```python
  elif key == "ESCAPE":
      if getattr(self.page.window, "full_screen", False):
          self._toggle_window_fullscreen()
  ```
- **Code in `player_render_mixin.py`:**
  ```python
  is_fullscreen = bool(getattr(window, "fullscreen", False))
  new_fullscreen = not is_fullscreen
  try:
      window.fullscreen = new_fullscreen
  except Exception:
      try:
          setattr(self.page, "window_fullscreen", new_fullscreen)
      except Exception:
          pass
  ```
- **Befund:** In Flet 0.85/0.86 lautet die native Property von `ft.Window` `full_screen` (mit Unterstrich). `window.fullscreen = new_fullscreen` erzeugt lediglich ein dynamisches Attribut im Python-Dict von `Window`, ohne die Flet-Window-Eigenschaft anzusprechen. Wenn `player_grid.py` `getattr(self.page.window, "full_screen", False)` abfragt, ist dieser Wert `False`, wodurch `Escape` den Vollbildmodus nicht beendet.
- **Empfohlener Fix:** Einheitlich `window.full_screen` verwenden (mit Fallback `window.fullscreen` / `page.window_fullscreen`), sowohl beim Lesen als auch beim Setzen in `_toggle_window_fullscreen()` und `_on_keyboard_event()`.

### Textuelle Detail-Abweichung: Menü Aufnahmen
- **Spezifikation FA-PL-22:** Textbeispiel „Letzte 5 Aufnahmen laden“.
- **Ist-Code (`player_render_mixin.py:1470`):** `content="Letzte 9 Aufnahmen laden"`.
- **Begründung:** Entspricht der Anpassung an ein 3x3 Grid (9 Slots). Funktional vollkommen in Ordnung und sinnvoll.

---

## 5. Empfehlungen für Meilensteine und Schnittstellen-Verträge

1. **Schnittstellen-Vertrag `PlayerWindowMixin`:**
   - Bereitstellung einer konsistenten Methode `toggle_download_panel()` und eines internen Alias `_toggle_download_panel()`.
   - Vereinheitlichung der Vollbild-Attribute auf `self.page.window.full_screen`.

2. **Test-Audit & Entmockung (`test_keyboard_hover_controls.py`):**
   - Im Test für Taste `D` (`test_d_key_toggles_download_panel`) sollte nicht ein Mock `_toggle_download_panel` injiziert werden, sondern überprüft werden, dass die tatsächlich von `PlayerWindowMixin` geerbte Methode aufgerufen wird.
   - Ein Test für `Escape` bei Vollbild sollte sicherstellen, dass `full_screen` zuverlässig getoggelt wird.

3. **Meilenstein-Freigabe für Bereich A & D:**
   - Bereich A und D sind konzeptionell und architektonisch zu 100 % spezifiziert.
   - Die beiden identifizierten Gaps sind minimal-invasiv und können in einem gezielten Bugfix-Schritt bereinigt werden.
