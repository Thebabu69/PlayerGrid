# Aktive Dokumentation (`docs/active/`)

In diesem Ordner befinden sich die maßgeblichen Spezifikations-, Planungs- und Steuerungsdateien für das PlayerGrid-Projekt:

* **[FUNKTIONALE_ANFORDERUNGEN.md](FUNKTIONALE_ANFORDERUNGEN.md)**  
  Maßgebliche Soll-Spezifikation aller Anforderungen (`FA-*`) und Nutzerentscheidungen. Umsetzungsstatus und Testbelege werden gegen den tatsächlichen Code geprüft; diese Datei ist kein Ersatz für aktuelle Testprotokolle.
* **[TODO.md](TODO.md)**
  Kompakter Status- und Cockpit-Überblick (aktiver Meilenstein, offene Aufgaben, nächste Phasen); keine eigenständige Quelle für technische Ist-Details.
* **[RUNBOOK_REVIEW_AND_TESTING.md](RUNBOOK_REVIEW_AND_TESTING.md)**  
  Proportionaler Prüfablauf; direkte Bearbeitung ist Standard. Der
  Koordinator-Kanal und seine Dispatch-/Handoff-Regeln sind optionale Abläufe.
  Der technische Kanal liegt in [`tools/governance_dashboard.py`](../../tools/governance_dashboard.py)
  und [`tools/governance_protocol.py`](../../tools/governance_protocol.py); seine Regressionen
  stehen in [`tests/test_governance_protocol.py`](../../tests/test_governance_protocol.py).
* **[RECENT_CHANGES.md](RECENT_CHANGES.md)**  
  Chronologische Historie tatsächlich umgesetzter Änderungen; geplante Punkte gehören in Pläne/TODO und nicht als abgeschlossene Änderung hierher.
* **[UMSETZUNGSPLAN.md](UMSETZUNGSPLAN.md)**  
  Autoritativer Entwicklungsplan: Schritte 0 bis 12, Nachweise und noch offene externe Abnahmen.
* **[DEAD_ENDS.md](DEAD_ENDS.md)**
  Bewahrte Fehlversuche und Schutzideen; keine Ersatzquelle für aktuelle Anforderungen.
* **[KONSOLIDIERTER_KORREKTUR_UND_UMSETZUNGSPLAN.md](KONSOLIDIERTER_KORREKTUR_UND_UMSETZUNGSPLAN.md)**
  Konsolidierte aktive Quelle für Debugging-Befunde, notwendige Verbesserungen,
  Umsetzungsreihenfolge, Verifikation und Abnahmelücken.

Der frühere Referenzvergleich mit `Gridplayer-main/` wurde nach Übernahme der
noch offenen Verbesserungsarbeiten ins
[Archiv](../archive/20261125_konsolidierung/README.md) verschoben. Er ist eine
historische Entscheidungsquelle; der konsolidierte Korrektur- und
Umsetzungsplan ist für die verbleibenden Arbeiten maßgeblich.

Themenbezogene Betriebsabläufe stehen ergänzend unter
[Playbooks](../playbooks/README.md); sie ersetzen weder Anforderungen noch den
allgemeinen QA-Ablauf.

---

*Hinweis: Historische oder abgelöste Arbeitspläne, Statusboards, Audit-Protokolle und
nicht übernommene Ideen befinden sich im
[`Dokumentationsarchiv`](../archive/20261027_documentation_cleanup/README.md).
Detaillierte Modulstruktur steht unter
[`docs/reference/FILE_STRUCTURE.md`](../reference/FILE_STRUCTURE.md).*
