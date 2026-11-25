# PlayerGrid – Funktions-Audit & Antworten auf Fragen zum Implementierungsstand

**Datum:** 16. Oktober 2026  
**Status:** Detaillierte Analyse & Ursachenklärung  
**Zweck:** Klärung offener Fragen zu Benutzeroberfläche, Mixin-Architektur, Hotkeys, Reconnect-Schutz und Diskrepanzen zwischen Dokumentationsstatus und Laufzeitverhalten.

---

## 1. Zentrale Kernfrage: Warum sind viele als „erledigt“ markierte Funktionen nicht im Code oder in der UI zu finden?

Die Diskrepanzen zwischen den Dokumenten (z. B. `UI_FEEDBACK_POINTS.md`) und dem sichtbaren Verhalten in der Flet-Desktop-App haben **drei klare, nachvollziehbare technische Ursachen**:

### A. Lifecycle- und Timing-Bugs beim Komponentenbau (Versteckte Funktionen)
Einige Funktionen **sind tatsächlich im Code programmiert**, wurden aber zur Laufzeit niemals in der UI sichtbar oder blieben wirkungslos, weil die Reihenfolge beim Aufbau der Flet-Widgets nicht stimmte:
* **Beispiel „In separatem Fenster öffnen“ & „Ordner öffnen“:**  
  In `src/ui/player_render_mixin.py` (`_build_player_card`) wurde beim Erstellen der Kachel das Drei-Punkte-Menü `...` gebaut (`more_actions_btn.items = self._build_player_action_menu_items(entry_id)`). Zu diesem exakten Zeitpunkt war der `entry` aber noch gar nicht in `self.entries` registriert (das passierte erst Zeilen später in `player_sources_mixin.py:1107`).
  * `_find_entry(entry_id)` lieferte während des Baus `None` zurück!
  * Dadurch wurde `download_src` `None` und das Menü-Item *„In separatem Fenster öffnen“* wurde **gar nicht erst in die `items`-Liste eingefügt**.
  * `folder_path` war ebenfalls `None`, wodurch *„Ordner öffnen“* permanent `disabled=True` blieb.
  * **Ergebnis:** Die Funktion existierte im Quelltext, war aber für den Nutzer zur Laufzeit schlichtweg unsichtbar bzw. inaktiv.

### B. Trennung von Backend-Logik und GUI-Visualisierung (Backend fertig, GUI fehlend)
In mehreren Punkten wurde die funktionale Kernlogik (Engine, Settings, Background-Tasks) vollständig implementiert, aber die finale visuelle Repräsentation im Flet-UI wurde entweder ausgelassen oder war nur als Text-Statuszeile sichtbar:
* **Beispiel Stream-Gesundheit (Punkt 34):** Der Stream-Status-Monitor (`_refresh_entry_stream_statuses` in `player_state_mixin.py`) unterscheidet präzise zwischen `playing`, `offline`, `away`, `private`, `checking` und `interrupted`. Dies wird jedoch aktuell nur als Text-Overlay („STREAM BEENDET“, „Reconnect 1/3 in 5s...“) bzw. in der Detail-Statuszeile ausgegeben – die im Konzept erwähnte, dedizierte farbige Ampel/LED (Grün/Gelb/Rot) auf der Kachel wurde noch nicht als eigenes Icon/Container-Widget im Kachel-Header gerendert.
* **Beispiel Single-Audio-Modus (Punkt 9):** Die Logik ist in `player_sources_mixin.py:109-130` und in den Settings (`single_audio_mode`) vollständig aktiv. Wenn die Option in den Einstellungen aktiviert ist, mutet das System beim Hovern über eine Kachel automatisch alle anderen Kacheln. Standardmäßig ist die Option jedoch `False`. Wenn man sie nicht in den Einstellungen aktiviert, bemerkt man das Feature im Alltag nicht.

### C. God-Mixin-Fragmentierung und State-Desynchronisation
PlayerGrid besteht historisch aus mehreren großen Mixins (`PlayerRenderMixin`, `PlayerSourcesMixin`, `PlayerStateMixin`, `PlayerDownloadMixin`, `PlayerWindowMixin`). Bei Refactorings wurden Methoden teilweise zwischen Mixins verschoben, Hilfszustände (wie `last_unmuted_volume`) nicht im zentralen `player_state` Dictionary festgehalten oder Events in tief verschachtelten `ft.GestureDetector`- bzw. `ft.Stack`-Ebenen verschluckt.

---

## 2. Detaillierte Beantwortung der Einzelfragen

### Frage 1: Kontextmenü („Weitere Aktionen“ / `...`)
> **1.1 „Tempo umschalten“**: Per Klick wird das Wiedergabetempo zyklisch umgeschaltet.  
> **Anforderung:** Inklusive Anzeige des aktuellen Tempos (`Tempo umschalten (aktuell: 1.0x)` bzw. `1.0x → 1.25x → 1.5x → 2.0x → 0.5x`).  
> **1.2 „In separatem Fenster öffnen“**: Warum war das im Screenshot nicht in `...` aufgeführt?  
> **1.3 Was macht der Button „Ordner öffnen“ und warum ist er nicht anwählbar?**

* **Antwort zu 1.1 (Tempo-Anzeige):**  
  Bisher stand im Menü hartkodiert nur der statische Text `Tempo umschalten`. Der aktuelle Wert aus `entry.get("player_state", {}).get("playback_rate", 1.0)` wurde nicht in das Label integriert.  
  *Lösung:* Das Menü-Item zeigt künftig dynamisch `Tempo umschalten ({current_speed}x)` mit Tooltip zur Umschaltreihenfolge (`1.0x → 1.25x → 1.5x → 2.0x → 0.5x`).
* **Antwort zu 1.2 („In separatem Fenster öffnen“ fehlte):**  
  Wie oben unter *A* beschrieben: Während `_build_player_card()` aufgerufen wurde, rief `_build_player_action_menu_items(entry_id)` intern `_find_entry(entry_id)` auf. Weil der Eintrag zu diesem Zeitpunkt noch nicht in `self.entries` eingefügt war, lieferte die Suche `None`. `download_src` blieb leer und das Menü-Item wurde übersprungen.  
  *Lösung:* Übergabe von `src` und `original_src` direkt an `_build_player_action_menu_items(entry_id, src=..., original_src=...)`, sodass das Item immer zuverlässig erzeugt wird.
* **Antwort zu 1.3 („Ordner öffnen“ nicht anwählbar):**  
  „Ordner öffnen“ (`_open_player_source_folder`) ruft unter Windows `os.startfile(folder_path)` auf, um den Ordner einer lokalen Videodatei oder den Zielordner eines aktiven Downloads direkt im Windows Explorer zu öffnen.  
  *Warum ausgegraut?* Bei reinen Internet-Livestreams (z. B. HLS-Web-Streams ohne aktive Aufnahme) gibt es keinen lokalen Ordner auf der Festplatte. Deshalb setzt PlayerGrid `disabled=(folder_path is None)`. Zudem war bei neu hinzugefügten Kacheln derselbe Timing-Bug wie bei 1.2 wirksam (`entry is None` beim Kachelbau).  
  *Lösung:* Bei Downloads oder lokalen Aufnahmen wird der Zielordner stets aufgelöst und der Button aktiviert. Bei Streams ohne Download bleibt er richtigerweise inaktiv (oder öffnet alternativ das globale Download-Verzeichnis).

---

### Frage 2: Unmute-Lautstärke-Bug
> **Problem:** Beim Klick auf Unmute springt der Lautstärkeregler auf 100%, anstatt seine vorherige Position zu behalten.

* **Ursache im Code (`player_render_mixin.py:163-166`):**
  ```python
  target_volume = player_state.get("volume", 100.0)
  if target_volume <= 0:
      target_volume = 100.0
      player_state["volume"] = 100.0
  ```
  Wenn der Nutzer die Lautstärke auf 0 gestellt hat oder zuvor das Mute-Icon anklickte, wurde `volume` auf `0` gesetzt. Beim Unmuten sah die Prüfung `target_volume <= 0` und setzte die Lautstärke starr auf `100.0` zurück! Zudem fehlte ein persistenter Puffer für die Lautstärke vor dem Muten.
* **Lösung:**
  Einführung von `player_state["saved_volume"]` (Default 100.0).  
  * Beim Klick auf **Mute**: Aktueller Lautstärkewert (> 0) wird in `player_state["saved_volume"]` gesichert.  
  * Beim Klick auf **Unmute**: Der vorherige Wert `saved_volume` wird 1:1 restauriert. Nur wenn zuvor überhaupt keine Lautstärke bekannt war, greift ein moderater Fallback (z. B. 80% oder der vorherige Schiebereglerstand).

---

### Frage 3: Aktive Player Header-Bereich & Menü-Komprimierung
> **Problem:** Im Menü unter „Aktive Player“ ist das Label zu groß (`Schließen: Stream-Name...`); „x“ genügt. Menü generell komprimieren.

* **Ursache im Code (`src/ui/player_menu_builder.py:65-75`):**
  ```python
  ft.PopupMenuItem(content="Aktive Player", icon=ft.Icons.PLAY_ARROW, disabled=True)
  for entry in self.host.entries:
      ft.PopupMenuItem(
          content=f"Schließen: {entry.get('label', 'Player')}",
          icon=ft.Icons.CLOSE,
          on_click=...
      )
  ```
  Jeder Eintrag erzeugte eine breite Zeile mit redundantem Text „Schließen: ...“, wodurch das Menü unnötig in die Breite und Höhe wuchs.
* **Lösung:**
  * Kompaktes Layout: Eine schlanke Überschrift `Aktive Player ({count})` und darunter Einträge mit dem kompakten Namen des Streams und einem dezenten `ft.Icons.CLOSE` („×“) rechts ausgerichtet.
  * Menü-Komprimierung: Reduzierung der Abstände, Zusammenfassung von Aktionen und kürzere Beschriftungen.

---

### Frage 4: Hotkeys & Kachel-Interaktion
> **Problem:** Einige der Hotkeys funktionieren nicht:
> * Mausrad-Lautstärkeregelung
> * Pfeiltasten `←` / `→` (5s-Seek)
> * `J`/`K`/`L` funktioniert, aber `K` ist im Hilfedialog nicht aufgeführt
> * Klick auf Player-Kachel soll Play/Pause umschalten

* **Ursachen:**
  1. **Mausrad-Lautstärke (`on_scroll`):**  
     Der `ft.GestureDetector(on_scroll=...)` lag hinter bzw. unterhalb der Video- und Overlay-Container im Stack. In Flet fängt der oberste Container (z. B. der Video-Container oder das transparente Kachel-Overlay) Mausrad-Events ab, wenn `on_scroll` nicht auf dem gesamten sichtbaren Wrapper liegt.
  2. **Pfeiltasten (`←` / `→`):**  
     In `_on_keyboard_event` in `player_grid.py` prüfte der Code `e.key` auf `"ARROW_LEFT"`, `"LEFT"`, `"ARROWLEFT"`. Flet liefert unter Windows oft Kleinbuchstaben oder `"Arrow Left"`. Zudem reagierte der Handler nur, wenn `_hovered_entry` aktiv gesetzt war. Wenn der Mauszeiger beim Tippen über einem Button oder außerhalb der Kachel war, verpuffte das Event lautlos.
  3. **Taste `K` in der Hilfe:**  
     In `open_shortcuts_dialog` (`player_dialogs_mixin.py:1141`) stand `("Leertaste", "Play / Pause...")` – `K` war in der Tastaturabfrage zwar implementiert, im Hilfedialog jedoch nicht erwähnt.
  4. **Klick auf Kachel für Play/Pause:**  
     Bisher gab es auf der Kachel lediglich einen `on_click`-Handler auf dem separaten Play/Pause-Button in der Steuerleiste. Ein zentrales `on_tap` auf dem Video-Bereich fehlte im `GestureDetector`.
* **Lösung:**
  * `on_tap` im `hover_layer` (`GestureDetector`) registrieren, um bei Klick auf das Video direkt `_toggle_player_play_pause(entry_id)` aufzurufen.
  * Tastatur-Keys normalisieren (`key.replace(" ", "").upper()`) und Fallback auf den ersten/aktiven Player bieten, falls kein Hover aktiv ist.
  * `K` explizit in die Tastaturübersicht aufnehmen: `Leertaste / K`.

---

### Frage 5: Status-Audit der strittigen Punkte aus `UI_FEEDBACK_POINTS.md`

| Punkt | Thema | Realer Code-Status | Bewertung & Notwendige Maßnahme |
| :--- | :--- | :--- | :--- |
| **Punkt 9** | Single-Audio Modus („Audio follows Hover“) | **Vorhanden** (`player_sources_mixin.py:109`) | Die Logik ist implementiert, aber defaultmäßig `False` (`app_settings["single_audio_mode"]`). Funktioniert erst nach Aktivierung im Audio-Menü. |
| **Punkt 10** | Mausrad-Lautstärke & Key-Seek | **Teilweise aktiv** (Event-Routing optimierungsbedürftig) | Handler existieren (`_on_player_card_scroll`, `_seek_player_relative`), jedoch blockierten Stack-Ebenen das Mausrad und Flet-Key-Strings passten nicht immer. Klick auf Kachel fehlte. |
| **Punkt 20** | Intelligenter Auto-Reconnect (Paket 8) | **Vollständig im Backend implementiert** (`dl_cb.py` & `player_state_mixin.py:2265-2374`) | Gestaffelte Reconnects (5s, 10s, 20s) sind aktiv. Downloads brechen bei kurzen Aussetzern nicht ab, sondern gehen in `reconnecting`. In der UI wird dies per Textmeldung im Status-Overlay angezeigt. |
| **Punkt 33** | Memory-Leak Guard & Cache-Cleaner | **Konzeptionell dokumentiert, kein Auto-Job** | Es gibt keinen automatischen Background-Thread, der `.mouflon_cache` oder `AppData/Local/Temp` bereinigt. Der Flet-Videoplayer legt temporäre HLS-Segmente im OS-Temp an. Hier sollte eine saubere Cleanup-Routine beim App-Shutdown integriert werden. |
| **Punkt 34** | Stream-Gesundheitsanzeige (LED) | **Nur als Text/Overlay vorhanden, keine LED** | Stream-Zustände (`playing`, `offline`, `away`, `private`, `checking`) werden überwacht. Das visuelle Ampel-Icon (Grün/Gelb/Rot) auf der Kachel fehlt noch in der UI. |
| **Punkt 38** | 1-Klick Explorer-Button bei Downloads | **In aktiver Kachel vorhanden, in Download-Tabelle fehlend** | In der Kachel gibt es „Ordner öffnen“. In der Download-Tabelle (`_build_download_rows`) gibt es aktuell nur Play, Log und Stop/Löschen. Ein Explorer-Button (`ft.Icons.FOLDER_OPEN`) direkt am fertigen Download fehlt in der Zeile noch. |
| **Punkt 43** | Entflechtung der God-Mixins | **Erster Schritt erfolgt** (`player_menu_builder.py` ausgegliedert) | `PlayerRenderMixin` und `PlayerDownloadMixin` sind mit je >2.700 bzw. >3.500 Zeilen noch immer sehr groß. Weitere logische Sub-Module (z. B. `player_controls_builder.py`) sind geplant. |

---

## 3. Umsetzungsplan für die anstehenden Korrekturen

1. **Kontextmenü & Kachel-Menü (`...`):**
   * Übergabe von `src` und `original_src` an `_build_player_action_menu_items()`, damit *„In separatem Fenster öffnen“* und *„Ordner öffnen“* sofort beim Kachelbau verfügbar sind.
   * Dynamische Beschriftung für *„Tempo umschalten (aktuell: 1.0x)“*.
2. **Unmute-Bugfix:**
   * Ergänzung von `player_state["saved_volume"]`, sodass beim Entstummen exakt die vorherige Lautstärke wiederhergestellt wird.
3. **Kompaktes Menü & „Aktive Player“:**
   * Kürzung der Menüeinträge auf schlankes Format mit `×` zum Schließen.
4. **Hotkeys & Kachel-Klick:**
   * Hinzufügen von `on_tap` zum `hover_layer` (Play/Pause bei Klick auf das Video).
   * Vereinheitlichung der Pfeiltasten-Erkennung im Keyboard-Handler (`ARROW_LEFT`, `ARROWLEFT`, `Arrow Left`).
   * Aufnahme von `K` in den Tastaturkürzel-Dialog.
5. **Download-Liste (Punkt 38):**
   * Hinzufügen eines `Ordner im Explorer anzeigen`-Buttons in fertigen Download-Zeilen (`_build_download_rows`).
