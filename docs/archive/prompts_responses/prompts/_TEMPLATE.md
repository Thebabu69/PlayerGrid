# Prompt-Template (verbindlich für alle Prompts in docs/prompts/)

Jeder Prompt besteht aus den fünf Blöcken A–E. Die Blöcke A, D und E werden
wörtlich übernommen (nicht kürzen, nicht umformulieren). Nur B und C sind pro
Aufgabe individuell. Prompts ohne Zieldateien-Block sind ungültig.

---

## A. START-PROZEDUR (wörtlich übernehmen)

1. Gib die Aufgabe mit eigenen Worten wieder und warte auf Bestätigung.
2. Prüfe `git status` und den aktuellen Branch. Nie direkt auf `main` arbeiten;
   falls auf `main`: zuerst Branch anlegen.
3. Zieldateien-Check: Verifiziere jede unter „Zieldateien" genannte Datei mit
   Glob/Read gegen den aktuellen `refactor/`-Stand. Bei Abweichung (Datei fehlt,
   Funktion nicht vorhanden, Pfad zeigt auf `alt/`): stoppen und melden, nicht
   raten. `alt/` (Legacy) wird niemals editiert.
4. Baseline messen: `python .\alt\archive\_verify_player_grid.py` einmal VOR der
   Änderung laufen lassen und die Failure-Zahl notieren (Stand 2026-07-11: 32).

## B. AUFGABE (pro Prompt individuell)

- **Kontext:** Was existiert — betroffene Dateien, Funktionen, relevante Lane in
  `docs/TODO_COPILOT_RUNBOOK.md`.
- **Ziel:** Gewünschtes Endverhalten, aus Nutzersicht beschrieben.
- **Constraints:** Was sich nicht ändern darf (deutsche UI-Texte, keine neuen
  Dependencies ohne Freigabe, keine neuen Config-Dateien außerhalb
  `refactor/runtime/settings.py`, …).
- **Zieldateien:** Exakte `refactor/`-Pfade — Pflichtfeld. Keine Kurzformen wie
  „player_grid.py" ohne Verzeichnis.

## C. VERIFIKATION (pro Prompt konkret)

- `python -m py_compile <konkrete Zieldateien>`
- Verifier-Suite erneut laufen lassen: Failures müssen der Baseline aus Schritt
  A4 entsprechen. Bei neuen Failures: stoppen und melden (siehe E).
- Bei Änderungen an Player-Flow, Roomcards, Downloads oder Layout/State:
  Regressionsfall in `alt\archive\_verify_player_grid.py` ergänzen.

## D. ABSCHLUSS-PROZEDUR (wörtlich übernehmen)

1. Doku nachführen:
   - Betroffenen Abschnitt in `docs/TODO_COPILOT_RUNBOOK.md` aktualisieren
     (Status, „Stand"-Notiz mit Datum und Commit-Hash).
   - `docs/TODO.md`-Snapshot aktualisieren (Aktive Lane / Zuletzt erledigt).
2. `git diff` zeigen, Commit-Absicht kurz erklären, auf Freigabe warten.
   Commit-Message: kurzes imperatives Subject (`Add`, `Fix`, `Refactor`).
3. Abschlussbericht in festem Format:
   - **Geändert:** Dateien mit Ein-Satz-Begründung.
   - **Verifikation:** Baseline vs. jetzt (Zahlen nennen).
   - **Offen:** Folgeaufgaben/Nebenbefunde — als neuen Runbook-Eintrag
     vorschlagen, nicht stillschweigend verwerfen.

## E. ABBRUCHREGEL (wörtlich übernehmen)

Bei fehlgeschlagener Verifikation, fehlenden/abweichenden Zieldateien oder
unklarem Scope: stoppen, Zustand dokumentieren (was fertig ist, was offen ist,
welche Frage zu klären ist) und auf Rückmeldung warten. Nicht improvisieren,
keine Ersatzdateien bearbeiten.
