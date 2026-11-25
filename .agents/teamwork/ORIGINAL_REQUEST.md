# Original User Request

## 2026-10-08T20:56:10Z

# Teamwork Project: Korrektes Funktionieren gemäß definierter Vorgaben

Ziel: Sicherstellen und nachweisen des korrekten Funktionierens der Desktop-App PlayerGrid gemäß allen definierten Vorgaben in docs/active/FUNKTIONALE_ANFORDERUNGEN.md und docs/active/UMSETZUNGSPLAN.md.

Working directory: E:\Projekte\PlayerGrid
Integritätsmodus: Development / Quality Assurance (Vollständige Konformitätsprüfung und Absicherung)

## 1. Anforderungen (Requirements)

### R1. Spezifikationskonformität aller Kernmodule (docs/active/FUNKTIONALE_ANFORDERUNGEN.md)

- Bereich A (Player & Grid FA-PL-01 bis FA-PL-26):
  - Sequentieller Links-Shift beim Schließen von Karten (target_slots = max(1, current - 1)).
  - Lautstärkeregelung (synchron, V_eff = V_p * V_m / 100, Persistenz).
  - Strikte Auflösung: nur 1440p (2K) und 1080p, kein sub-1080p Fallback mit verständlicher deutscher Meldung.
  - Saubere Prozess-Terminierung bei Stream-Ende mit Speicher-/Lösch-Dialog.
- Bereich B (Download & Aufnahme FA-DL-01 bis FA-DL-24):
  - Unbegrenzte parallele Downloads, atomares Schreiben von Download-Status.
  - Keine doppelten Recorder-Instanzen für denselben Raum (Canonical Room-Key).
  - Dialog „Speichern“ vs. „Löschen“ (vollständiges physikalisches Löschen von .mkv und .part*).
  - Close-Sammeldialog (FA-DL-16: Alle behalten, Alle löschen, Einzeln entscheiden).
- Bereich C (Roomcards Web-UI FA-RC-01 bis FA-RC-30):
  - Ereignisbasierte Aktiv-Synchronisation über data/.active_players.json mit App-PID Schutz.
  - Non-blocking Web-API, Preview-Streamer Guard, fMP4- und MJPEG-Vorschau.
- Bereich D (Tastenkürzel FA-TK-01 bis FA-TK-05):
  - Strg+O (Datei), Strg+L (URL), Strg+W (sicheres Schließen), R (Web-UI), M/Leertaste (Hover vs. Global mit Umschalt).
- Bereich E (Querschnitt & Non-blocking FA-QS-01 bis FA-QS-09):
  - Strikt non-blocking UI-Thread (AST-geprüft via test_nonblocking_ui_handlers.py).
  - Single Source of Truth für Einstellungen: src/runtime/settings.py (DEFAULT_APP_SETTINGS + normalize_app_settings).

### R2. Behebung verbleibender Unstimmigkeiten & Grenzfälle

- Identifikation und Beseitigung jeglicher Abweichungen zwischen Soll-Vorgaben und Ist-Code unter src/.
- Sicherstellung, dass alle UI-Meldungen und Dialoge in deutscher Sprache sind.
- Keine toten Referenzen oder ungenutzten Stubs im aktiven Code.

### R3. Vollständige Test- und Verifikationsabdeckung

- Ausführung und Validierung der gesamten Test-Suite mit Python .\.venv\Scripts\python.exe:
  - pytest tests/ (alle Unittests)
  - .\tests\verify_player_grid.py (255 Verifier-Checks)
  - .\tests\check_flet_api.py (Flet API Kompatibilität)
  - .\tests\verify_web_ui.py (Playwright Web-UI End-to-End)
- Sicherstellen, dass alle Tests stabil und zu 100% grün durchlaufen.

## 2. Verifikationsmechanismen

- .\.venv\Scripts\python.exe -m pytest tests\
- .\.venv\Scripts\python.exe .\tests\verify_player_grid.py
- .\.venv\Scripts\python.exe .\tests\check_flet_api.py
- .\.venv\Scripts\python.exe .\tests\verify_web_ui.py

## 3. Akzeptanzkriterien

- [ ] Alle Vorgaben aus FUNKTIONALE_ANFORDERUNGEN.md sind im Produktivcode unter src/ nachweislich erfüllt.
- [ ] Sämtliche Test-Suiten (182+ Tests) bestehen fehlerfrei (100% Pass).
- [ ] Keine blockierenden Aufrufe im Flet-UI-Thread.
- [ ] Saubere Prozess-, Ressourcen- und Dateibehandlung bei allen Aktionen (Start, Schließen, Download, Löschen).
- [ ] Status in FUNKTIONALE_ANFORDERUNGEN.md und TODO.md ist aktuell dokumentiert.
