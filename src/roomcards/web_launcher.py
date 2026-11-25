"""Launcher für Roomcards Web UI (Standalone-Modus)."""

from __future__ import annotations

import subprocess
import sys
import time
from src.runtime.browser import open_url
from urllib.parse import quote
from urllib.request import urlopen

from src.runtime.core import build_main_entry_command, spawn_supervised_process


def _terminate_process_tree(proc: subprocess.Popen) -> None:
    """Beendet einen Roomcards-Launcher samt dem gestarteten Webserver-Prozessbaum.

    Input:
        proc (subprocess.Popen): Das Popen-Objekt des zu beendenden Subprozesses.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob es sich um ein gültiges Popen-Objekt handelt und ob der Prozess noch aktiv ist (poll() is None).
        2. Kernverarbeitung / Logik / Seiteneffekte: Unter Windows wird 'taskkill /PID <pid> /T /F' ausgeführt, um den gesamten Prozessbaum hart zu beenden; auf anderen Plattformen wird proc.terminate() aufgerufen.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Wartet bis zu 5 Sekunden auf das Prozessende und führt bei Timeouts ein hartes proc.kill() aus. Eventuelle OS- oder Attributfehler werden abgefangen.

    Output:
        None: Keine Rückgabe.
    """
    popen_type = getattr(subprocess, "Popen", None)
    if not isinstance(popen_type, type) or not isinstance(proc, popen_type):
        return
    if proc.poll() is not None:
        return
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            proc.terminate()
    except (OSError, ValueError, AttributeError):
        pass
    try:
        proc.wait(timeout=5)
    except (subprocess.TimeoutExpired, OSError, ValueError, AttributeError):
        try:
            proc.kill()
        except (OSError, ValueError, AttributeError):
            pass


def launch_roomcards_web(
    port: int = 8001,
    roomcard_feed_url: str | None = None,
    keywords: str = "",
    tags: str = "",
    tag_mode: str | None = None,
    private: bool = True,
) -> None:
    """Startet die Roomcards-Web-UI in einem eigenständigen Prozess und öffnet die Anwendung im Browser.

    Input:
        port (int): HTTP-Port für den lokalen Web-Server (Standard: 8001).
        roomcard_feed_url (str | None): Optionale benutzerdefinierte Roomcard-Feed-URL.
        keywords (str): Initiale Suchbegriffe zur Vorfilterung.
        tags (str): Initiale Tags zur Vorfilterung.
        tag_mode (str | None): Tag-Verknüpfungsmodus ('all' für UND, 'any' für ODER).
        private (bool): Ob der Webbrowser im privaten/Inkognito-Modus geöffnet werden soll (Standard: True).

    Was passiert:
        1. Prüfung / Validierung: Baut den Subprozess-Befehl via build_main_entry_command() zusammen und startet den Serverprozess überwacht via spawn_supervised_process().
        2. Kernverarbeitung / Logik / Seiteneffekte: Prüft die Überlebensfähigkeit des Prozesses und wartet via HTTP-Polling (Health-Check auf '/') bis zu 30 Iterationen, bis der Server antwortet. Baut die Ziel-URL inklusive encodierter Filterparameter auf und öffnet diese im konfigurierten Browser.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Wartet blockierend auf das Beenden des Servers (Ctrl+C). Bei Fehlern wird ein SystemExit ausgelöst; im finally-Block wird der Subprozessbaum über _terminate_process_tree() zuverlässig bereinigt.

    Output:
        None: Keine Rückgabe.
    """
    # Starte Web-Server als Subprozess
    # build_main_entry_command nimmt Einzelargumente (*args), keine Liste —
    # eine Liste landete sonst ungepackt im Kommando und Popen scheiterte mit
    # "expected str, bytes or os.PathLike object, not list".
    cmd = build_main_entry_command(
        "--run-roomcards-web-server",
        "--web-port",
        str(port),
    )
    if roomcard_feed_url:
        cmd.extend(["--roomcard-feed-url", roomcard_feed_url])

    print(f"[INFO] Starte Roomcards-Web-Server auf Port {port}...")
    proc: subprocess.Popen | None = None
    try:
        proc = spawn_supervised_process(
            cmd,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            if sys.platform == "win32"
            else 0,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        time.sleep(1)

        # Prüfen, ob der Server die Startphase überlebt hat, bevor der Browser
        # geöffnet wird — sonst landet der Nutzer stumm auf einer toten URL
        # (z.B. Port bereits belegt), ohne jede Fehlermeldung.
        if proc.poll() is not None:
            stderr_output = ""
            if proc.stderr is not None:
                stderr_output = proc.stderr.read().decode(errors="replace").strip()
            detail = f": {stderr_output}" if stderr_output else ""
            print(
                f"[ERROR] Roomcards-Web-Server beendete sich sofort (Exit-Code {proc.returncode}){detail}",
                file=sys.stderr,
            )
            raise SystemExit(1)

        # A live process is not sufficient: Flask/PyInstaller can still fail
        # while importing the app or resolving the bundled web assets.
        health_url = f"http://127.0.0.1:{port}/"
        health_error = None
        for _ in range(30):
            try:
                with urlopen(health_url, timeout=0.5) as response:
                    if 200 <= response.status < 500:
                        health_error = None
                        break
            except OSError as exc:
                health_error = exc
                if proc.poll() is not None:
                    break
                time.sleep(0.25)
        else:
            health_error = health_error or RuntimeError("keine HTTP-Antwort")

        if health_error is not None:
            stderr_output = ""
            if proc.stderr is not None:
                stderr_output = proc.stderr.read().decode(errors="replace").strip()
            detail = f": {stderr_output}" if stderr_output else f": {health_error}"
            print(
                f"[ERROR] Roomcards-Web-Server ist nicht erreichbar{detail}",
                file=sys.stderr,
            )
            raise SystemExit(1)

        # Baue URL mit initialen Filtern als Query-Parameter
        url = f"http://localhost:{port}"
        query_params = []
        if roomcard_feed_url:
            query_params.append(f"feed_url={quote(roomcard_feed_url)}")
        if keywords:
            query_params.append(f"keywords={quote(keywords)}")
        if tags:
            query_params.append(f"tags={quote(tags)}")
        if tag_mode:
            query_params.append(f"tag_mode={quote(tag_mode)}")
        if query_params:
            url += "?" + "&".join(query_params)
        print(f"[INFO] Öffne Browser: {url}")
        open_url(url, private=private)

        print("[INFO] Server läuft. Drücke Ctrl+C zum Beenden.")
        proc.wait()
    except Exception as e:
        print(f"[ERROR] Fehler beim Start: {e}", file=sys.stderr)
        raise SystemExit(1)
    finally:
        if proc is not None:
            _terminate_process_tree(proc)
