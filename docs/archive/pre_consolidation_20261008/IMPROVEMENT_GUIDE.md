# Brides Leitfaden

Dieses Dokument beschreibt das Vorgehen und die wichtigsten Hinweise für das **Brides** Feature innerhalb von PlayerGrid.

## Überblick

- **Zweck:** Unterstützung von multi‑Stream‑Einbindungen für Bridal‑Events.
- **Hauptfunktionen:**
  - Laden mehrerer Stream‑URLs gleichzeitig.
  - Graceful‑Shutdown bei Beenden der Anwendung.
  - Fortschrittsanzeige für aktive Downloads.

## Nutzung

1. Streams über das **Add‑Source**‑Feld hinzufügen (URLs müssen mit `.m3u8` enden).
2. Beim Starten des Downloads wird ein Fortschrittsbalken im Download‑Panel angezeigt.
3. Beim Schließen des Fensters wird `stop_all()` aufgerufen, das alle laufenden Downloads sauber beendet.

## UI‑Hinweise (Deutsch)

- **Button‑Beschriftungen:** „Einklappen“, „Ausklappen“, „Download starten“.
- **Fehlermeldungen:** Werden in deutscher Sprache angezeigt und enthalten klare Anweisungen.

## Erweiterungen

- Optional kann das `brides`‑Modul um weitere Quellen‑Typen erweitert werden.
- Integration von **Benutzer‑Feedback** über ein Dialog‑Fenster ist vorgesehen.

---

_Dieses Dokument dient als Ausgangspunkt und kann nach Bedarf erweitert werden._
