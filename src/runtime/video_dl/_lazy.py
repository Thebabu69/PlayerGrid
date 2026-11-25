"""Lazy-import helper for optional heavy dependencies used by video_dl.

Importing this module has no side effects. Other video_dl modules use
``require_module`` to defer costly/optional imports (``requests``, ``m3u8``,
``yt_dlp``) until a function actually needs them. This keeps
``src.runtime.video_dl`` importable even when those optional packages
are not installed, and raises a helpful, actionable error only when a caller
actually tries to use functionality that needs them.
"""
from __future__ import annotations

import importlib
from typing import Any

# Map of importable module name -> pip package name, for error messages.
_PIP_HINTS = {
    "requests": "requests",
    "m3u8": "m3u8",
    "yt_dlp": "yt-dlp",
    "yt_dlp.utils": "yt-dlp",
}


def require_module(module_name: str, *, pip_name: str | None = None) -> Any:
    """Lädt ein optionales Modul dynamisch und gibt dessen Referenz zurück.

    Input:
        module_name (str): Name des zu importierenden Python-Moduls (z. B. 'requests', 'yt_dlp').
        pip_name (str | None): Optionaler abweichender Name des Pip-Pakets für Installationshinweise.

    Was passiert:
        1. Prüfung / Validierung: Es wird versucht, das angegebene Modul über importlib.import_module zu laden.
        2. Kernverarbeitung / Logik / Seiteneffekte: Bei erfolgreichem Import wird das Modulobjekt zurückgegeben.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Schlägt der Import fehl (ImportError), wird eine RuntimeError mit verständlicher deutscher Installationsanleitung ausgelöst.

    Output:
        Any: Das dynamisch geladene Modulobjekt.
    """
    try:
        return importlib.import_module(module_name)
    except ImportError as exc:
        hint = pip_name or _PIP_HINTS.get(module_name, module_name)
        raise RuntimeError(
            f"Das Paket '{module_name}' wird für diese Funktion benötigt, ist aber "
            f"nicht installiert. Bitte installieren mit: pip install {hint}"
        ) from exc
