# Testauftrag: PlayerGrid-Blindtest

> Diese Vorlage in einer neuen Session zusammen mit dem relevanten
> Arbeitsverzeichnis verwenden. Sie beauftragt die Prüfung; sie ersetzt nicht
> die tatsächliche Ausführung der Befehle.

## Auftrag

Prüfe das Projekt im Arbeitsverzeichnis:

```text
<ARBEITSVERZEICHNIS>
```

Arbeite zunächst ohne Annahmen aus früheren Sessions. Verschaffe dir nur aus
dem aktuellen Arbeitsverzeichnis und den dort vorhandenen Dateien einen
Überblick. Lies keine externe Session-Historie, Logs oder andere Projekte,
außer ich beauftrage dich ausdrücklich damit.

Führe die relevanten Tests tatsächlich aus. Behaupte keinen Erfolg aufgrund
von Codeinspektion oder geplanter Befehle. Dokumentiere pro Test:

```text
Eingabe → Funktion/Argumente → Zwischenzustand → Nebenwirkung
→ sichtbarer/persistenter Endzustand
```

Prüfe nicht nur, ob Controls vorhanden sind. Prüfe die tatsächlich
übergebenen Werte an Widgets, Playern, Workern und Prozessen. Berücksichtige
Fehler-, Abbruch-, Wiederholungs-, Neustart- und Persistenzpfade, soweit sie
für den Testbereich relevant sind.

## Blindtest-Arbeitsweise

- Keine Rückschlüsse aus früheren Gesprächsinhalten übernehmen.
- Keine Tests, Dokumentation oder Anweisungsdateien außerhalb des
  Arbeitsverzeichnisses verwenden, sofern nicht ausdrücklich beauftragt.
- Bei einer Frage nicht ungefragt Dateien ändern oder Befehle ausführen.
- Bei einem eindeutigen Testauftrag ausführen und die Rohresultate berichten.
- Bei Patch- oder Editierfehlern zuerst den tatsächlichen Dateistand und Diff
  prüfen; nicht automatisch von fehlenden Berechtigungen ausgehen.

## Blindtest-Kopie einrichten

Falls die Umgebung noch keine `.venv` besitzt, die Befehle aus der
`.venv` nicht den Ordner selbst kopieren:

```powershell
cd <BLINDTEST-VERZEICHNIS>
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Danach:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1
```

Roomcards:

```powershell
.\.venv\Scripts\python.exe -m src.player --roomcards-only
.\.venv\Scripts\python.exe -m src.player --roomcards-only --roomcards-web
```

Minimaler Einstiegstest:

```powershell
.\.venv\Scripts\python.exe -m src.player --help
```

## Ergebnisbericht

Berichte mindestens:

1. verwendetes Arbeitsverzeichnis
2. tatsächlich ausgeführte Befehle
3. Pass/Fail pro Test und relevante Rohfehler
4. geprüfte Zwischenwerte und Endzustände
5. erzeugte Dateien, Prozesse, Requests oder Traces
6. nicht prüfbare externe Grenzen
7. gefundene Fehler mit Datei und Zeile
8. keine Behauptung, dass nicht ausgeführte Tests bestanden sind

## Letzte Laufzeitbefehle

Die zuletzt festgelegten Befehle laut vorheriger Kommunikation sind:

```powershell
cd E:\Projekte\PlayerGrid-blindtest

py -m venv .venv

.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Danach:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1
```

Roomcards:

```powershell
.\.venv\Scripts\python.exe -m src.player --roomcards-only
.\.venv\Scripts\python.exe -m src.player --roomcards-only --roomcards-web
```

Nur prüfen, ob der Einstiegspunkt verfügbar ist:

```powershell
.\.venv\Scripts\python.exe -m src.player --help
```

Die `.venv` soll für einen reproduzierbaren Blindtest neu erstellt werden.
Der vorhandene `.venv`-Ordner des ursprünglichen Projekts soll nicht kopiert
werden.
