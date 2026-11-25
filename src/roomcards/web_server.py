"""Roomcards Web Server - Flask-basiert."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable
from urllib.request import urlopen

# Modul-globaler Zustand: der Flask-`app`-Import in web_api.py ist ohnehin
# ein Singleton (ein Prozess kann nur einmal auf einem Port lauschen) — die
# Idempotenz gehoert deshalb hierher statt in jeden Aufrufer einzeln.
_embedded_server_started = False
_opened_browser_urls: set[str] = set()


def _wait_for_http_server(host: str, port: int) -> None:
    """Wartet kurz auf eine echte HTTP-Antwort des gestarteten Webservers.

    Input:
        host (str): Hostname oder IP-Adresse des Servers (z. B. '127.0.0.1').
        port (int): Portnummer, auf der der Server lauscht.

    Was passiert:
        1. Prüfung / Validierung: Sendet via urlopen wiederholt HTTP-GET-Anfragen an 'http://<host>:<port>/'.
        2. Kernverarbeitung / Logik / Seiteneffekte: Führt bis zu 30 Versuche mit 250 ms Pause aus, bis ein HTTP-Statuscode zwischen 200 und 499 zurückgegeben wird.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Beendet die Schleife bei erfolgreicher HTTP-Antwort; wirft einen OSError, wenn nach Ablauf aller Versuche keine Antwort erhalten wurde.

    Output:
        None: Keine Rückgabe.
    """
    last_error: OSError | None = None
    for _ in range(30):
        try:
            with urlopen(f"http://{host}:{port}/", timeout=0.5) as response:
                if 200 <= response.status < 500:
                    return
        except OSError as exc:
            last_error = exc
            time.sleep(0.25)
    raise OSError(
        f"Roomcards-Web-Server auf http://{host}:{port} antwortet nicht"
    ) from last_error


def get_web_assets_path() -> Path:
    """Ermittelt den absoluten Dateipfad zum Verzeichnis der Roomcards-Web-Assets (HTML, CSS, JS).

    Input:
        Keine.

    Was passiert:
        1. Prüfung / Validierung: Bildet den Pfad ausgehend von RESOURCE_DIR zu 'src/roomcards/web'.
        2. Kernverarbeitung / Logik / Seiteneffekte: Überprüft mit exists(), ob das Verzeichnis im Dateisystem vorhanden ist.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das gefundene Path-Objekt zurück, oder wirft FileNotFoundError, falls die Web-Assets fehlen.

    Output:
        Path: Absoluter Pfad zum Web-Asset-Verzeichnis.
    """
    from src.runtime.core import RESOURCE_DIR

    assets_path = RESOURCE_DIR / "src" / "roomcards" / "web"
    if assets_path.exists():
        return assets_path

    raise FileNotFoundError(
        f"Roomcards-Web-Assets nicht gefunden: {assets_path}. "
        "Stelle sicher, dass src/roomcards/web/ existiert."
    )


def _register_index_route(app) -> None:
    """Registriert die Startseiten-Route (/) und den Pfad zu statischen Web-Assets (CSS, JS) in Flask.

    Input:
        app (Flask): Die Flask-Anwendungsinstanz, an der die Routen registriert werden sollen.

    Was passiert:
        1. Prüfung / Validierung: Ermittelt das Web-Assets-Verzeichnis via get_web_assets_path() und fängt eventuelle FileNotFoundError ab.
        2. Kernverarbeitung / Logik / Seiteneffekte: Setzt app.static_folder auf das Unterverzeichnis 'static' und registriert die Route '/' für die Hilfsfunktion serve_index(), falls noch nicht registriert.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Schließt die Registrierung ab oder bricht bei fehlenden Assets mit einer Konsolenwarnung ab.

    Output:
        None: Keine Rückgabe.
    """
    try:
        assets_path = get_web_assets_path()
    except FileNotFoundError as e:
        print(f"[WARN] {e}", file=__import__("sys").stderr)
        return

    # Flask(__name__) zeigt mit seinem Standard-Statikordner auf
    # src/roomcards/static — dieses Verzeichnis existiert nicht. Ohne die
    # Korrektur liefern /static/style.css und /static/app.js 404, die Seite
    # bleibt also ohne Gestaltung und ohne Logik.
    app.static_folder = str(assets_path / "static")

    # send_file ist eine Funktion aus flask, keine Methode am App-Objekt.
    from flask import send_file

    if "serve_index" in app.view_functions:
        return

    @app.route("/")
    def serve_index():
        """Liefert die zentrale index.html der Roomcards-Web-Oberfläche aus.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Greift auf den ermittelten Pfad zu index.html im Asset-Ordner zu.
            2. Kernverarbeitung / Logik / Seiteneffekte: Ruft send_file auf, um die HTML-Datei an den HTTP-Client zu übertragen.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das Flask-Response-Objekt mit dem HTML-Inhalt zurück.

        Output:
            Response: Flask-Response mit dem Inhalt der Datei index.html.
        """
        return send_file(assets_path / "index.html")


def run_web_server(
    port: int = 8001,
    host: str = "127.0.0.1",
    roomcard_feed_url: str | None = None,
) -> None:
    """Startet den Roomcards-Web-Server im Standalone-Modus (Flask, blockierend).

    Input:
        port (int): Der HTTP-Port für den Webserver (Standard: 8001).
        host (str): Die Host-Adresse oder IP, an die gebunden wird (Standard: '127.0.0.1').
        roomcard_feed_url (str | None): Optionale benutzerdefinierte Roomcard-Feed-URL.

    Was passiert:
        1. Prüfung / Validierung: Importiert die Flask-App und registriert die Index- und Statik-Routen über _register_index_route().
        2. Kernverarbeitung / Logik / Seiteneffekte: Konfiguriert das Werkzeug-Logging und startet den Server via app.run() mit threaded=True für parallele MJPEG-Streams.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Blockiert bis zum Beenden des Prozesses oder Benutzerabbruch (Ctrl+C).

    Output:
        None: Keine Rückgabe.
    """
    from src.roomcards.web_api import app

    _register_index_route(app)

    import logging
    import os
    if not os.environ.get("PLAYERGRID_VERBOSE"):
        logging.getLogger("werkzeug").setLevel(logging.ERROR)

    print(f"[INFO] Roomcards Web Server läuft auf http://{host}:{port}")
    # threaded=True ist hier Pflicht, nicht Optimierung: /preview/<room> haelt
    # die Verbindung fuer einen laufenden MJPEG-Stream offen (siehe
    # web_api.py::preview_stream). Ohne threaded=True bedient Werkzeugs
    # Dev-Server nur einen Request gleichzeitig - eine einzige offene
    # Preview-Verbindung blockiert dann jeden weiteren Request (/, /api/*,
    # /static/*) fuer die Lebensdauer des Streams. Gefunden 2026-08-19: die
    # Roomcards-Web-UI haengt komplett (leere schwarze Seite, keine Buttons
    # reagieren), sobald mindestens ein sichtbarer Room favorisiert ist - s.
    # Kommentar bei app.js::createRoomcard() zum zugehoerigen Frontend-Anteil
    # des Bugs.
    app.run(host=host, port=port, debug=False, use_reloader=False, threaded=True)


def start_web_server_embedded(
    port: int = 8001,
    host: str = "127.0.0.1",
    on_open_room: Callable[[str, dict], None] | None = None,
    on_download_room: Callable[[str, dict], None] | None = None,
) -> threading.Thread | None:
    """Startet den Roomcards-Web-Server eingebettet in einem Daemon-Thread innerhalb des laufenden Player-Prozesses.

    Input:
        port (int): Der HTTP-Port für den Webserver (Standard: 8001).
        host (str): Die Host-Adresse oder IP, an die gebunden wird (Standard: '127.0.0.1').
        on_open_room (Callable[[str, dict], None] | None): Callback für das Öffnen eines Raums im Player.
        on_download_room (Callable[[str, dict], None] | None): Callback für das Starten eines Raum-Downloads.

    Was passiert:
        1. Prüfung / Validierung: Aktualisiert die Callbacks via set_callbacks(). Wurde der Server im Prozess bereits gestartet (_embedded_server_started), wird sofort None zurückgegeben. Führt einen Socket-Bind-Check durch, um Port-Konflikte vor dem Thread-Start synchron abzufangen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Registriert die Index-Routen, startet einen Hintergrund-Thread mit app.run(threaded=True) als Daemon und wartet mit _wait_for_http_server() auf Erreichbarkeit.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Setzt _embedded_server_started auf True und gibt das Thread-Objekt zurück. Wirft OSError bei Port-Konflikten oder Timeouts.

    Output:
        threading.Thread | None: Der gestartete Hintergrund-Thread oder None, falls der Server bereits lief.
    """
    global _embedded_server_started
    from src.roomcards.web_api import app, set_callbacks

    set_callbacks(on_open_room=on_open_room, on_download_room=on_download_room)
    if _embedded_server_started:
        return None

    import socket

    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind((host, port))
    except OSError as exc:
        raise OSError(f"Port {port} auf {host} ist bereits belegt: {exc}") from exc
    finally:
        probe.close()

    _register_index_route(app)

    # threaded=True: siehe ausfuehrlicher Kommentar bei run_web_server() oben
    # (gleicher Bug, embedded statt Standalone-Prozess).
    thread = threading.Thread(
        target=lambda: app.run(
            host=host, port=port, debug=False, use_reloader=False, threaded=True
        ),
        daemon=True,
    )
    thread.start()
    _wait_for_http_server(host, port)
    _embedded_server_started = True
    return thread


def open_roomcards_web_ui(
    port: int = 8001,
    host: str = "127.0.0.1",
    on_open_room: Callable[[str, dict], None] | None = None,
    on_download_room: Callable[[str, dict], None] | None = None,
    url: str | None = None,
    private: bool = True,
) -> None:
    """Startet bei Bedarf den eingebetteten Webserver und öffnet die Roomcards-Oberfläche im Systembrowser.

    Input:
        port (int): Der HTTP-Port für den Webserver (Standard: 8001).
        host (str): Die Host-Adresse oder IP (Standard: '127.0.0.1').
        on_open_room (Callable[[str, dict], None] | None): Callback für das Öffnen eines Raums im Player.
        on_download_room (Callable[[str, dict], None] | None): Callback für das Starten eines Raum-Downloads.
        url (str | None): Optionale vollständige URL (z. B. mit Filter-Parametern); Standard ist 'http://host:port'.
        private (bool): Ob der Browser im privaten Modus geöffnet werden soll (Standard: True).

    Was passiert:
        1. Prüfung / Validierung: Stellt über start_web_server_embedded() sicher, dass der eingebettete Webserver aktiv ist.
        2. Kernverarbeitung / Logik / Seiteneffekte: Bestimmt die Browser-Zieladresse (übergebene URL oder Standard-Host/Port) und ruft open_url() auf.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Öffnet die Adresse im Systembrowser unter Berücksichtigung des privaten Modus.

    Output:
        None: Keine Rückgabe.
    """
    from src.runtime.browser import open_url

    start_web_server_embedded(
        port=port, host=host, on_open_room=on_open_room, on_download_room=on_download_room
    )
    browser_url = url or f"http://{host}:{port}"
    open_url(browser_url, private=private)
