# Proportionaler Review-, Test- und Dokumentationsablauf (PlayerGrid)

Dieser Leitfaden beschreibt die proportionale Prüfung von Änderungen. Direkte
Bearbeitung ist der Standard; spezialisierte Rollen und der Koordinator-Kanal
sind optional, sofern der Nutzer oder eine aufgabenspezifische Regel sie nicht
ausdrücklich verlangt. Die Dispatch-, Handoff- und Gate-Regeln weiter unten
gelten nur, wenn der koordinierte Ablauf verwendet wird.

---

## 1. Standardablauf und optionale Koordination

```mermaid
flowchart TD
    User["👤 Benutzer / Product Owner"] --> Direct["Direkte Bearbeitung (Standard)"]
    Direct --> Scope["Scope klären"]
    Scope --> Implement["Umsetzen"]
    Implement --> Verify["Gezielt verifizieren"]
    Verify --> Review["Diff und Risiken prüfen"]
    Review --> Docs["Betroffene Doku abgleichen"]
    Docs --> Result["Ergebnis und offene Grenzen berichten"]

    User -. "ausdrücklicher Wunsch / Regel" .-> Coordinator["🎯 Koordinator (optional)"]
    Coordinator --> Scope

    subgraph OPTIONAL_ROLES["Optionale Fachrollen"]
        Researcher["🔬 RESEARCHER (researcher)<br/>Sucht: Best Practices, Open Source & APIs"]
        Lateral["⚡ LATERAL-THINKER (lateral-thinker)<br/>Sucht: Radikale Vereinfachung & Out-of-the-Box"]
        Planner["📋 Planer"]
        Dev["💻 Entwickler"]
        Tester["🧪 Tester"]
        Auditor["🔍 Auditor"]
    end

    Coordinator --> OPTIONAL_ROLES
```

---

## 2. Koordinator-Kanal und Rollen bei koordinierter Arbeit

Wenn koordinierte Arbeit gewählt wurde, kommunizieren Planer, Entwickler,
Tester und Auditor ausschließlich über den Koordinator. Der optionale
technische Kanal ist in `tools/governance_dashboard.py` und
`tools/governance_protocol.py` implementiert.

### Protokoll innerhalb des koordinierten Ablaufs

- Dispatches: `.agents/governance/dispatches/*.json`
- Handoffs: `.agents/governance/handoffs/*.json`
- Testaufträge: `.agents/governance/test_requests/*.json`
- Jede Nachricht trägt `channel: "coordinator"`.
- Dispatch-Status folgt `queued -> running -> done` oder `blocked`; ein Dispatch
  ohne Handoff bleibt offen und darf nicht als abgeschlossen gemeldet werden.
- Direkte Datei- oder Chatübergaben zwischen Fachrollen sind nicht zulässig.
- Bei koordinierten Fehlerbehebungen hält der Dispatch Reproduktion,
  Soll-Zustand, Write-Scope und Negativprobe fest.

### 1. Controller (`controller`) — *Ressourcenwächter*

* **Aufgabe:** Aufwand, Budget und Testumfang prüfen; zielgerichtete Prüfungen vor unnötig großen Suiten bevorzugen.
* **Grenze:** Keine Code- oder Teständerungen; meldet Budget- und Fehlerschwellen an den Koordinator.

### 2. Koordinator (`coordinator`) — *Kanal koordinierter Arbeit*

* **Aufgabe:** Anforderungen erfassen, Gates steuern, atomare Dispatches erteilen, Handoffs entgegennehmen und den Benutzer informieren.
* **Schranke:** Führt selbst keine fachlichen Code-Änderungen durch.

### 3. Planer (`implementation-planner`) — *Gate-1-Architekt*

* **Aufgabe:** Anforderungszerlegung, Architektur-Check (Mixin-MRO, Settings, Non-blocking UI) und Erstellung präziser Pläne über einen Koordinator-Dispatch.
* **Schranke:** Darf **keinen Code** unter `src/` oder `tests/` anfassen.

### 4. Entwickler (`code-developer`) — *Der Umsetzer*

* **Aufgabe:** Umsetzung im Produktivcode gemäß freigegebener Spezifikation und exklusivem Dispatch-Scope.
* **Schranke:** Ändert keine Tests oder Doku außerhalb des Dispatch-Scopes und liefert ausschließlich an den Koordinator zurück.

### 5. Tester & Challenger (`test-specialist`) — *Der Prüfer*

* **Aufgabe:** Schreiben und Ausführen echter, unabhängiger Tests unter `tests/` basierend auf dem Koordinator-Dispatch. Adversarial Testing (Rapid-Events, leere Datenmengen, Verbindungsabbrüche).
* **Schranke:** Ändert keinen Produktivcode und liefert Ergebnis, Belege und offene Grenzen ausschließlich an den Koordinator.

### 6. Auditor (`test-audit` / `code-review`) — *Der Forensiker*

* **Aufgabe:** Lesender Check von Diff, Scope, Testqualität, Non-blocking UI, deutscher UI und Settings-Integrität nach dem Tester-Handoff.
* **Schranke:** Keine Code- oder Teständerungen; Urteil ausschließlich an den Koordinator.

---

## 3. Vier proportionale Prüfschritte

### Schritt 1: Scope & Plan (vor Änderungen)

* Änderungsziel, relevante Komponenten und Risiken sind klar.
* Für einfache Änderungen genügt ein passender Scope; einen zusätzlichen
  Plan nicht automatisch anlegen.
* Nur im koordinierten Ablauf hält Gate 1 Änderungsziel, betroffene Dateien,
  Risiken, Abnahmekriterien, Write-Scope und erforderliche Nutzerfreigabe im
  Dispatch fest.

### Schritt 2: Test-Beweis & Verifikation (nach Umsetzung)

* Für die ausdrücklich betroffenen Anforderungen und Einschränkungen
  beobachtbare Endzustände oder nicht automatisiert prüfbare Grenzen benennen.
* Für den geänderten Pfad den erwarteten Erfolg und bei relevanten Fehlermodi
  eine Negativprobe prüfen. Bei UI-Änderungen konkrete sichtbare Zustände,
  Erreichbarkeit und — falls vorgegeben — Layout-Invarianten berücksichtigen.
* Für Codeänderungen zuerst die kleinste passende Prüfung ausführen, zum Beispiel:

  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/path/to/test_target.py -v
  ```

* Bei gemeldeten Regressionen einen Regressionstest möglichst zuerst rot und nach dem Fix grün ausführen. Assertions müssen Eingaben, relevante Übergänge und den tatsächlichen Endzustand prüfen, nicht bloß einen Mock-Aufruf.
* Die vollständige Headless-Suite ist für breite/shared Änderungen, Release-Verifikation oder ausdrücklichen Nutzerwunsch vorgesehen; kleine lokale Änderungen benötigen sie nicht automatisch.
* Bei UI-Änderungen sichtbaren Endzustand prüfen. Roomcards-Web-UI-Änderungen erfordern den realen Playwright-Verifier.
* Erfolg nur für tatsächlich ausgeführte Prüfungen angeben; Skips und nicht abgedeckte Plattformgrenzen nennen.
* Im koordinierten Ablauf wird Gate 2 erst PASS, wenn der Tester-Handoff
  konkrete Eingaben, Zwischenzustände, Seiteneffekte, Endzustände und eine
  passende Negativprobe belegt. Bei direkter Arbeit sind diese Nachweise
  proportional zur Änderung zu erbringen; ein separates Tester-Handoff ist
  nicht erforderlich.

### Schritt 3: Diff- und Risikoprüfung

1. **Keine Hardcoded Outputs:** Keine fest verdrahteten Rückgaben zur Testtäuschung.
2. **Keine Fassaden/Stubs:** Echte funktionale Logik statt Scheinfunktionen.
3. **Keine Testabschwächung:** Keine auskommentierten Assertions oder erhöhten Fehlertoleranzen.
4. **Sinnvolle Testgrenzen:** Keine tautologischen Tests; Mocks für externe Grenzen sind zulässig, wenn produktive Logik, Argumente und beobachtbare Folgen geprüft werden.
5. **Non-blocking UI Thread:** Relevante Event-Handler auf blockierende Warte-/I/O-Aufrufe prüfen; bei UI-Änderungen die passende Laufzeitprüfung ergänzen.
6. **Deutsche UI-Texte:** Alle Fehlermeldungen, Tooltips und Statusanzeigen auf Deutsch.
7. **Single State Store:** Einstellungen ausschließlich in `src/runtime/settings.py` mit `DEFAULT_APP_SETTINGS`.
8. **Auftragstreue:** Änderungen bleiben im angeforderten Scope; erforderliche Tests und direkt betroffene Dokumente werden mitgepflegt.
9. **Koordinator-Kanal (nur bei koordinierter Arbeit):** Rollen kommunizieren
   über Dispatch-/Handoff-Dateien mit `channel: "coordinator"`.
10. **Gate-Reihenfolge (nur bei koordinierter Arbeit):** Kein Auditor-Handoff
    ohne Tester-Handoff; kein Abschluss ohne Auditor-Urteil oder dokumentierte
    Blockade.

**Zusätzliche PlayerGrid-Prüfpunkte:**

* **Mixin-MRO:** Prüfen, ob neue/geänderte Methoden im zuständigen Mixin liegen und nicht durch eine gleichnamige Methode im Klassenkörper von `PlayerGridFlet` überschrieben werden. Gemeinsame Mixin-Abhängigkeiten gehören in `TYPE_CHECKING`-Verträge; Fenster- und Layoutmethoden nach `src/ui/player_window_mixin.py`.
* **Settings-Integrität:** Neue Settings-Keys müssen sowohl in `DEFAULT_APP_SETTINGS` als auch in `normalize_app_settings()` gepflegt sein. Persistente Konfiguration bleibt in `src/runtime/settings.py`.
* **Flet-API und Zustände:** Geänderte Flet-Aufrufe gegen die installierte Version bzw. den Projekt-API-Check prüfen; Event- und Control-Zugriffe auf fehlende/geschlossene Controls absichern.
* **Archiv statt Löschen:** Funktionale, veraltete Module nicht löschen; nur nach `alt/unused_src_<YYYYMMDD>/` verschieben und den Grund sowie Ersatz/Aufrufstellen dokumentieren.

### Produktivcode-Review

Nur im koordinierten Ablauf ist der Auditor-Review ein Pflichtschritt. Er
prüft mindestens den tatsächlichen Diff, Scope, Testqualität, Non-blocking UI,
deutsche UI-Texte und Settings-Integrität. Er ersetzt weder Tests noch
Laufzeitabnahme.

1. **Umfang festlegen:** Standardmäßig den tatsächlichen Diff prüfen. Einen Review des gesamten `src/` nur bei ausdrücklichem Wunsch durchführen und als Baseline-Audit statt Diff-Review kennzeichnen. Vorher `git status`, Diff und anwendbare `CLAUDE.md`-/Projektregeln lesen; fremde Änderungen nicht übernehmen oder zurücksetzen.
2. **Pfade verfolgen:** Bei jedem betroffenen Ablauf Eingabe, Zustandsübergänge, Aufrufargumente, Nebenwirkungen und Fehler-/Abbruchpfad nachvollziehen. Besonders auf Mixin-Auflösung, UI-Loop-Grenzen, Ressourcenfreigabe, Persistenz und erreichbare Call-Sites achten.
3. **Befunde belegen:** Nur konkrete, reproduzierbare oder direkt aus dem Ablauf ableitbare Probleme melden. Jeder Befund nennt Schweregrad, Datei und Zeile, auslösende Bedingung, Auswirkung und gezielte Abhilfe. Vermutungen und nicht geprüfte Grenzen ausdrücklich als solche markieren.
4. **Review von Tests trennen:** Ein Review-Befund ist kein Testnachweis. Für eine reproduzierbare Regression den engsten passenden Test ausführen; wenn ein Test die Fehlerbedingung nicht abdeckt, diese Lücke nennen. Ohne autorisierte Umsetzung nur Befunde berichten, nicht nebenbei Produktivcode ändern.

Schweregrade:

* 🔴 **Kritisch:** realistischer Pfad mit Absturz, Datenverlust, UI-Blockade oder zentraler Funktionsregression.
* 🟡 **Warnung:** nachweisbarer Fehler oder Robustheitsmangel unter benennbaren Bedingungen.
* 🟢 **Hinweis:** nicht-blockierende Qualitätsverbesserung; nicht als Fehler ausgeben.

Kompaktes Befundformat:

```text
[Schweregrad] Pfad:Zeile — Kurzbefund
Bedingung: ...
Auswirkung: ...
Abhilfe: ...
Beleg/Test: ... (oder „nicht ausgeführt“)
```

### Selbstverifikation: Anforderungen in Belege übersetzen

Für eine gezielte Selbstverifikation vor dem Testlauf:

1. **Anforderungen erfassen:** Nur ausdrücklich genannte Anforderungen und Einschränkungen aufnehmen; keine Annahmen als Abnahmekriterien ausgeben.
2. **Prüfoberfläche bestimmen:** Geänderte Funktion bzw. UI-Pfad sowie Erfolg, relevanten Negativpfad und beobachtbaren Endzustand benennen. Für jede Anforderung einen konkreten Testfall oder eine offene manuelle Prüfung festlegen.
3. **Gezielt ausführen:** Vorhandene Tests bevorzugen; fehlende Regressionen in den passenden Dateien unter `tests/` ergänzen. Für Python ausschließlich `.\.venv\Scripts\python.exe` verwenden. Test-Hilfscode nicht in Produktivmodule einbetten; temporäre Verifikationsdateien nach Gebrauch entfernen.
4. **Echte Belege erfassen:** Codeänderungen erhalten eine gezielte passende
   Verifikation; reine Dokumentationsänderungen benötigen keine Produkttests.
   Wenn ein maschinenlesbarer Nachweis ausdrücklich verlangt oder als
   Testartefakt erzeugt wird, muss er die tatsächlich ausgeführten Fälle mit
   Zeitstempel und `[PASS]`/`[FAIL]`/`[ERROR]` ausweisen. Ein Gesamtergebnis
   `[RESULT] ALL PASS` ist nur bei vollständig bestandenen Fällen zulässig.
   Ausgaben nicht nachträglich ergänzen oder aus Codeinspektion ableiten.
   Hilfscode bleibt test-only und wird nicht in Produktivmodule eingebettet.
5. **Grenzen ausweisen:** Nicht automatisiert prüfbare Desktop-, Netzwerk-, Hardware- oder Plattformbedingungen ausdrücklich als offen nennen. Ein Headless-Test belegt keine reale Fenster-/Systemabnahme.

Eine kompakte Fallliste kann so geführt werden:

```text
Anforderung/Einschränkung | Testfall | Beobachteter Endzustand | Ergebnis / offene Grenze
```

### Schritt 4: Dokumentationsabgleich (vor Abschluss)

**Ziel:** Soll-Anforderungen, aktueller Ist-Stand und Änderungshistorie getrennt halten. Der Bearbeiter prüft den finalen Code- und Test-Diff und aktualisiert nur direkt betroffene Dokumente.

1. **Soll und Ist trennen:**
   - `docs/active/FUNKTIONALE_ANFORDERUNGEN.md` ist die maßgebliche Quelle für gewünschtes Verhalten und offene Produktanforderungen. Ein Haken bedeutet: erfüllt und nachgewiesen.
   - Den aktuellen Ist-Stand aus dem implementierten Code und den tatsächlich ausgeführten Tests ableiten, nicht aus älteren TODOs, Changelogs oder Entwurfsplänen.
   - `docs/active/TODO.md` hält offene Arbeit und den aktuellen Meilenstein fest; erledigt-Markierungen müssen zu Code und Nachweis passen.
2. **Changelog nur für belegte Änderungen:** `docs/active/RECENT_CHANGES.md` beschreibt tatsächliche Änderungen. Vor einem Commit darf der Commit-Hash fehlen; geplante oder nicht umgesetzte Änderungen nicht als erledigt eintragen.
3. **Entwürfe kennzeichnen:** Pläne in `docs/active/` oder `docs/architecture/` als Entwurf, teilweise umgesetzt oder abgeschlossen kennzeichnen. Veraltete Zielbeschreibungen aktualisieren oder ausdrücklich als historisch/nicht umgesetzt markieren.
4. **Testbelege reproduzierbar halten:** Bei neuen Testergebnissen exakten Befehl, Datum, Ergebnis und gegebenenfalls übersprungene Tests nennen. Collection ist kein bestandener Testlauf; ältere Läufe belegen keine späteren Änderungen. Manuelle, externe und plattformabhängige Grenzen ausdrücklich nennen.
5. **Nur betroffene Dokumente pflegen:** Keine vollständigen Statusdetails redundant kopieren. Übersichten verlinken auf die maßgebliche Spezifikation oder den Nachweis. Bei geänderten Anforderungen deren Status und direkt abhängige Übersichten konsistent halten.
6. **Abschlussprüfung:** `git diff` einschließlich Dokuänderungen lesen, `git diff --check` ausführen und nach veralteten Aussagen suchen, die durch den Code-Diff berührt wurden. Ungeklärte Abweichungen als offen berichten, nicht stillschweigend auf erledigt setzen.

**Abschlussnotiz:** Bei koordinierten Änderungen nennt das Handoff
`Doku geprüft: <Dateien oder keine>`, `Testbeleg: <Befehl, Datum, Ergebnis>`
und `Offene Dokumentations-/Verifikationspunkte: <Liste oder keine>`.

---

## 4. Dispatch- und Handoff-Protokoll (nur bei koordinierter Arbeit)

Jede koordinierte Änderung folgt diesem Schema:

### Dispatch (Koordinator -> Fachrolle)

```markdown
# DISPATCH: [Rollenname]
- **Ziel**: [Genaue Aufgabenstellung]
- **Exklusiver Write-Scope**: [Liste der erlaubten Dateien]
- **Explizite Verbote**: [z.B. keine Tests anfassen / kein src/ anfassen]
- **Erwartetes Handoff**: [Was muss zurückgeliefert werden?]
- **Doku-Abgleich**: [Direkt betroffene Dokumente; falls keine, ausdrücklich „keine“]
- **Testbeleg**: [Exakter Befehl, Datum, Ergebnis; Skips und offene Plattformgrenzen nennen]
```

### Handoff (Fachrolle -> Koordinator)

```markdown
# HANDOFF: [Rollenname]
- **Status**: [DONE / BLOCKED]
- **Bearbeitete Dateien**: [Exakt eingehaltene Write-Scope-Dateien]
- **Beweis / Ausgaben**: [py_compile-Check, pytest-Log, Diff-Zusammenfassung]
- **Doku geprüft**: [Direkt betroffene Dokumente oder „keine“]
- **Testbeleg**: [Exakter Befehl, Datum, Ergebnis und gegebenenfalls Skips]
- **Offene Doku-/Verifikationspunkte**: [Liste oder „keine“]
- **Offene Punkte / Risiken**: [Eventuelle Beobachtungen für Folge-Gates]
```

### Abgeschlossener Koordinator-Handoff — 2026-11-07

```markdown
# HANDOFF: Koordinator — Roomcards-Web-UI und Player-Stabilität
- **Status**: DONE
- **Write-Scope**: `src/roomcards/web/**`, `src/roomcards/web_api.py`,
  `src/player/**`, `src/ui/**`, zugehörige Playback-/Web-Tests sowie die
  direkt betroffenen aktiven Dokumente; `settings.py`, `core.py` und
  Startskripte blieben unverändert.
- **Ergebnis**: Roomcards-Tab-/Preview-Races, Filter-/Responsive-Probleme und
  Activity-Latenz behoben. Seek-/Snapshot-, Stall-, Reconnect-, Reload-,
  Minimierungs-, Growing-File- und lokale Handoff-Pfade stabilisiert;
  synchroner Netzwerk-Fallback auf dem Flet-UI-Thread entfernt.
- **Doku geprüft**: `FUNKTIONALE_ANFORDERUNGEN.md`, `UMSETZUNGSPLAN.md`,
  `TODO.md`, `RECENT_CHANGES.md`.
- **Testbeleg**:
  `.\.venv\Scripts\python.exe -m pytest tests\roomcards -q` → 50 passed;
  `.\.venv\Scripts\python.exe -m pytest tests\player -q` → 143 passed;
  `.\.venv\Scripts\python.exe .\tests\run_headless_checks.ps1` → alle vier
  Checkpoints PASS; zusätzlich `verify_web_ui.py`, `verify_player_grid.py`,
  `node --check src\roomcards\web\static\app.js` und `git diff --check`
  erfolgreich.
- **Offene Punkte / Risiken**: Echte Flet-/MPV-/Live-Stream-Abnahme, manuelle
  Abnahme der vergrößerten Web-Roomcards und Keep/Delete-Fensterabschluss im echten
  Flet-Produktionspfad bleiben offen.
```

## 5. Technische Umsetzung des optionalen Koordinator-Kanals

### Zuständige Dateien

| Bereich | Datei | Verantwortung |
| --- | --- | --- |
| Leitstand | `tools/governance_dashboard.py` | Flet-Leitstand, Dispatch-Erstellung und Koordinator-Testaufträge |
| Protokoll | `tools/governance_protocol.py` | Persistenz, Statusübergänge, Scope- und Evidence-Gates |
| Regressionen | `tests/test_governance_protocol.py` | Tests für Kanal, Statusfolge, Pflichtbelege und Scope-Grenzen |
| Prozessregeln | `.agents/rules/playergrid_core_rules.md` | Verbindlicher Projektstandard |
| Rollenregeln | `.agents/skills/coordinator/SKILL.md` | Koordinator, Gates und Handoff-Vertrag |

### Persistente Daten

Das Protokoll legt keine neue Konfigurationsdatei an. Es verwendet ausschließlich
den Governance-Arbeitsbereich:

```text
.agents/governance/
├── dispatches/
├── handoffs/
└── test_requests/
```

Jede JSON-Datei enthält den Kanal `coordinator`. Dispatches enthalten mindestens
Empfänger, Aufgabe, Write-Scope, Verbote, Modellbudget, Status,
`handoff_required: true` und die Handoff-Referenz. Handoffs enthalten Status,
Belege, geänderte Dateien, Notizen und die Dispatch-ID. Testaufträge enthalten
ein allowlistetes Ziel, den konkreten Befehl und ihren Laufstatus.

### Technische Gates

1. `create_dispatch(...)` lehnt leere Aufgaben, unbekannte Rollen und ungültige
   Rollen-Scopes ab.
2. `start_dispatch(...)` erlaubt ausschließlich den Übergang von `queued` nach
   `running`.
3. `record_handoff(...)` akzeptiert ausschließlich laufende Dispatches,
   `done`/`blocked`, mindestens einen Beleg und Dateien innerhalb des
   freigegebenen Write-Scopes.
4. `execute_test_request(...)` führt nur allowlistete Testziele aus und markiert
   `queued -> running -> passed/failed`; blockierende Testprozesse laufen im
   Dashboard über `page.run_task` und `asyncio.to_thread` außerhalb des
   UI-Handlers.

### Bewusst offene Grenzen

- Das Dashboard persistiert und prüft lokale Dispatches, startet aber keine
  externen Copilot-Agenten- oder Subagent-Prozesse.
- Die Rollenanzeige im Dashboard enthält weiterhin statische Beispieltexte;
  eine vollständige Ansicht der letzten persistenten Dispatches, Handoffs und
  Gate-Zustände ist noch nicht implementiert.
- Nutzerfreigaben für Gate 1 und Gate 3 werden derzeit im Dispatch-/Handoff-
  Nachweis dokumentiert, aber nicht durch einen separaten digitalen
  Signaturmechanismus erzwungen.
- Ein grüner Governance-Test beweist den lokalen Kanal; er ersetzt keine reale
  Flet-, Browser-, Desktop-, Netzwerk- oder Live-Stream-Abnahme.

### Historischer Nachweis des Koordinator-Kanals (2026-11-07)

Ausgeführt am 2026-11-07:

```text
.\.venv\Scripts\python.exe -m pytest tests\test_governance_protocol.py -q
6 passed
git diff --check
PASS
```

Der Testlauf deckt den Koordinator-Kanal, `queued -> running -> done`,
Pflichtbelege, Scope-Verletzungen und allowlistete Testausführung ab.
