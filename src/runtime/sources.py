from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlparse


def to_media_src(value: str) -> str:
    """Konvertiert einen Datei- oder URL-Pfad in eine Flet-kompatible Media-Quelle (file://-URI oder Web-URL).

    Input:
        value (str): Rohwert der Medienquelle (lokaler Dateipfad oder Web-URL).

    Was passiert:
        1. Prüfung / Validierung: Entfernt umschließende Anführungszeichen und Leerzeichen; prüft auf leeren String oder bestehende Protokollpräfixe ('file:///', 'http://', 'https://').
        2. Kernverarbeitung / Logik / Seiteneffekte: Existiert ein lokaler Dateipfad, wird dieser aufgelöst und in eine 'file://'-URI transformiert.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert die URI oder den bereinigten Originalwert zurück.

    Output:
        str: Flet-kompatibler Quell-String (URI oder URL).
    """
    value = value.strip().strip('"').strip("'")
    if not value:
        return value
    if value.startswith("file:///"):
        return value
    if value.startswith("http://") or value.startswith("https://"):
        return value
    p = Path(value)
    return p.resolve().as_uri() if p.exists() else value


def media_src_to_path(src: str) -> Path | None:
    """Extrahiert aus einer lokalen file://-URI den korrespondierenden Dateisystem-Pfad.

    Input:
        src (str): URI-String der Medienquelle.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob der String mit 'file:///' beginnt.
        2. Kernverarbeitung / Logik / Seiteneffekte: Parst den URL-Pfad, entfernt URL-Encoding (unquote) und führende Schrägstriche für Windows-Laufwerksbuchstaben.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Erstellt ein Path-Objekt oder liefert None bei Nicht-file-URIs.

    Output:
        Path | None: Aufgelöster Dateipfad oder None, wenn es sich nicht um eine file://-URI handelt.
    """
    if not src.startswith("file:///"):
        return None
    return Path(unquote(urlparse(src).path.lstrip("/")))


def parse_m3u8_stream_inf(line: str) -> dict[str, str]:
    """Parst eine #EXT-X-STREAM-INF-Zeile eines M3U8-Playlists in ein Schlüssel-Wert-Dictionary.

    Input:
        line (str): Rohe M3U8-Tag-Zeile (z. B. '#EXT-X-STREAM-INF:BANDWIDTH=...,CODECS="..."').

    Was passiert:
        1. Prüfung / Validierung: Trennt das Tag-Präfix am Doppelpunkt ab.
        2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert Attributpaare per Regex, sodass Kommas innerhalb von Anführungszeichen (z. B. bei CODECS) erhalten bleiben.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Zerlegt jedes Paar in Schlüssel und Wert (bereinigt Anführungszeichen) und gibt das Dictionary zurück.

    Output:
        dict[str, str]: Dictionary mit Attributen (z. B. 'BANDWIDTH', 'RESOLUTION', 'CODECS').
    """
    attrs: dict[str, str] = {}
    payload = line.split(":", 1)[1] if ":" in line else ""
    for part in re.findall(r'(?:[^,"]+|"[^"]*")+', payload):
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        attrs[key.strip()] = value.strip().strip('"')
    return attrs

