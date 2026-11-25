COPILOT Prompt-Vorlagen (Deutsch)

Kurz: Kopiere das Template, fülle Variablen (Pfad/Commit/Command) aus und sende es an Copilot CLI.

Diese Vorlagen sind Beispiele, keine eigenständige Regelquelle. Für aktuelle
PlayerGrid-Befehle und -Konventionen gelten
[`.github/copilot-instructions.md`](copilot-instructions.md); Anforderungen
und Verifikationsabläufe stehen unter [`docs/active/`](../docs/active/).

1) Sichere Shell-Ausführung (externes Tool)

Problem: Ein externes Binary (ffmpeg/yt-dlp) soll lokal ausgeführt werden.
Template:
"Ich erlaube das Ausführen eines externen Befehls. Kontext:
- Datei(en): <Pfad/Datei>
- Zweck: <kurze Beschreibung, z.B. Thumbnail-Extraktion>
- Erwartetes Ergebnis: <z.B. JPG neben MKV>

Befehl (zeige zuerst nur den Befehl, führe erst nach meiner Bestätigung aus):
<kompletter Befehl>

Bitte zeige: 1) die exakte Kommandozeile, 2) welche Dateien verändert werden, 3) Risiken (z.B. wachsende Datei)."

2) Bugfix Mixin / MRO — Präzise Anfrage

Template:
"Kontext: Ich will eine Layout-/Window-Änderung ohne MRO-Regressionsrisiko.
- Betroffene Methode(n): <z.B. on_resize>
- Verdächtige Dateien: src/player/player_grid.py, src/ui/player_window_mixin.py
- Gewünschte Änderung: <kurze Beschreibung>

Bitte:
1) Suche nach gleichnamigen Methoden in src/player und src/ui und liste Fundstellen (Datei:Zeile).
2) Wenn eine Methode in der Klasse und im Mixin existiert, erkläre die MRO-Auswirkung kurz.
3) Gib einen minimalen Patch-Empfehlung nur in src/ui/player_window_mixin.py und die Verifier-Tests, die danach auszuführen sind (konkrete Commands)."

3) Tests zielgenau ausführen (keine volle Suite)

Template:
"Kontext: kurze Prüfung nach Code-Änderung
- Dateien/Module: <z.B. src/player/player_grid.py>
- Erwartetes Verhalten: <z.B. Player-Karte rendert Video>

Bitte schlage die minimalen Prüfungen vor (py_compile + 1-2 pytest -k Pattern) und liefere die exakten Befehle für Windows-Entwickler mit venv."

4) Allgemeine Debug-Anfrage (Reproduzierbare Infos)

Template:
"Debug: <kurze Problem-Überschrift>
- Schritt-für-Schritt Reproduktion (was ich gemacht habe): <1.,2.,3.>
- Erwartetes Ergebnis vs. Tatsächliches Ergebnis
- Relevante Pfade/Logauszüge/Commit SHA

Bitte: 1) präzise Liste der 3 Commands, die ich lokal ausführen soll, 2) welche Dateien du verändern würdest (falls nötig), 3) Return-code/Log-Zeilen, die du sehen willst."

5) Bitte um Code‑Änderung (sicher & minimal)

Template:
"Führe eine kleine, chirurgische Änderung aus:
- Ziel: <was ändern>
- Limit: max X Dateien / keine entfernten Dateien
- Verifiziere mit: <konkrete Commands> (z.B. .\\.venv\\Scripts\\python.exe -m py_compile ...; .\\.venv\\Scripts\\python.exe -m pytest -k <name>)

Erwarte: 1) Diff (nur die betroffenen Hunks), 2) Kurze Begründung, 3) Verifier-Befehle."


Hinweis: Immer die venv-Form verwenden: ".\\.venv\\Scripts\\python.exe" in allen Shell-Snippets.

