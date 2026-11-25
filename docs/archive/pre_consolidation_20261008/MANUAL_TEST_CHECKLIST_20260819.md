# Manuelle Nachprüfung auf der echten Maschine

Alles hier ist Dinge, die die Sandbox strukturell nicht prüfen kann (kein Netzwerk zu chaturbate.com, kein yt-dlp/ffmpeg, keine echte Audioausgabe). ~10-15 Minuten.

## 1. Ton (bisher nur Logik getestet, nie echte Wiedergabe)

- App starten, eine Quelle mit Ton hinzufügen (z.B. ein normaler HLS-Stream oder Chaturbate-Room)
- Stumm-Schaltfläche auf der Karte klicken → Ton muss aufhören
- Nochmal klicken → Ton muss wiederkommen
- Lautstärkeregler oben bewegen → Lautstärke muss sich hörbar ändern
- "Alle stumm" im Datei-Menü → alle laufenden Player müssen stumm werden

## 2. Echte Aufnahme (bisher nur mit gemocktem subprocess.Popen getestet)

- Einen echten Chaturbate-Room-Link hinzufügen (Live-Room)
- Status oben muss NICHT "Tool fehlt" zeigen (bei dir sind yt-dlp/ffmpeg installiert)
- Nach ein paar Sekunden: Datei in `data/Downloads` sollte wachsen (Dateigröße > 0, steigt weiter)
- Downloads-Menü → "Ordner öffnen" → Datei liegt wirklich da

## 3. close_window() mit aktiver Aufnahme (die heute mehrfach gefixte Kette)

- Während die Aufnahme aus Punkt 2 noch läuft: Fenster schließen (X oder Datei → Beenden)
- Erwartet: Dialog "Aktive Aufnahmen" erscheint (nicht: Fenster schließt kommentarlos)
- "Alle behalten" klicken → Fenster schließt sauber, keine Fehlermeldung, Datei bleibt in `data/Downloads`
- Bei Bedarf wiederholen und stattdessen "Einzeln entscheiden" testen

## 4. "Aufnahme jetzt behalten" (mitten im Stream)

- Neue Aufnahme starten, kurz laufen lassen
- Karten-Menü (⋮) → "Aufnahme jetzt behalten"
- Aufnahme muss WEITERLAUFEN (nicht stoppen), Status "läuft weiter"
- Fenster danach schließen → für diesen Eintrag darf KEIN Dialog mehr kommen (schon bestätigt)

## 5. Roomcards-Web-UI gegen echte Chaturbate-Daten (heute nur mit Fake-Daten geprüft)

- Roomcards öffnen (Menü oder `--roomcards-only --roomcards-web`)
- Bilder sollten jetzt laden (nicht mehr "Bild nicht verfügbar")
- Einen Tag-Chip anklicken → Ergebnisliste muss sich sichtbar ändern
- Zwei Tag-Chips gleichzeitig anklicken → Ergebnisliste muss sich weiter/anders einschränken (das war der Multi-Tag-Bug)
- Ein Stichwort in "Suche" eingeben + Enter/Anwenden → Ergebnisse müssen sich ändern
- Tab "Derzeit abgespielt" klicken → sollte den gerade offenen Room zeigen (aus Punkt 2/3), sonst leer
- Play-Button auf einem bereits laufenden Room klicken → "Läuft bereits"-Overlay, kein zweiter Player öffnet sich

## 6. Neue Testdatei auf deiner Maschine laufen lassen

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe .\tests\verify_web_ui.py
```

Sollte `ALL PASS` zeigen — falls nicht, sofort ein echter Fund (die Testdatei wurde nur in der Sandbox verifiziert, nicht auf Windows).
