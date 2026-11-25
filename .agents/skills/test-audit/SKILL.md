---
name: test-audit
description: Systematisches Prüfen, Auditieren und Bereinigen von bestehenden und neuen Testfällen (Aktualität, Eignung, Notwendigkeit, Stabilität) im PlayerGrid-Projekt.
---

# Test-Audit Skill für PlayerGrid

Dieser Skill dient der systematischen Überprüfung der Test-Suite vor und während Änderungen am Codebase.

## 4-Dimensionen-Prüfkatalog für jeden Testfall

| Dimension | Prüffrage | Maßnahme bei Abweichung |
| :--- | :--- | :--- |
| **1. Aktualität** | Entspricht die Test-Erwartung den aktuellen Anforderungen ([`FUNKTIONALE_ANFORDERUNGEN.md`](../../docs/active/FUNKTIONALE_ANFORDERUNGEN.md), Stand 08.10.) oder prüft er überholtes Alt-Verhalten (z. B. Slot-Swap statt Links-Shift, Warteschlange statt unbegrenzt)? | Veraltete Erwartung anpassen oder Test refaktorisieren. |
| **2. Eignung** | Deckt der Test das reale Verhalten ab oder ist er durch übermäßiges Mocking wirkungslos? Fängt er Regressionen und Grenzfälle (z. B. 6 Streams, ungleiche Längen, Schließen von Zwischenslots) sicher ab? | Mock-Tiefe reduzieren, reale Kontrollflüsse / Randfälle prüfen. |
| **3. Notwendigkeit** | Ist der Test redundant zu anderen Tests oder verwaist? Testet er Implementierungsdetails statt Verhalten? | Redundanzen zusammenführen, irrelevante Implementierungsdetail-Tests auf Verhaltensprüfungen umstellen. |
| **4. Stabilität & Plattform** | Funktioniert der Test zuverlässig auf Windows (z. B. `tasklist`-Encoding, async event loops, Subprozess-Cleanup ohne hängende Prozesse)? | Encoding (`errors='replace'`), Timeouts und saubere TearDowns einbauen. |

## Audit-Workflow vor jedem Umsetzungsschritt

1. **Bestandsaufnahme:** Alle Testfunktionen lokalisieren, die die zu ändernde Funktionalität aufrufen (z. B. in `tests/test_*.py` und `tests/verify_player_grid.py`).
2. **Soll-Abgleich:** Prüfung gegen `FUNKTIONALE_ANFORDERUNGEN.md`.
3. **Klassifizierung:**
   - 🟢 *Valide & aktuell:* Beibehalten.
   - 🟡 *Anpassungsbedürftig:* Erwartung auf neues Soll-Verhalten umschreiben (Red-Phase).
   - 🔴 *Obsolet / Falsch:* Veraltete Assertionen entfernen und durch zielgerichtete Verifikationstests ersetzen.
4. **Verifikation:** Test-Ausführung mit `.\.venv\Scripts\python.exe -m pytest <test_file>` bzw. `.\.venv\Scripts\python.exe .\tests\verify_player_grid.py`.
