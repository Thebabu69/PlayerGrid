from pathlib import Path

from src.runtime.sources import (
    media_src_to_path,
    parse_m3u8_stream_inf,
    to_media_src,
)

__all__ = [
    "media_src_to_path",
    "parse_m3u8_stream_inf",
    "to_media_src",
    "is_growing_mkv_source",
    "probe_growing_duration",
    "parse_part_number",
    "find_next_part_file",
    "find_recording_parts",
]


def parse_part_number(path: Path) -> int | None:
    """Ermittelt die Part-Nummer einer Dateiendung im Format '.partN'.

    Input:
        path (Path): Dateipfad zur Prüfung.

    Output:
        int | None: Ganzzahlige Part-Nummer oder None.
    """
    import re

    match = re.search(r"\.part(\d+)$", path.stem)
    return int(match.group(1)) if match else None


def find_next_part_file(path: Path) -> Path | None:
    """Sucht die darauffolgende Part-Datei einer Aufnahme.

    Input:
        path (Path): Pfad der aktuellen Part-Datei.

    Output:
        Path | None: Pfad zur nächsten Part-Datei oder None.
    """
    number = parse_part_number(path)
    if number is None:
        return None
    base = path.stem[: -len(f".part{number}")]
    candidate = path.with_name(f"{base}.part{number + 1}{path.suffix}")
    try:
        if candidate.exists() and candidate.stat().st_size > 0:
            return candidate
    except OSError:
        pass
    return None


def find_recording_parts(output_file: Path | str | None) -> list[Path]:
    """Findet alle zu einer Aufnahme gehörenden Dateien (Hauptdatei + segmentierte .part-Dateien).

    Input:
        output_file (Path | str | None): Hauptausgabedatei der Aufnahme.

    Output:
        list[Path]: Liste aller existierenden zugehörigen Part- und Videodateien.
    """
    if output_file is None:
        return []
    p = Path(output_file) if isinstance(output_file, str) else output_file
    if not isinstance(p, Path):
        return []

    parent_dir = p.parent
    if not parent_dir.exists():
        return []

    found: list[Path] = []
    # 1. O(1) Schnelldiagnose: Hauptdatei prüfen
    if p.exists():
        found.append(p)

    # 2. O(1) Schnelldiagnose: Gängige Part-Dateien 1 bis 12 direkt abprüfen
    stem = p.stem
    for idx in range(1, 13):
        candidate = parent_dir / f"{stem}.part{idx}{p.suffix}"
        if candidate.exists() and candidate not in found:
            found.append(candidate)

    # 3. Fallback: Falls keine Teile gefunden wurden oder viele Segmente existieren,
    # Verzeichnis gezielt nach passendem Präfix durchsuchen
    if len(found) <= 1:
        prefix = f"{stem}.part"
        try:
            for item in parent_dir.iterdir():
                if item.is_file() and item.name.startswith(prefix) and item.suffix.lower() == p.suffix.lower():
                    if item not in found:
                        found.append(item)
        except OSError:
            pass

    return sorted(found)


def is_growing_mkv_source(source: object) -> bool:
    """Prüft, ob die Quelle eine lokale, potenziell noch wachsende Aufnahme (.mkv / .part*) ist.

    Input:
        source (object): Quellpfad, URL oder Quell-Objekt zur Überprüfung.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob source existiert und nicht leer ist. Schließt HTTP/HTTPS-URLs direkt aus.
        2. Kernverarbeitung / Logik: Konvertiert 'file://'-URIs oder Pfadangaben in ein Path-Objekt.
           Überprüft Dateiendungen auf '.part' oder '.mkv'.
        3. Abschluss / Rückgabe: Gibt True zurück, wenn es sich um eine wachsende Aufnahme handelt, sonst False.

    Output:
        bool: True, falls es eine lokale .mkv- oder .part-Aufnahmedatei ist, sonst False.
    """
    if not source:
        return False
    text = str(source)
    if text.startswith(("http://", "https://")):
        return False
    if text.startswith("file://"):
        path = media_src_to_path(text)
    else:
        path = Path(text)
    if path is None:
        return False
    name = Path(path).name.lower()
    return ".part" in name or name.endswith(".mkv")


def probe_growing_duration(path: Path | str) -> float:
    """Ermittelt die aktuelle Dauer einer wachsenden Datei per ffprobe in Sekunden.

    Input:
        path (Path | str): Dateipfad oder String zur Mediendatei.

    Was passiert:
        1. Prüfung / Validierung: Wandelt die Eingabe in ein Path-Objekt und prüft, ob die Datei existiert.
        2. Kernverarbeitung / Logik: Importiert probe_duration und liest die Mediendauer über ffprobe aus.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Ausnahmen ab und gibt bei Fehlern oder fehlender Datei 0.0 zurück.

    Output:
        float: Dauer in Sekunden oder 0.0 bei Fehler.
    """
    try:
        from src.runtime.video_trim import probe_duration

        p = Path(path)
        if not p.is_file():
            return 0.0
        return float(probe_duration(p) or 0.0)
    except Exception:
        return 0.0
