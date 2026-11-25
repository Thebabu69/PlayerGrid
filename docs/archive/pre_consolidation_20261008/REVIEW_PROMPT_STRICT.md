# Strenger Review- und Verifikationsauftrag

Diesen Auftrag nur mit dem tatsächlich ausführbaren Repository-Stand bearbeiten.
Keine Freigabe aus Code-Lektüre, plausiblen Mocks oder einem allgemeinen grünen
Testlauf ableiten.

## Verbindliche Arbeitsweise

1. Erfasse zuerst jeden konkreten Nutzerbericht als eigene Matrixzeile:

   | ID  | Symptom | Einstieg | erwartete Endwirkung | Test | Status |
   | --- | ------- | -------- | -------------------- | ---- | ------ |

2. Für jeden Bericht zuerst einen **Red-Test** schreiben oder eine
   instrumentierte Gegenprobe ausführen. Der Test muss am unveränderten,
   fehlerhaften Verhalten rot werden. Erst danach Code ändern.
3. Nach dem Fix denselben Test erneut ausführen und die relevante Endwirkung
   prüfen. Ein Status `behoben` ist ohne Red-before-Green oder gleichwertigen
   Gegenbeweis unzulässig.
4. UI- und Workerfehler als Kette prüfen:

   `Benutzereingabe → Normalisierung → Zustandsobjekt → Callback/Prozess →
Widget-/Datei-Endzustand`

   An jeder Grenze die tatsächlichen Werte und Keyword-/Positionsargumente
   prüfen. „Button ist vorhanden/klickbar“ oder „Callback wurde einmal
   aufgerufen“ ist kein Funktionsnachweis. Vor dem Abschluss ist die komplette
   Aktionsinventur der betroffenen Oberfläche erforderlich: Buttons, Menüs,
   Eingaben, Timer, Worker, Audio-/Video-, Download-, Aufnahme- und
   Persistenzpfade.

5. Bei Web-UI-Funktionen echtes HTML/JavaScript in Playwright ausführen:
   laden, auf sichtbare Elemente warten, klicken, auf die sichtbare Änderung
   warten und Browserkonsole/Page-Errors als Fehler behandeln.
6. Bei Flet-Funktionen mindestens die tatsächlich an `ft.*`/`fv.*` übergebenen
   Werte prüfen. Für Audio insbesondere `volume`, `muted`, Reload und Rebuild.
7. Bei Subprozessen den exakten Befehl, Header, Arbeitsordner, Exitcode,
   stderr/stdout und Cleanup prüfen. Ein Mock darf nur den externen Prozess
   ersetzen, nicht die Argumentprüfung.
8. Testumgebung isolieren: eigene temporäre Daten- und Config-Verzeichnisse
   verwenden. Rechtefehler des Benutzer-Temp-Verzeichnisses separat melden;
   sie dürfen weder als Produktfehler noch als PASS gezählt werden.

## Pflicht-Ausgabe

Für jeden Matrixeintrag:

```text
ID: U-1
Status: behoben | widerlegt | offen | Umgebungsfehler
Red-Gegenprobe: <Test/Befehl und Ergebnis>
Fix/Gegenbeweis: <Datei und Zeilenbereich>
Green-Gegenprobe: <Test/Befehl und Ergebnis>
Rest-Risiko: <konkrete nicht geprüfte Grenze>
```

Abschluss nur, wenn die drei lokalen Prüfschichten ausgeführt wurden:

```powershell
.\tests\run_headless_checks.ps1
```

und zusätzlich alle nicht lokal simulierbaren Grenzen ausdrücklich als offen
markiert sind. `ALL PASS` bedeutet nur, dass die automatisierten lokalen
Prüfungen bestanden wurden; es ist keine Behauptung über externe Websites,
Audio-Hardware oder eine andere Plattform.

Ein grüner Testlauf ist außerdem kein mathematischer Nachweis gegen absichtlich
falsch formulierte Tests. Dafür sind Red-before-Green-Gegenproben,
Endzustands-Assertions und die Prüfung der tatsächlichen Prozess-/Widgetwerte
erforderlich. Der kanonische Runner dokumentiert deshalb jeden Prüfabschnitt
mit Startmarker, vollständiger Ausgabe, Erfolgsmarker und Pass-Marker in
`tests/last_headless_run.log`.
