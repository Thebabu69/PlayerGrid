# TODO — Status-Snapshot

**Autoritative Quelle:** `docs/active/FUNKTIONALE_ANFORDERUNGEN.md` (Soll-Spezifikation) und `docs/active/UMSETZUNGSPLAN.md` (Entwicklungsplan).
Diese Datei ist nur der kompakte Überblick. Erledigte Tasks: `docs/archive/snapshots/archiv_tasks_done_20260710.md`.

**Stand:** 2026-10-08 (Fehlerbehebungsplan P1–P8, interaktive Ziel-Spezifikation, Grill-Me-Interviews abgeschlossen)

## Aktive Lane / Vorhaben

- **Schritt 0 bis 8 des Entwicklungsplans ([UMSETZUNGSPLAN.md](UMSETZUNGSPLAN.md))** — Behebung von P2 (Grid-Schrumpfen & physikalisches Löschen), P4 (Recorder-Limits), P1 (Prozess-Kill), P7 (Warteschlangen-Aufhebung), P5/P6 (Web-UI) und Testsuite-Garantie.

## Zuletzt abgeschlossen (2026-10-08, Spezifikation, Entwicklungsplan & Verhaltensklärung)

- **Interaktive Funktionsanforderungen (`FUNKTIONALE_ANFORDERUNGEN.md`)** — Konsolidiert als Ziel-Spezifikation mit Markdown-Checkboxen (`- [x]` / `- [ ]`).
- **Entwicklungs- & Umsetzungsplan (`UMSETZUNGSPLAN.md`)** — 9-Schritte-Roadmap für die Red-before-Green Behebung der Laufzeit-Probleme.
- **Klärungen P2, P7, P1, FA-DL-18b** — Bestätigtes Verhalten beim Schließen (Karte schrumpft + physikalisches Löschen), unbegrenzte Downloads (Option B), `taskkill /T /F` Prozessbaum-Kill und Metadaten-Finalisierung (Dateigröße, Spieldauer, Zeitstempel).

## Zuletzt abgeschlossen (2026-09-26, Live-Audio, Metriken, Menü & Dialog-Fixes)

- **Chaturbate Stream-Audio via Edge HLS API** — In `room_playback.py`
  wird die HLS Master Playlist (`llhls.m3u8?token=...`) direkt über Chaturbates Edge-API
  abgerufen. Dadurch werden Video- und Audio-Tracks wieder gemeinsam geladen.
  Streams starten stumm, Entstummen und Lautstärkeregler funktionieren sofort.
- **Downloadpanel Metriken & Summen** — In `player_download_mixin.py`
  werden `.part*`-Segmentdateien während laufender Aufnahmen dynamisch in die Größen-
  und Geschwindigkeitsberechnung einbezogen. Die Summen in der Downloadleiste
  werden korrekt berechnet.
- **Verhinderung von Video-Neustarts beim Aufrücken** — Player-Karten besitzen
  eindeutige Keys (`key=f"player-card-{entry_id}"`). Beim Schließen einzelner Player
  im Grid bleiben verbleibende Karten unberührt und laufen ohne Neustart weiter.
- **Behalten/Löschen-Dialog beim Schließen** — Beim Schließen einer Aufnahme-Karte
  wird zuverlässig der Dialog „Aufnahme behalten? (Ja / Nein)“ aufgerufen
  (entfällt, wenn bereits „Aufnahme am Ende behalten“ geklickt wurde). Bei Wahl von
  „Löschen“ werden alle temporären Segmentdateien gelöscht.
- **Player-Menüs konsolidiert & sauber getrennt** — Menü „Datei“ enthält nur lokale
  Datei-Aktionen („Datei öffnen“, „Dateipfad eingeben“, „Dateiverlauf“) und Player-Steuerung.
  Menü „Aufnahmen“ enthält alle Stream/URL-Aktionen („URL eingeben“, „URL-Verlauf“, „Mehrere Quellen“)
  sowie Aufnahmen-Aktionen („Letzte Aufnahme öffnen“, „Letzte 5 Aufnahmen laden“).
- **Pylance-Typisierungsfehler behoben** — `player_grid.py` und
  `player_state_mixin.py` bereinigt (0 Fehler in Pyright).

## Zuletzt abgeschlossen (2026-09-21, Medientyp-Gaps & Video-Trim)

- **Medientyp-Gaps für Bildmodus und Streamende** — `src/runtime/media_state.py`
  und `PlayerStateMixin` protokollieren Bild- und Pausenintervalle.
- **Video-Trim CLI Tool** — `src/runtime/video_trim.py` zum verlustfreien
  Herausschneiden toter Sequenzen anhand des Event-Logs.

## Zuletzt abgeschlossen (2026-09-07, xHamster-Live-URL)

- **Direktes Einfügen von xHamster-Live-URLs** — neutrale und lokalisierte
  xHamster-Live-Domains werden erkannt, die aktuelle HLS-Master-Playlist wird
  dynamisch aus der Room-Seite ermittelt und anschließend über den bestehenden
  Player-/Downloadpfad verarbeitet.
- **Bewusste Abgrenzung** — keine xHamster-Roomcards-Liste ergänzt; Roomcards
  bleibt vorerst auf den bestehenden Chaturbate-Feed beschränkt.

## Zuletzt abgeschlossen (2026-09-07)

- **Dokumentationsabgleich** — `docs/INDEX.md`, Root-README, `src/README.md`,
  `FILE_STRUCTURE.md` und Docstring-Konvention auf den aktuellen Codebestand
  und die aktuellen Archivpfade gebracht.
- **Code-Review erweitert** — Review-Ergebnis um den aktuellen Quellstand,
  die Verifikation der Testläufe und die Docstring-Prüfung ergänzt; die
  abgeschlossenen Review-Dokumente liegen unter `docs/archive/reviews/`.
- **Docstrings geprüft** — 620 Funktionen in 46 Python-Dateien, keine fehlenden
  Funktions-Docstrings. `_safe_num()` wurde ergänzt.
- **Headless-Prüflauf gebündelt** — `tests/run_headless_checks.ps1` führt
  pytest, Flet-API-Check, PlayerGrid-Verifikation und Playwright-Web-UI ohne
  manuellen App-Start aus.
- **Roomcards-Tab-Wechsel korrigiert** — die drei Zusatz-Tabs verwenden die
  zuletzt erfolgreich geladene Roomlist statt bei jedem Klick erneut auf den
  externen API-Timeout zu warten; der Cache-Fallback ist per API-Test geschützt.
- **Mehrstufige Realitätsprüfung erweitert** — alle `src/`-Module werden
  importiert/kompiliert; Browser- und Player-Akzeptanztests prüfen sichtbare
  Zustände mit Klick-/Hover-Abläufen; der externe API-Vertrag läuft separat
  über `tests/verify_live_contract.py`.

## Nächste Punkte (Prioritätsreihenfolge)

1. **DIST2 / DIST2B — Clean-Windows-Validierung** (external/manual auf sauberer Maschine/VM, immer zuletzt nach Abschluss aller Feature-Lanes)
2. **Download-Logs nach EXE-Gate reduzieren** — nach erfolgreichem Windows-EXE-
   Build und DIST2-/Manual-Smoke-Test die aktuelle ausführliche `dl_cb`-
   Konsolenausgabe auf kompakte Nutzerstatusmeldungen reduzieren.
3. **`dvr_handoff.py` einhängen** (Reserve) — vorbereitete, getestete Segmentübergabe
   (`src/runtime/dvr_handoff.py`, `docs/guides/DVR_HANDOFF.md`) für einen
   späteren DVR-Clip-/Ringpuffer-Modus. Der normale Live-Aufnahmepfad braucht
   sie derzeit nicht; bis zu einer bewussten Produktentscheidung bleibt sie
   als Reserve im Code.

4. **Web-UI-Features prüfen** — Tag-Pills, Reconnect-Badge und Mindestauflösungs-Filter sind in [BUG_FIXES_AND_CHANGES_SUMMARY.md](../archive/BUG_FIXES_AND_CHANGES_SUMMARY.md) genannt, im Code aber nicht auffindbar (siehe `FUNKTIONALE_ANFORDERUNGEN.md` FA-PL-12a/b/c).

## Erledigte Nice-to-Have-Punkte

- **favorite-markieren-player** (erledigt) — HTTP-Rooms können direkt über die Player-Karte als Favorit markiert oder entfernt werden (`roomcard_favorites`-Persistenz).
- **player-card-thumbnail-statusleiste** (verworfen 2026-10-08, Nutzerentscheidung) — im Code nicht mehr vorhanden; Hover-Vorschau gibt es nur in den Roomcards.
- **video-trim-export** (erledigt 2026-09-21) — `src/runtime/video_trim.py` zum verlustfreien Schnitt toter Intervalle anhand von Silence/Freeze-Events.
- **silence-detection & freeze-detection** (erledigt) — Logging von Silence- und Freeze-Events ohne Abort in `data/download_errors.log`.

## Offene Kleinigkeiten

- **Download-Logs nach EXE-Gate reduzieren** — nach erfolgreichem Windows-EXE-
  Build und DIST2-/Manual-Smoke-Test die aktuelle ausführliche `dl_cb`-
  Konsolenausgabe auf kompakte Nutzerstatusmeldungen reduzieren. Technische
  Details, Fehlerursachen und Diagnosewerte bleiben in einem separaten,
  begrenzten Support-Log erhalten; Test- und Debug-Ausgaben werden aus dem
  normalen Nutzerpfad entfernt. Erst nach dem EXE-Gate umsetzen, damit die
  Release-Diagnose nicht vorzeitig erschwert wird.

- `dl_cb.py` verwendet wieder die ausgewählte bewährte Audiobasis `5d877f4`
  (separater Video-/Audio-Download, AAC-Muxing, Loudness-Normalisierung).
  PlayerGrid startet diesen Worker weiterhin über `run_download_job()`; die
  Grid-Audiowiedergabe bleibt unabhängig davon durch den separaten
  `volume`-/`muted`-Fix korrigiert.

- Der historische Live-Cache-Code bleibt bewusst im Code, ist aber als
  **INAKTIV** gekennzeichnet und wird von keinem normalen Playerpfad aufgerufen.
  Neue Live-Quellen werden stattdessen direkt in den Downloadordner aufgenommen.
- Direkte Mediendateien werden nicht automatisch erneut aufgenommen; nur
  Live-/Streamquellen werden per Auto-Record gespeichert. Das verhindert eine
  unnötige Kopie bereits fertiger Dateien. Ein expliziter Download bleibt
  weiterhin über die Download-Aktion möglich.
- Das Downloadpanel persistiert jetzt den Behalten/Gelöscht-Status. „Beendete
  leeren“ und „Aus Liste entfernen“ entfernen nur die Historieneinträge aus
  der Liste; die zugehörigen Dateien bleiben im Downloadordner erhalten.
  Die Entscheidung „Löschen“ im Abschlussdialog einer Aufnahme entfernt
  dagegen weiterhin die gerade beendete Aufnahme.
- Playerkarten können HTTP-Rooms jetzt direkt als Favorit markieren oder den
  Favoriten entfernen. Verwendet wird die bestehende `roomcard_favorites`-
  Persistenz; für lokale Dateien und HLS-URLs ohne Room-Namen erscheint kein
  Favoriten-Button.
- Schriftgrößen aus den Entwürfen sind nicht übernommen — beide Artboards sind
  1472 px breit, für 16:9 wären 828 px Höhe nötig (tatsächlich 716 bzw. 1040).
  Der Maßstab ist damit unbestimmt. Details:
  `docs/archive/aenderungen_custom_tabs.md`. Die UI-Arbeit gilt ansonsten als
  abgeschlossen (Nutzerentscheidung 2026-08-18).

## Erledigte Punkte (2026-08-19, Session 3)

- **Docstrings für alle src/-Funktionen** — zunächst 514 Docstrings automatisiert
  generiert (libcst), inzwischen 620 Docstrings in 46 Python-Dateien. Deutsche
  Beschreibungen; die aktuelle Coverage-Prüfung ist oben dokumentiert. Detaillierte
  Beschreibungen siehe `docs/active/RECENT_CHANGES.md`.
- **Dokumentation aktualisiert** — INDEX.md, FILE_STRUCTURE.md, neue DOCSTRING_CONVENTION.md

## Erledigte Punkte (2026-08-18, Session 2)

Alle folgenden Punkte wurden konsolidiert und sind abgeschlossen. Detaillierte
Beschreibungen siehe `docs/active/RECENT_CHANGES.md`:

- **A1-A13 Code-Quality-Fixes** — Deadlock, XSS, Async HTTP, Flet API, stille Fehler
- **6 Pre-existing Test-Regressions** — Tab-Attribute, Import-Fehler, Panel-Tests
- **Mute-on-Start-Fix** — Regression behoben; Lautstärke-Default wiederhergestellt
- **Dokumentation & Struktur** — 15 Module archiviert, README für `alt/` erstellt, `FILE_STRUCTURE.md` aktualisiert
- **CHANGELOG.md** — neue Datei mit Zusammenfassung aller Fixes

## Release-Gate (immer zuletzt — Nutzer-Entscheidung)

- **DIST2 / DIST2B — Clean-Windows-Validierung**: external/manual, erst nach Abschluss aller Feature-Lanes. Nicht vorzeitig vorschlagen.

## Deferred

- RL2
