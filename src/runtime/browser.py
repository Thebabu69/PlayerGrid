"""Hilfsfunktionen zum Öffnen von URLs im System- oder Privatbrowser."""

from __future__ import annotations

import os
import shutil
import subprocess
import webbrowser
from pathlib import Path


def _find_executable(names: tuple[str, ...], relative_paths: tuple[Path, ...]) -> str | None:
    """Sucht eine ausführbare Browser-Binärdatei über den System-PATH und typische Windows-Verzeichnisse.

    Input:
        names (tuple[str, ...]): Tuple möglicher Dateinamen des Browsers (z. B. 'brave', 'brave.exe').
        relative_paths (tuple[Path, ...]): Relative Pfade innerhalb von Programme- oder AppData-Ordnern.

    Was passiert:
        1. Prüfung / Validierung: Sucht zuerst über shutil.which() im System-PATH.
        2. Kernverarbeitung / Logik / Seiteneffekte: Durchsucht unter Windows Standardverzeichnisse (Program Files, Program Files (x86), Local AppData) nach den relativen Pfaden.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert den ersten existierenden Pfad als String oder None, wenn kein Browser gefunden wurde.

    Output:
        str | None: Absoluter Pfad zur Browser-Executable oder None.
    """
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    if os.name != "nt":
        return None
    roots = (
        os.environ.get("PROGRAMFILES"),
        os.environ.get("PROGRAMFILES(X86)"),
        os.environ.get("LOCALAPPDATA"),
    )
    for root in roots:
        if not root:
            continue
        for suffix in relative_paths:
            candidate = Path(root) / suffix
            if candidate.exists():
                return str(candidate)
    return None


def open_url(url: str, private: bool = False) -> bool:
    """Öffnet eine URL im Standard-Webbrowser oder optional in einem privaten Inkognito-Fenster.

    Input:
        url (str): Aufzurufende Web-Adresse.
        private (bool): Ob ein privates/Inkognito-Fenster erzwungen werden soll (Standard: False).

    Was passiert:
        1. Prüfung / Validierung: Prüft das Flag private; bei False wird webbrowser.open() direkt aufgerufen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Sucht bei private=True nach bekannten Browsern (Brave, Edge, Chrome, Firefox) und startet den ersten Treffer mit privatem Fenster-Flag via subprocess.Popen.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Fällt bei Nichtauffinden eines privaten Browsers auf webbrowser.open() zurück und liefert True bei Erfolg.

    Output:
        bool: True, wenn der Browseraufruf erfolgreich initiiert wurde, andernfalls False.
    """
    if not private:
        return bool(webbrowser.open(url))

    candidates = (
        (
            ("brave", "brave.exe"),
            ("--incognito", "--new-window"),
            (Path("BraveSoftware") / "Brave-Browser" / "Application" / "brave.exe",),
        ),
        (
            ("msedge", "msedge.exe"),
            ("--inprivate", "--new-window"),
            (Path("Microsoft") / "Edge" / "Application" / "msedge.exe",),
        ),
        (
            ("chrome", "chrome.exe"),
            ("--incognito", "--new-window"),
            (Path("Google") / "Chrome" / "Application" / "chrome.exe",),
        ),
        (
            ("firefox", "firefox.exe"),
            ("-private-window",),
            (Path("Mozilla Firefox") / "firefox.exe",),
        ),
    )
    for names, flags, relative_paths in candidates:
        path = _find_executable(names, relative_paths)
        if path:
            subprocess.Popen([path, *flags, url])
            return True

    # On Windows the browser may not be on PATH. Keep the normal system
    # browser as an explicit fallback rather than failing to open the UI.
    if os.name == "nt":
        return bool(webbrowser.open(url))
    return bool(webbrowser.open(url))
