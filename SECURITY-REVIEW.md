# Roomcards Web UI security review

## Architektur

Die Roomcards-Web-UI wird von einem Flask-Backend bereitgestellt. Das Frontend lädt die HTML-/JavaScript-Oberfläche und kommuniziert über JSON-API-Routen mit dem Backend. Im eingebetteten Modus leitet das Backend Aktionen an Callbacks des laufenden Players weiter; im Standalone-Modus landen sie in einer Inbox-Datei. Vorschauen werden über eigene Streaming-Routen ausgeliefert. Der Webserver bindet standardmäßig an `127.0.0.1:8001`.

## Routen und Schnittstellen

| Route | Methoden | Zweck |
|---|---|---|
| `/`, `/static/<path>` | GET | Oberfläche und Assets |
| `/api/config` | GET | Frontend-Konfiguration und Tags |
| `/api/rooms` | GET | Räume und Filter |
| `/api/favorites` | GET, POST | Favoriten lesen und ändern |
| `/api/open-room` | POST | Raum öffnen oder Download starten |
| `/api/settings` | GET, POST | Web-Filtereinstellungen |
| `/api/download-dir` | GET, POST | Download-Verzeichnis lesen und setzen |
| `/api/window-size` | GET, POST | Fenstergröße lesen und speichern |
| `/preview/<room_id>` | GET | MJPEG-Vorschau |
| `/preview-tab/<room_id>` | GET | HTML-Seite für eine Vorschau |
| `/preview-video/<room_id>` | GET | MP4-Vorschau |

Flask ergänzt bei den genannten GET-/POST-Routen die üblichen HEAD-/OPTIONS-Methoden.

## Befunde

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | ⚪ LOW | `src/roomcards/web_server.py` | — | Die schreibenden API-Routen haben keine Authentifizierung und vertrauen auf die standardmäßige Loopback-Bindung. Bei externem Binding könnten lokale Aktionen, Einstellungen und Download-Ziele ohne Schutz geändert werden. Vor einer solchen Freigabe Authentifizierung sowie Origin-/CSRF-Schutz ergänzen. | 8/10 |

Im geprüften Web-App-Code wurden keine weiteren bestätigten Sicherheitslücken oder konkreten Bugs festgestellt. Die Vorschauseite escaped die Room-ID für HTML und URL; Thumbnail-URLs werden als Bild-`src` verwendet.

## Prüfgrenzen

Der Review war statisch; Tests und Browserläufe wurden nicht ausgeführt. Externes Binding, reale Browserinteraktionen und Verhalten beim Zugriff auf externe Websites wurden nicht verifiziert. Das bedingte Risiko oben hängt davon ab, dass die Loopback-Bindung geändert oder anderweitig nach außen freigegeben wird.
