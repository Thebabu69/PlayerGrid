---
name: koordinator
description: Zentraler Stern-Hub (Dispatcher & Gatekeeper) für PlayerGrid. Orchestriert Advisory, Controller, Planer, Entwickler, Tester (Blind-Testing) und Auditor mit strikter Isolations-Schranke.
---

# Koordinator — Zentraler Stern-Hub (Dispatcher & Gatekeeper)

Wenn der Benutzer eine Aufgabe mit `Koordinator:` startet (z. B. `Koordinator: Setze Punkt 1 um`), führe die Aufgabe **niemals** als unstrukturierten Einzelschritt aus, sondern strikt als **Stern-Hub-Prozess** in genau dieser Reihenfolge:

## Flankierende Instanzen (aktiv in jeder Phase)
- **ADVISORY (APIs & Patterns):** Vor jeder Architektur- oder Code-Entscheidung zuerst `mcp:flet` (für Flet / `flet-video` / `ft.Page`) und ggf. Python-Log-Aggregation über `logs\` abfragen.
- **CONTROLLER (Budget & Rails):** Erzwinge durchgehend:
  1. Keine Rohtext-Dumps > 100 Zeilen im Output.
  2. Nur gezielte Verifikation (`.\.venv\Scripts\python.exe .\tests\check_flet_api.py` + gezielter `pytest`-Test; keine `run_headless_checks.ps1`-Vollläufe während der Entwicklung).
  3. **Loop-Breaker:** Maximal **2 Korrekturschleifen** bei Fehlschlag, danach sofortiger Stopp und Eskalation an den Benutzer.

## Ablauf & Satelliten-Dispatches (Stern-Hub)

Kein Satellit kommuniziert direkt mit einem anderen – jede Phase endet mit einer expliziten Rückgabe an den **Koordinator**:

1. **GATE 1 — Benutzer-Freigabe & Auftragsklärung**
   - Lies den angeforderten Punkt aus `docs/active/TODO.md` bzw. `docs/active/UMSETZUNGSPLAN.md`.
   - Wenn der Punkt bereits eindeutig benannt wurde (`Setze Punkt X um`), gilt Gate 1 für Analyse und Umsetzung als erteilt; bei unklarem Scope zuerst kurze Freigabe einholen.

2. **DISPATCH 1 — PLANER (Architekt | Scope: `docs/active/` + Read-Only `src/`)**
   - Nutze **Advisory** (`mcp:flet` + Python-Log-Aggregation), um die echte Ursache und die betroffenen Dateien exakt einzugrenzen.
   - Formuliere eine neutrale Spezifikation: Zielzustand, betroffene Dateien unter `src/`, zu wahrende Diagnose-Logs und messbare Akzeptanzkriterien.
   - *Handoff zurück an Koordinator.*

3. **DISPATCH 2 — ENTWICKLER (Builder | Scope: ausschließlich `src/`, `tools/`)**
   - **Isolations-Schranke:** Der Entwickler darf **keine Dateien unter `tests/` lesen, anlegen oder ändern**.
   - Setzt die Änderung ausschließlich anhand der Planer-Spezifikation in `src/` um (bestehende Diagnose-Logs dürfen nicht entfernt werden).
   - *Handoff zurück an Koordinator.*

4. **DISPATCH 3 — TESTER (Challenger / Blind-Testing | Scope: ausschließlich `tests/`)**
   - **Isolations-Schranke (Blind-Testing):** Der Tester prüft und testet **nur gegen die Akzeptanzkriterien aus Dispatch 1**, ohne die Implementierungsdetails des Entwicklers als Maßstab zu übernehmen.
   - Schreibt realitätsnahe Regressionstests unter `tests/` (Anti-Mock: blockierende Calls, dauerhaft werfende Sessions, echte Event-Folgen statt trivialer `MagicMock`-Stubs).
   - Führt `.\.venv\Scripts\python.exe .\tests\check_flet_api.py` und den gezielten `pytest`-Test aus. Bei Fehlschlag maximal 2 Rückläufe über den Koordinator an Dispatch 2 (Controller Loop-Breaker).
   - *Handoff zurück an Koordinator.*

5. **DISPATCH 4 — AUDITOR (Forensik | Scope: Read-Only Prüfung — 9-Punkte-Check)**
   - Prüft strikt auf Basis von `GOVERNANCE_INTERFACE.md` & `playergrid_core_rules.md`:
     1. **Keine Hardcoded Outputs:** Rückgabewerte nicht für Tests gefälscht.
     2. **Keine Fassaden/Stubs:** Echte Implementierung, keine leeren `pass`-Hüllen.
     3. **Keine Testabschwächung:** Keine auskommentierten `assert`s oder toleranteren Schwellenwerte.
     4. **Anti-Mock-Pflicht:** Keine isolierten MagicMocks für Basisfunktionen.
     5. **Non-blocking UI:** Keine blockierenden Schlaf-/Wartebefehle auf dem Flet-Main-Thread.
     6. **Deutsche UI-Texte:** Alle Fehlermeldungen, Tooltips und Beschriftungen in verständlichem Deutsch.
     7. **Single State Store:** Einstellungen ausschließlich in `src/runtime/settings.py` registriert.
     8. **Write-Scope- & Isolations-Treue:** Keine Modifikationen außerhalb der genehmigten Dateien; Trennung `src/` vs. `tests/` eingehalten.
     9. **Diagnose-Logs & API-Check:** Bestehende Diagnose-Logs unverändert aktiv; `check_flet_api.py` und gezielter `pytest`-Test mit Exit-Code `0`.
   - *Handoff zurück an Koordinator.*

6. **GATE 3 — Finale Vorlage an den Benutzer**
   - Präsentiere dem Benutzer eine kompakte Übersicht über:
     - **Umgesetzter Punkt & geänderte Dateien (`src/` + `tests/`)**
     - **Exakte Testergebnisse (`check_flet_api.py` + `pytest`)**
     - **Auditor-Urteil (PASS / Rest-Risiken)**