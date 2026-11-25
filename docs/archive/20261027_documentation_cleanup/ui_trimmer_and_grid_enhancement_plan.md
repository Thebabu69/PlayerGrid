# PlayerGrid: Gesamtplan & Architektur-Erweiterung

Dieser Plan bündelt alle aktuellen Anforderungen: Lag- & Freeze-Beseitigung, Audio-Synchronität, UI-/Grid-Ergonomie, den integrierten Video-Trimmer im Avidemux-Stil sowie die Reintegration der Live-Funktionen.

---

## 1. Ursachenanalyse & Sofortmaßnahmen (Lag & Freezes)

### 1.1 Ursache: Unkontrollierte Retry-Kaskaden bei Formatfehlern

In den Logs (`dl_cb_20261020_184029.log` bis `_184051.log`) zeigte sich bei Sendern ohne 1080p (z. B. `anime_baby22`), dass `dl_cb` mit Exit Code 1 abbrach und `src/player/player_download_mixin.py` sofort (ohne Verzögerung) bis zu 5 Mal hintereinander neue Subprozesse startete. Innerhalb von 20 Sekunden liefen 6 gleichzeitige Downloads/Transcodes, während die UI per Polling aktualisiert wurde. Dies führte zu 100% CPU/Disk-I/O-Spitzen und blockierte den Flet-Event-Loop.

**Lösung:**

- Permanente Fehler (`"Es werden nur 1080p und 2K unterstützt"`, `"Requested format is not available"`) markieren den Job sofort als `error` und unterbinden jegliche Wiederholungen.
- Temporäre Fehler erhalten ein exponentielles Backoff (mindestens 5 Sekunden).

### 1.2 Ursache: Kachel-Schließen ("X") leert fälschlicherweise das gesamte Grid

In `player_window_mixin.py:920` filterte `self.grid.controls = [e["card"] for e in self.entries if e.get("card") is not None]`. Befand sich ein Eintrag im Reconnect oder Stall, war `card` kurzzeitig `None`, wodurch andere Kacheln aus der UI verschwanden, während FFmpeg im Hintergrund weiterlief.

**Lösung:**

- Gezieltes Entfernen nur des betroffenen Eintrags mit stabiler Listenmutation.

---

## 2. Audio- & Playback-Präzision

1. **A/V-Synchronität:** MPV-Optionen (`video-sync=audio`, `autosync=30`, `audio-pitch-correction=yes`, 16 MiB Puffer) in `src/ui/player_card_builder.py` verankern.
2. **Single-Audio ("Ton folgt Mauszeiger"):** 70 ms Debounce auf Hover-Events in `src/player/player_sources_mixin.py`, um kollidierende Mute-Befehle zu verhindern.
3. **Audio-Solo:** Bugfix der Variablenreferenz (`self.entries` vs. `self.player_entries`) in `src/ui/player_render_mixin.py`.
4. **Geschwindigkeitstasten:** Sofortiges `video.update()` nach Ändern der Wiedergaberate.

---

## 3. UI-Ergonomie & Grid-Optimierung

1. **Native Menüs:** Ersatz überbreiter `ft.PopupMenuButton`-Konstrukte (>360 px) durch schlankes `ft.MenuBar`, Text-Ellipsis und `ft.ContextMenu` (Rechtsklick auf Video).
2. **Native OS-Dienste:** `ft.UrlLauncher` für Browser-Aufrufe, `ft.Clipboard` für Copy-Aktionen.
3. **Kachel-Buttons:** Begrenzung des Aufnahme-Buttons auf maximal 26 px Höhe/Breite (verhindert Verzerrung bei breiten Kacheln).
4. **Grid:** Das Grid verwendet aktuell ein festes `child_aspect_ratio = 16 / 9`, um Bildverzerrung zu vermeiden. Das sichtbare Spaltenmenü bietet 1–4; Tastenkürzel unterstützen 1–8. Die Ergänzung der sichtbaren Menüoptionen 5 und 6 bleibt offen (siehe `TODO.md`, P3.6).
5. **Fenster-Minimierung:** Neue Einstellung `pause_on_minimize` (True/False).

---

## 4. Der neue „Avidemux-Style“ Video-Trimmer

### 4.1 Bedienablauf

```mermaid
flowchart LR
    Play["1. Video abspielen / Seek"] --> SetA["[Marke A setzen (I)]"]
    Play --> SetB["[Marke B setzen (O)]"]
    SetA & SetB --> Choice{"Aktion wählen"}
    Choice --> CutKeep["[A-B Ausschneiden & Behalten]<br/>(Sofortschnitt)"]
    Choice --> CutRemove["[A-B Entfernen]<br/>(In Schnittliste aufnehmen)"]
    CutRemove --> Undo["[Rückgängig (Ctrl+Z)]<br/>(Schritt zurücknehmen)"]
    CutRemove --> Export["[Fertigstellen & Exportieren]<br/>(FFmpeg Stream-Copy <1s)"]
```

### 4.2 Kernfunktionen

- **Marke A / B setzen:** Tasten `I` / `O` oder On-Screen-Buttons `[A]` / `[B]`.
- **Zwei Schnittmodi:**
  1. *Sofort-Clip:* Bereich A-B als eigenständige Datei speichern.
  2. *Mehrfachschnitt (Werbung/Pausen entfernen):* Mehrere Intervalle nacheinander herausschneiden.
- **Undo:** `cut_history` ermöglicht das Rückgängigmachen der Schnittlistenschritte. Redo ist nicht implementiert.
- **Verlustfreier Export:** FFmpeg Stream-Copy; die Laufzeit hängt von Datei und Umgebung ab und ist nicht auf unter eine Sekunde garantiert.
- **Layout:** Aktueller Stand (Commit `b6ab10a`): 980-px-Dialog mit 960-px-Videovorschau und Timeline sowie Segment-Farbbalken (Grün = Behalten, Rot = Entfernt).

---

## 5. Live-Funktionen: LIVE-Badge & DVR-Handoff-Reserve

```mermaid
flowchart TD
    Stream["Live-Stream"] --> Playhead["Flet Video Player"]
    Playhead --> StatusCheck{"Playhead am Live-Edge?"}
    StatusCheck -- Ja (<3s Latenz) --> RedBadge["[● LIVE] Rot leuchtend"]
    StatusCheck -- Nein (Zurückgespult/Pause) --> GrayBadge["[○ 04:15 hinter Live] Grau"]
    GrayBadge -- Klick --> JumpEdge["_jump_player_to_live()<br/>Springt an den aktuellen Live-Rand"]
    JumpEdge --> RedBadge
    Handoff["dvr_handoff.py (Reserve, nicht integriert)"] -.-> Stream
```

### 5.1 Visueller LIVE-Badge / Button (Option A)

- **Rot leuchtend `[● LIVE]`:** Der Player befindet sich im Live-Zeitfenster (< 3 Sekunden Versatz).
- **Grau `[○ -MM:SS]`:** Der Benutzer hat pausiert oder zurückgespult; zeigt den genauen Rückstand an.
- **Klick auf den Badge:** Führt `_jump_player_to_live()` aus und springt ohne Stream-Neustart direkt an die Spitze.

### 5.2 DVR-Live-Cache (Reserve, nicht integriert)

- `src/runtime/dvr_handoff.py` ist laut Produktentscheidung FA-QS-10 Reserve und nicht in den Live-Playback-Flow integriert.
- Der Close-Hook löscht die Heartbeat-Datei, nicht die Segmente in `.dvr_cache`; automatisches Aufräumen des Segment-Caches ist damit nicht umgesetzt.
- Das Verhalten des LIVE-Badges und der Live-Seek sind davon getrennt und implementiert.

---

## 6. Teststrategie (Echte End-to-End-Tests statt Mock-Theater)

1. **Reaktivierung bewährter Playwright-Tests:**
   - Rückholung von `test_open_room_and_preview.py` aus `alt/unused_src_20261015/PlayerGrid-blindtest/tests/e2e/` nach `tests/e2e/`.
2. **Subprozess-basierte Verifikation:**
   - Echte Tests mit kurzen lokalen Dummy-Streams (MP4/MKV) via FFmpeg.
   - Verifikation von Schnitten, Fehlerzuständen und Kachel-Lifecycle ohne reine UI-Mocks.
