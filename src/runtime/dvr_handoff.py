"""DVR-Segmentübergabe zwischen Recorder und Player.

Dieses Modul beschreibt und implementiert das vorbereitete DVR-Verfahren:

* Der Recorder schreibt ein Segment zunächst in eine ``.part``-Datei.
* Nach dem vollständigen Schreiben wird es atomar in die endgültige Datei
  umbenannt.
* Eine JSON-Heartbeat-Datei informiert den Player über das neue Segment.
* Der Player kann dadurch eine stabile Datei lesen, während die Aufnahme
  weiterläuft, ohne eine gerade beschriebene Datei zu öffnen.

Das Verfahren ist derzeit **nicht in den normalen Playerpfad eingebunden**.
Live-Streams werden aktuell direkt in eine wachsende MKV aufgenommen. Die
Funktionen bleiben als getestete Vorbereitung für einen späteren DVR-Clip-
oder Ringpuffer-Modus erhalten. Siehe ``docs/guides/DVR_HANDOFF.md``.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .core import app_path

logger = logging.getLogger(__name__)

DVR_CACHE_DIR = app_path("data") / ".dvr_cache"
DVR_HEARTBEAT_DIR = app_path("data") / ".dvr_heartbeat"


def _get_heartbeat_path(recording_key: str) -> Path:
    """Ermittelt den Dateipfad der JSON-Heartbeat-Datei für eine Aufnahmesitzung.

    Input:
        recording_key (str): Eindeutiger Sitzungsschlüssel der Aufnahme.

    Was passiert:
        1. Zusammensetzen des Pfads aus dem Heartbeat-Verzeichnis `DVR_HEARTBEAT_DIR` und dem Schlüssel mit '.json'.
        2. Rückgabe des resultierenden `Path`-Objekts.

    Output:
        Path: Pfad zur Heartbeat-Datei.
    """
    return DVR_HEARTBEAT_DIR / f"{recording_key}.json"


def publish_live_cache_segment(
    recording_key: str, src_path: Path, dest_path: Path
) -> None:
    """Veröffentlicht ein Live-Cache-Segment atomar durch Umbenennen und aktualisiert den Heartbeat.

    Input:
        recording_key (str): Eindeutiger Sitzungsschlüssel der Aufnahme.
        src_path (Path): Pfad zur temporären Datei (z. B. .part), die vom Recorder geschrieben wurde.
        dest_path (Path): Endgültiger Zielpfad des Segments.

    Was passiert:
        1. Sicherstellen, dass das übergeordnete Zielverzeichnis existiert.
        2. Atomare Verschiebung der Datei via `os.replace`, um unvollständige Lesezugriffe zu verhindern.
        3. Aktualisierung des Heartbeats über `touch_live_cache_heartbeat`.
        4. Abfangen von Dateisystemfehlern und Ausgabe einer Warnmeldung.

    Output:
        None: Führt die Veröffentlichung auf dem Dateisystem aus.
    """
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(str(src_path), str(dest_path))
    except OSError as e:
        logger.warning("dvr_handoff: atomic rename failed: %s", e)
        return

    touch_live_cache_heartbeat(recording_key, dest_path)


def touch_live_cache_heartbeat(
    recording_key: str, segment_path: Path, file_size: int | None = None
) -> None:
    """Schreibt oder aktualisiert die JSON-Heartbeat-Datei für ein neues Segment.

    Input:
        recording_key (str): Eindeutiger Sitzungsschlüssel der Aufnahme.
        segment_path (Path): Endgültiger Pfad zum veröffentlichten Segment.
        file_size (int | None): Optionale Dateigröße in Bytes; falls None, wird die Größe via `stat` ermittelt.

    Was passiert:
        1. Sicherstellen der Existenz des Heartbeat-Verzeichnisses `DVR_HEARTBEAT_DIR`.
        2. Ermittlung der Dateigröße via `stat().st_size`, falls nicht explizit übergeben.
        3. Zusammenstellen des Payload-Wörterbuchs mit UTC-Zeitstempel, Pfad und Dateigröße.
        4. Atomares Schreiben der JSON-Datei unter dem Heartbeat-Pfad.

    Output:
        None: Aktualisiert die Statusdatei auf der Festplatte.
    """
    DVR_HEARTBEAT_DIR.mkdir(parents=True, exist_ok=True)

    if file_size is None:
        try:
            file_size = segment_path.stat().st_size
        except OSError:
            file_size = 0

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "segment_path": str(segment_path),
        "file_size": file_size,
    }

    hb_path = _get_heartbeat_path(recording_key)
    try:
        hb_path.write_text(json.dumps(payload, ensure_ascii=True), encoding="utf-8")
    except OSError as e:
        logger.warning("dvr_handoff: heartbeat write failed: %s", e)


def read_live_cache_heartbeat(recording_key: str) -> dict[str, Any] | None:
    """Liest die Heartbeat-Informationen einer Aufnahmesitzung ein.

    Input:
        recording_key (str): Eindeutiger Sitzungsschlüssel der Aufnahme.

    Was passiert:
        1. Ermittlung des Heartbeat-Pfads über `_get_heartbeat_path`.
        2. Einlesen des Dateiinhalts im UTF-8-Format (Rückgabe von None bei Dateifehlern).
        3. Dekodierung der JSON-Daten und Validierung, ob das Ergebnis ein Wörterbuch ist.
        4. Rückgabe der Heartbeat-Daten oder None bei Fehlern bzw. ungültigem JSON.

    Output:
        dict[str, Any] | None: Wörterbuch mit 'timestamp', 'segment_path' und 'file_size', oder None bei Fehlen/Fehlern.
    """
    hb_path = _get_heartbeat_path(recording_key)
    try:
        raw_text = hb_path.read_text(encoding="utf-8")
    except OSError:
        return None

    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        return None

    if not isinstance(payload, dict):
        return None

    return payload


def heartbeat_is_fresh(recording_key: str, max_age_seconds: int = 3) -> bool:
    """Prüft, ob der Heartbeat einer Aufnahmesitzung aktuell ist (Segment kürzlich aktualisiert).

    Input:
        recording_key (str): Eindeutiger Sitzungsschlüssel der Aufnahme.
        max_age_seconds (int): Maximales Alter in Sekunden (Standard: 3 Sekunden).

    Was passiert:
        1. Abruf der Dateistatistiken (`stat`) der Heartbeat-Datei.
        2. Berechnung des Alters anhand der letzten Änderungszeit (`st_mtime`) gegenüber der aktuellen Zeit.
        3. Vergleich des Alters mit dem Schwellenwert `max_age_seconds`.
        4. Rückgabe von True bei Frische, andernfalls False (auch bei fehlender Datei).

    Output:
        bool: True, wenn die Datei existiert und jünger als `max_age_seconds` ist, sonst False.
    """
    hb_path = _get_heartbeat_path(recording_key)
    try:
        stat = hb_path.stat()
    except OSError:
        return False

    age = datetime.now().timestamp() - stat.st_mtime
    return age <= max_age_seconds


def get_live_cache_segment_path(recording_key: str) -> Path | None:
    """Ermittelt den aktuellen Segmentpfad aus dem Heartbeat einer Aufnahmesitzung.

    Input:
        recording_key (str): Eindeutiger Sitzungsschlüssel der Aufnahme.

    Was passiert:
        1. Einlesen des Heartbeat-Wörterbuchs über `read_live_cache_heartbeat`.
        2. Extrahieren des Schlüsselwerts 'segment_path'.
        3. Rückgabe als `Path`-Objekt oder None, falls kein Heartbeat oder Pfad vorliegt.

    Output:
        Path | None: `Path`-Objekt zum aktuellen Segment oder None bei Inaktivität.
    """
    hb = read_live_cache_heartbeat(recording_key)
    if not hb:
        return None

    segment_path_str = hb.get("segment_path")
    if not segment_path_str:
        return None

    return Path(segment_path_str)


def cleanup_dvr_heartbeat(recording_key: str) -> None:
    """Löscht die Heartbeat-Datei einer beendeten Aufnahmesitzung.

    Input:
        recording_key (str): Eindeutiger Sitzungsschlüssel der Aufnahme.

    Was passiert:
        1. Ermittlung des Heartbeat-Pfads über `_get_heartbeat_path`.
        2. Löschen der Datei via `unlink`.
        3. Stilles Ignorieren von Dateisystemfehlern (z. B. bereits gelöscht).

    Output:
        None: Bereinigt die temporäre Statusdatei.
    """
    hb_path = _get_heartbeat_path(recording_key)
    try:
        hb_path.unlink()
    except OSError:
        pass
