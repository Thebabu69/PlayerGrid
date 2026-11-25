# PlayerGrid - Startbefehle

> **Hinweis:** Unter Windows trifft ein blankes `python` oft den
> Microsoft-Store-Alias („Python wurde nicht gefunden"). Deshalb überall der
> venv-Interpreter `.\.venv\Scripts\python.exe`.

## Hauptanwendung starten

```powershell
powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1
```

Startet die vollständige PlayerGrid Desktop-App mit Video-Playback und Download-Funktionen.

---

## Roomcards (Raumsuche)

### Web-UI, Standalone

```powershell
.\.venv\Scripts\python.exe -m src.player --roomcards-only --roomcards-web
```

### Flet-UI, Standalone (Legacy)

```powershell
.\.venv\Scripts\python.exe -m src.player --roomcards-only
```

Öffnet nur die Roomcards-Komponente zum Durchsuchen und Filtern von Räumen.

### Im Grid integriert

Die Roomcards sind in der Hauptanwendung über das Menü erreichbar: **Menü → Roomcards**

---

## Nur Player (ohne Roomcards)

```powershell
.\.venv\Scripts\python.exe -m src.player --player-only
```

---

## Direkter Download (Kommandozeile)

```powershell
.\.venv\Scripts\python.exe -m src.runtime.dl_cb "https://chaturbate.com/ROOM_NAME" --output-dir "E:\Neuer Ordner (2)\Neuer Ordner (3)"
```

Startet einen Download direkt von der Kommandozeile ohne GUI.

- Ersetze `ROOM_NAME` mit dem Namen des Raums
- Ersetze den `--output-dir` Pfad mit deinem Download-Ordner
- Logs werden in `logs/dl_cb_*.log` erstellt

---

## Installation

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`ffmpeg` und `yt-dlp` zusätzlich im `PATH` bereitstellen — sie sind keine
Python-Pakete und werden als externe Werkzeuge aufgerufen.

---

## Build & Testing

### Executable bauen (Windows .exe)

```powershell
powershell -ExecutionPolicy Bypass -File .\build_player_exe.ps1
```

Erstellt eine standalone `.exe` Datei der Anwendung.

### Tests ausführen

```powershell
# Vollständige Pytest-Suite
.\.venv\Scripts\python.exe -m pytest tests\

# Gezielte Modul-Tests
.\.venv\Scripts\python.exe -m pytest tests\player\
.\.venv\Scripts\python.exe -m pytest tests\roomcards\
.\.venv\Scripts\python.exe -m pytest tests\runtime\
.\.venv\Scripts\python.exe -m pytest tests\ui\

# Regressionstests & Flet-Zustands-Verifikator
.\.venv\Scripts\python.exe .\tests\verify_player_grid.py

# Echte Roomcards Web-UI (Playwright)
.\.venv\Scripts\python.exe .\tests\verify_web_ui.py
```

Führt Regressions-Tests für Player, Grid-Layout und Download-Funktionen aus.

### Flet-API-Check

```powershell
.\.venv\Scripts\python.exe .\tests\check_flet_api.py
```

Prüft jede `ft.*`-Verwendung in `src/` gegen das installierte Flet. Vor jedem
vermeintlichen „Widget xy ist veraltet"-Fix laufen lassen — mehrere Widgets
existieren weiterhin, und `Page` schluckt falsch benannte Attribute
stillschweigend statt zu crashen.

### Syntax-Check

```powershell
.\.venv\Scripts\python.exe -m py_compile src/player/__main__.py src/player/player_grid.py src/runtime/core.py src/runtime/dl_cb.py
```

Überprüft Python-Syntax ohne die App zu starten.

---

## Konfiguration

- **Download-Ordner**: In den App-Einstellungen konfigurierbar
- **App-Einstellungen**: Werden in `data/.app_settings.json` gespeichert —
  einziger State-Store, keine weiteren Config-Dateien
- **Logs**: Befinden sich im `logs/` Ordner

---

## Entwicklung

**Aktive Code**: Nur `src/` Ordner bearbeiten
**Legacy-Code**: `alt/` Ordner ignorieren
**Kein Linter konfiguriert** — nicht hinzufügen
