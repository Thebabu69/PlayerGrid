# Governance-Übersicht: optionale Rollen und proportionale Qualitätssicherung

Dieses historische Dokument wurde durch das aktuelle [Review- und Test-Runbook](../../active/RUNBOOK_REVIEW_AND_TESTING.md) ersetzt. Es beschreibt optionale Fachrollen und ein verhältnismäßiges Prüfmodell; maßgeblich sind die aktuellen Regeln und das Runbook.

## 1. Standardablauf

```mermaid
flowchart TD
    User["👤 Nutzerauftrag"] --> Scope["Scope und Risiken klären"]
    Scope --> Implement["Umsetzung und Regressionstest<br/>(Red-before-Green, wenn praktikabel)"]
    Implement --> Verify["Passende Verifikation"]
    Verify --> Review["Diff- und Risikoprüfung"]
    Review --> Docs["Dokumentationsabgleich"]
    Docs --> Handoff["Ergebnis und offene Grenzen berichten"]
    Scope -. "nur bei ausdrücklichem Wunsch" .-> Roles["Optionale Fachrollen"]
```

Die direkte, end-to-end Bearbeitung ist der Normalfall. Spezialisierte Rollen sind Hilfen für ausdrücklich angeforderte Workflows und kein vorgeschriebener Dispatch. Anweisungen zu Delegation, Nutzerzustimmung und Dateibereichen richten sich nach den übergeordneten Projektregeln.

## 2. Optionale Rollen

| Rolle | Abgegrenzter Beitrag | Wichtige Grenze |
| :--- | :--- | :--- |
| `implementation-planner` | Zerlegt komplexe Vorhaben in Schritte und Risiken | Schreibt keine Produktiv- oder Testdateien |
| `code-developer` | Implementiert den freigegebenen Produktionscode | Ändert als spezialisierte Rolle keine Tests; darf bestehende Tests zur Verhaltensklärung lesen |
| `test-specialist` | Ergänzt/prüft Tests und Regressionen | Ändert keinen Produktivcode |
| `code-review` / `test-audit` | Prüft Diff bzw. Testqualität lesend | Nimmt keine Codeänderungen vor |
| `coordinator` | Organisiert einen ausdrücklich gewünschten Rollenworkflow | Ersetzt nicht die Nutzerfreigabe bei offenen Produktentscheidungen und erzwingt keine Blindheit |
| `controller` | Hilft bei Budget- und Umfangsbegrenzung | Keine verpflichtende Freigabeinstanz |

Wenn getrennte Rollen eingesetzt werden, beschränkt sich jede Rolle auf ihren definierten Dateibereich. Ein Entwickler muss Tests nicht verborgen werden; die gemeinsame Sicht auf Anforderungen, Tests und Fehlerbelege unterstützt Red-before-Green und Ursachenklärung.

## 3. Vier proportionale Prüfschritte

### Schritt 1: Scope und Plan

- Änderungsziel, betroffene Bereiche und Risiken verstehen.
- Einen ausführlichen Plan bzw. eine zusätzliche Nutzerfreigabe nur dann einholen, wenn eine wesentliche Produkt-/Architekturentscheidung offen ist oder der Auftrag den Scope nicht eindeutig autorisiert.
- Für eindeutige, kleine Aufträge sind kein separates Planungsdokument und kein zusätzliches Gate nötig.

### Schritt 2: Verifikation passend zum Risiko

- Zuerst die kleinste Prüfung ausführen, die das geänderte Verhalten tatsächlich abdeckt.
- Regressionstests nach Möglichkeit vor dem Fix fehlschlagen lassen und danach erneut ausführen.
- Die vollständige Headless-Suite für breite oder gemeinsam genutzte Änderungen, Release-Verifikation oder auf ausdrücklichen Wunsch ausführen.
- Bei sichtbaren UI-Änderungen den erreichbaren Endzustand prüfen; für die Roomcards-Web-UI den echten Playwright-Verifier verwenden.
- Exakten Befehl, Ergebnis, Skips und offene Plattformgrenzen berichten. Collection allein ist kein Testbeweis.

### Schritt 3: Diff- und Testqualitätsprüfung

1. Keine fest verdrahteten Rückgaben, Fassaden oder Stubs, die reale Funktionalität ersetzen.
2. Keine auskommentierten Assertions oder abgeschwächten Erwartungen, um Tests grün zu bekommen.
3. Keine tautologischen Tests, die nur einen konfigurierten Mock-Rückgabewert erneut bestätigen.
4. Mocks sind für externe Grenzen wie Netzwerk, Prozesse, Zeit oder nicht verfügbare UI-Laufzeit zulässig, wenn die produktive Logik, tatsächliche Argumente und beobachtbare Folgen geprüft werden.
5. UI-Arbeit bleibt non-blocking und wahrt deutsche UI-Texte.
6. Neue Einstellungen werden sowohl in `DEFAULT_APP_SETTINGS` als auch in `normalize_app_settings()` registriert.
7. Geänderte Dateien bleiben im angeforderten Scope; direkt erforderliche Tests und Dokumentation werden mitgepflegt.

### Schritt 4: Dokumentationsabgleich

- Soll-Anforderungen, Code-Ist-Stand und Änderungshistorie getrennt halten.
- Nur direkt betroffene Dokumente aktualisieren; keine redundanten Statuskopien erzeugen.
- Erledigt-Markierungen durch den Code und tatsächlich ausgeführte Tests belegen.
- Pläne als Entwurf, teilweise umgesetzt oder abgeschlossen kennzeichnen; veraltete Zielbeschreibungen aktualisieren oder als historisch markieren.
- `git diff --check` ausführen und geänderte Aussagen gegen den Code-Diff prüfen.

## 4. Optionales Übergabeformat

Nur wenn eine Rollenübergabe ausdrücklich genutzt wird:

```markdown
### DISPATCH
- Ziel:
- Erlaubte Dateien:
- Grenzen:
- Erwartetes Ergebnis:
- Passende Verifikation:

### HANDOFF
- Status:
- Bearbeitete Dateien:
- Ausgeführter Befehl und Ergebnis:
- Dokumentation geprüft:
- Offene Risiken/Plattformgrenzen:
```
