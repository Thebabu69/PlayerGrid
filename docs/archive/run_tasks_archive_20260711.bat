@echo off
echo ====================================================
echo === ROOMCARDS WEB-UI PIPELINE STARTET            ===
echo ====================================================

echo [1/2] PRIO 1: Starten von Task row2 (Roomcards Web-UI v1)...
claude "Task: row2 – Separate Roomcards-Web-UI v1 prototypisieren. Lies AUSSCHLIESSLICH die Dateien im Ordner refactor/roomcards/ und roomcards_browser.py ein. Erstelle ein minimales, separates HTML/JS- oder Web-UI-Prototyp-Modul für das Grid (Suche, Tags, Live-Start, Downloads). Verändere KEINE Dateien im Ordner refactor/player/ oder player_grid.py. Erstelle einen Git-Commit und beende die Session."

echo [2/2] PRIO 2: Starten von Task row3 (Preview-Room / JPEG-Streamer)...
claude "Task: row3 – Preview-Room / JPEG-Streamer + Handoff implementieren. Lies AUSSCHLIESSLICH die Streaming- und Video-Logiken (z.B. stream_extractor.py, hls_stream.py) ein. Implementiere das JPEG-Streaming und die Handoff-Übergabe isoliert in einem neuen Modul oder einer separaten Klasse direkt im Roomcards-Bereich. UI-Dateien und Player-Grids komplett ignorieren. Erstelle einen Git-Commit und beende die Session."

echo ====================================================
echo === ROOMCARDS TASKS ERFOLGREICH PROTOTYPISIERT   ===
echo ====================================================
pause
